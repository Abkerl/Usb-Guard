import subprocess
import ctypes
import ctypes.wintypes as wintypes
import re
import time
import wmi
import pythoncom


# ─────────────────────────────────────────────
# ADMIN CHECK
# ─────────────────────────────────────────────

def is_admin() -> bool:
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def request_admin_restart():
    import sys
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable,
        " ".join(sys.argv), None, 1
    )
    sys.exit(0)


# ─────────────────────────────────────────────
# PRIMARY: pnputil
# ─────────────────────────────────────────────

def _run_pnputil(action: str, device_id: str, timeout: int = 3) -> bool:
    """
    action: '/disable-device' or '/enable-device'
    timeout قلّلناه لـ 3 ثواني عشان الـ HID block يكون أسرع.
    """
    try:
        result = subprocess.run(
            ["pnputil", action, device_id],
            capture_output=True, text=True,
            timeout=timeout, shell=False
        )
        output = (result.stdout + result.stderr).lower()
        return result.returncode == 0 or "success" in output
    except Exception as e:
        print(f"[device_control] pnputil error: {e}")
        return False


def _get_parent_device_id(device_id: str) -> str:
    """
    لو الـ device_id فيه MI_ (interface) نرجع الـ parent device.
    مثال: USB/VID_2341&PID_8036&MI_00/... -> USB/VID_2341&PID_8036/...
    """
    import re
    # شيل الـ &MI_XX من الـ device_id
    parent = re.sub(r'&MI_[0-9A-Fa-f]+', '', device_id)
    return parent


def block_device(device_id: str, all_ids: list = None) -> bool:
    """
    بيعمل block على كل الـ IDs بتاعت الـ device.
    Arduino عنده: USB parent + HID interface + MI interface.
    بنعمل block على كلهم عشان نضمن الـ block الكامل.
    """
    import re

    # ابني قايمة بكل الـ IDs
    targets = set()

    # أضف الـ device_id الأصلي
    targets.add(device_id)

    # أضف كل الـ IDs اللي جت من monitor
    if all_ids:
        for id in all_ids:
            targets.add(id)

    # استخرج الـ parent (بدون MI_)
    parent = re.sub(r'&MI_[0-9A-Fa-f]+', '', device_id)
    targets.add(parent)

    # استخرج VID و PID وعمل HID ID
    upper = device_id.upper()
    vid_idx = upper.find("VID_")
    pid_idx = upper.find("PID_")
    if vid_idx != -1 and pid_idx != -1:
        vid = device_id[vid_idx:vid_idx+8]
        pid = device_id[pid_idx:pid_idx+8]
        targets.add(f"HID\\{vid}&{pid}")

    print(f"[device_control] Blocking all IDs: {targets}")

    for target in targets:
        if _run_pnputil("/remove-device", target, timeout=3):
            print(f"[device_control] Removed: {target}")
        elif _run_pnputil("/disable-device", target, timeout=3):
            print(f"[device_control] Disabled: {target}")

    return True


