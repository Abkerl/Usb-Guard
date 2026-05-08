import wmi
import threading
import pythoncom
import time


class USBMonitor(threading.Thread):
    """
    Runs in background thread.
    Watches for USB plug/unplug events via WMI.
    Calls on_device_arrived(device_info) ONCE per physical device.
    """

    def __init__(self, on_device_arrived, on_device_removed=None):
        super().__init__(daemon=True)
        self.on_device_arrived = on_device_arrived
        self.on_device_removed = on_device_removed
        self._seen = {}
        self._seen_lock = threading.Lock()
        self._DEBOUNCE_SECONDS = 5

    def run(self):
        pythoncom.CoInitialize()
        c = wmi.WMI()

        watcher = c.watch_for(
            notification_type="Creation",
            wmi_class="Win32_PnPEntity",
            delay_secs=1
        )

        while True:
            try:
                device = watcher()

                # ── FEATURE: Block Speed Timer ───────────────────
                detected_at = time.perf_counter()

                info = self._parse(device)
                if info and self._is_new(info):
                    info["detected_at"] = detected_at
                    # نضيف كل الـ IDs الممكنة للـ device عشان نعمل block على كلهم
                    info["all_device_ids"] = self._get_all_ids(device)
                    self.on_device_arrived(info)

            except Exception:
                pass

    def _is_new(self, info: dict) -> bool:
        key = (info["vid"], info["pid"], info["serial"])
        now = time.time()

        with self._seen_lock:
            self._seen = {
                k: v for k, v in self._seen.items()
                if now - v < self._DEBOUNCE_SECONDS
            }
            if key in self._seen:
                return False
            self._seen[key] = now
            return True

    def _parse(self, device) -> dict | None:
        try:
            device_id = device.DeviceID or ""
            name      = device.Name or "Unknown Device"
            desc      = device.Description or ""

            if "USB" not in device_id.upper():
                return None

            vid         = self._extract(device_id, "VID_", 4)
            pid         = self._extract(device_id, "PID_", 4)
            serial      = self._extract_serial(device_id)
            device_type = self._get_type(device_id, desc, name)
            device_kind = self._get_kind(device_id, desc, name)

            combined = (device_id + desc + name).upper()

            # ── أجهزة عادية — مش هتتبلوك تلقائياً ──────────────
            is_normal = (
                "KEYBOARD"   in combined or
                "MOUSE"      in combined or
                "POINTER"    in combined or
                "STORAGE"    in combined or
                "DISK"       in combined or
                "FLASH"      in combined or
                "AUDIO"      in combined or
                "SOUND"      in combined or
                "CAMERA"     in combined or
                "PRINTER"    in combined or
                "BLUETOOTH"  in combined
            )

            # ── أجهزة هجوم — بتتبلوك فوراً ──────────────────────
            # Rubber Ducky VID: 0x03EB (Atmel) أو 0x2B04
            # Arduino Leonardo VID: 0x2341
            # DigiSpark VID: 0x16D0
            # Teensy VID: 0x16C0
            is_attacker = (
                not is_normal and (
                    "2341"  in device_id.upper() or   # Arduino
                    "16D0"  in device_id.upper() or   # DigiSpark
                    "16C0"  in device_id.upper() or   # Teensy
                    "03EB"  in device_id.upper() or   # Atmel/Rubber Ducky
                    "2B04"  in device_id.upper() or   # Rubber Ducky v3
                    "ARDUINO" in combined or
                    (
                        # HID بدون serial + مش keyboard أو mouse عادي
                        "HID" in combined and
                        serial == "N/A" and
                        "KEYBOARD" not in combined and
                        "MOUSE"    not in combined
                    )
                )
            )

            return {
                "name":        name,
                "vid":         vid,
                "pid":         pid,
                "serial":      serial,
                "type":        device_type,
                "kind":        device_kind,
                "device_id":   device_id,
                "is_hid":      is_attacker,   # True = block فوري
                "is_attacker": is_attacker,   # نفس القيمة — للوضوح
                "detected_at": None,
            }

        except Exception:
            return None

    def _get_all_ids(self, device) -> list:
        """
        بيرجع كل الـ Hardware IDs الممكنة للـ device.
        Arduino له: USB/VID_2341 + HID/VID_2341 + MI_00
        بنعمل block على كلهم عشان نضمن الـ block الكامل.
        """
        try:
            ids = []
            device_id = device.DeviceID or ""
            ids.append(device_id)

            # استخرج VID و PID
            upper = device_id.upper()
            vid_idx = upper.find("VID_")
            pid_idx = upper.find("PID_")
            if vid_idx != -1 and pid_idx != -1:
                vid = device_id[vid_idx:vid_idx+8]
                pid = device_id[pid_idx:pid_idx+8]

                # الـ parent device بدون MI_
                import re
                parent = re.sub(r'&MI_[0-9A-Fa-f]+', '', device_id)
                parent = re.sub(r'\\[^\\]+$', '', parent)
                if parent not in ids:
                    ids.append(parent)

                # الـ HID interface
                hid_id = f"HID\\{vid}&{pid}"
                ids.append(hid_id)

            return ids
        except Exception:
            return [device.DeviceID or ""]

    def _extract(self, device_id: str, prefix: str, length: int) -> str:
        upper = device_id.upper()
        idx = upper.find(prefix)
        if idx == -1:
            return "0000"
        start = idx + len(prefix)
        return device_id[start:start + length].upper()

    def _extract_serial(self, device_id: str) -> str:
        parts = device_id.split("\\")
        if len(parts) >= 3:
            serial = parts[-1]
            if serial and "&" not in serial:
                return serial.upper()
        return "N/A"

    def _get_type(self, device_id: str, desc: str, name: str) -> str:
        """Human-readable type string (kept for alert dialog)."""
        combined = (device_id + desc + name).upper()
        if "KEYBOARD" in combined:
            return "Keyboard"
        if "MOUSE" in combined or "POINTER" in combined:
            return "Mouse / Pointer"
        if "HID" in combined:
            return "HID (Keyboard/Mouse)"
        if "STORAGE" in combined or "DISK" in combined or "FLASH" in combined:
            return "Mass Storage"
        if "AUDIO" in combined or "SOUND" in combined:
            return "Audio"
        if "CAMERA" in combined or "VIDEO" in combined:
            return "Camera/Video"
        if "BLUETOOTH" in combined:
            return "Bluetooth"
        if "PRINTER" in combined:
            return "Printer"
        if "ANDROID" in combined or "ADB" in combined or "PHONE" in combined or "MOBILE" in combined:
            return "Mobile / Phone"
        if "SERIAL" in combined or "CDC" in combined or "UART" in combined:
            return "Serial / Microcontroller"
        return "Unknown"

    def _get_kind(self, device_id: str, desc: str, name: str) -> str:
        """
        Returns a short emoji + label shown in the Device Kind column
        across all tabs — Event Log, Whitelist, Blacklist, Attack Log.
        More specific checks before general HID catch.
        """
        combined = (device_id + desc + name).upper()

        # Mobile / phone (check before storage — phones can expose storage too)
        if "ANDROID" in combined or "ADB" in combined or "PHONE" in combined or "MOBILE" in combined:
            return "📱 Mobile"

        # Microcontroller / Arduino / Serial
        if "ARDUINO" in combined or "SERIAL" in combined or "CDC" in combined or "UART" in combined or "MICRO" in combined:
            return "🔌 Micro/Serial"

        # Keyboard (more specific than HID)
        if "KEYBOARD" in combined:
            return "⌨️ Keyboard"

        # Mouse
        if "MOUSE" in combined or "POINTER" in combined:
            return "🖱️ Mouse"

        # Other HID (joystick, gamepad, BadUSB)
        if "HID" in combined:
            return "🎮 HID Device"

        # Flash / storage
        if "STORAGE" in combined or "DISK" in combined or "FLASH" in combined or "REMOVABLE" in combined:
            return "💾 Flash Drive"

        # Audio
        if "AUDIO" in combined or "SOUND" in combined:
            return "🎵 Audio"

        # Camera / webcam
        if "CAMERA" in combined or "VIDEO" in combined or "WEBCAM" in combined:
            return "📷 Camera"

        # Bluetooth dongle
        if "BLUETOOTH" in combined:
            return "📶 Bluetooth"

        # Printer
        if "PRINTER" in combined:
            return "🖨️ Printer"

        # Network adapter
        if "ETHERNET" in combined or "NETWORK" in combined or "LAN" in combined or "RNDIS" in combined:
            return "🌐 Network"

        return "🔲 Unknown"