def block_vid_permanently(device_id: str) -> bool:
    """
    يمنع Windows من تحميل أي جهاز بنفس الـ VID نهائياً.
    بيكتب في الـ Registry تحت Device Installation Restrictions.
    ده بيمنع الـ driver من التحميل خالص — مش بس disable بعده.
    يشتغل من أول restart أو لما الجهاز يتسحب ويتوصل تاني.
    """
    import winreg

    # استخرج الـ VID من الـ device_id
    upper = device_id.upper()
    vid_idx = upper.find("VID_")
    if vid_idx == -1:
        return False
    vid = device_id[vid_idx: vid_idx + 8]   # e.g. "VID_2341"

    # الـ ID اللي هيتحط في الـ Registry
    block_id = f"USB\\{vid}"

    try:
        key_path = (
            r"SOFTWARE\Policies\Microsoft\Windows"
            r"\DeviceInstall\Restrictions\DenyDeviceIDs"
        )
        key = winreg.CreateKeyEx(
            winreg.HKEY_LOCAL_MACHINE,
            key_path,
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE
        )

        # اشوف كام entry موجود
        try:
            i = 0
            while True:
                winreg.EnumValue(key, i)
                i += 1
        except OSError:
            next_index = i

        # اكتب الـ VID
        winreg.SetValueEx(key, str(next_index + 1), 0,
                          winreg.REG_SZ, block_id)
        winreg.CloseKey(key)

        # فعّل الـ policy
        policy_key = winreg.CreateKeyEx(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Policies\Microsoft\Windows"
            r"\DeviceInstall\Restrictions",
            0,
            winreg.KEY_SET_VALUE
        )
        winreg.SetValueEx(policy_key, "DenyDeviceIDs",          0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(policy_key, "DenyDeviceIDsRetroactive",0, winreg.REG_DWORD, 1)
        winreg.CloseKey(policy_key)

        print(f"[device_control] VID blocked in registry: {block_id}")
        return True

    except Exception as e:
        print(f"[device_control] Registry block failed: {e}")
        return False


def enable_device(device_id: str) -> bool:
    print(f"[device_control] Enabling: {device_id}")
    if _run_pnputil("/enable-device", device_id, timeout=3):
        print("[device_control] Enabled via pnputil OK")
        return True
    result = _setupapi_set_state(device_id, enable=True)
    print(f"[device_control] Enabled via SetupAPI: {result}")
    return result


# ─────────────────────────────────────────────
# FALLBACK: Windows SetupAPI via ctypes
# ─────────────────────────────────────────────

DIGCF_PRESENT      = 0x00000002
DIGCF_ALLCLASSES   = 0x00000004
DICS_ENABLE        = 0x00000001
DICS_DISABLE       = 0x00000002
DICS_FLAG_GLOBAL   = 0x00000001
DIF_PROPERTYCHANGE = 0x00000012

setupapi = ctypes.WinDLL("setupapi")


class SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize",    wintypes.DWORD),
        ("ClassGuid", ctypes.c_byte * 16),
        ("DevInst",   wintypes.DWORD),
        ("Reserved",  ctypes.POINTER(ctypes.c_ulong)),
    ]


class SP_PROPCHANGE_PARAMS(ctypes.Structure):
    class _HEADER(ctypes.Structure):
        _fields_ = [
            ("cbSize",          wintypes.DWORD),
            ("InstallFunction", wintypes.DWORD),
        ]
    _fields_ = [
        ("ClassInstallHeader", _HEADER),
        ("StateChange",        wintypes.DWORD),
        ("Scope",              wintypes.DWORD),
        ("HwProfile",          wintypes.DWORD),
    ]


def _setupapi_set_state(device_id: str, enable: bool) -> bool:
    action = DICS_ENABLE if enable else DICS_DISABLE

    dev_info = setupapi.SetupDiGetClassDevsW(
        None, None, None,
        DIGCF_PRESENT | DIGCF_ALLCLASSES
    )
    if dev_info == wintypes.HANDLE(-1).value:
        return False

    dev_info_data = SP_DEVINFO_DATA()
    dev_info_data.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)

    index = 0
    found = False

    while setupapi.SetupDiEnumDeviceInfo(dev_info, index, ctypes.byref(dev_info_data)):
        index += 1
        buf = ctypes.create_unicode_buffer(512)
        setupapi.SetupDiGetDeviceInstanceIdW(
            dev_info, ctypes.byref(dev_info_data),
            buf, 512, None
        )
        current_id = buf.value.upper()

        if device_id.upper() in current_id or current_id in device_id.upper():
            params = SP_PROPCHANGE_PARAMS()
            params.ClassInstallHeader.cbSize = ctypes.sizeof(
                SP_PROPCHANGE_PARAMS._HEADER
            )
            params.ClassInstallHeader.InstallFunction = DIF_PROPERTYCHANGE
            params.StateChange = action
            params.Scope       = DICS_FLAG_GLOBAL
            params.HwProfile   = 0

            setupapi.SetupDiSetClassInstallParamsW(
                dev_info, ctypes.byref(dev_info_data),
                ctypes.byref(params), ctypes.sizeof(params)
            )
            result = setupapi.SetupDiCallClassInstaller(
                DIF_PROPERTYCHANGE, dev_info, ctypes.byref(dev_info_data)
            )
            found = result != 0
            break

    setupapi.SetupDiDestroyDeviceInfoList(dev_info)
    return found
