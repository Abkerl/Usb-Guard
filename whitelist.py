import json
import os
import sys
from datetime import datetime


def _get_data_dir() -> str:
    """
    لو EXE  -> يحفظ في AppData/Local/USBGuard/data
    لو script → يحفظ في data/ جنب الملف
    """
    if getattr(sys, 'frozen', False):
        base = os.environ.get('LOCALAPPDATA', os.path.expanduser('~'))
        path = os.path.join(base, 'USBGuard', 'data')
    else:
        path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), 'data'
        )
    os.makedirs(path, exist_ok=True)
    return path


def _get_data_file() -> str:
    return os.path.join(_get_data_dir(), 'devices.json')


def _load() -> dict:
    f = _get_data_file()
    if not os.path.exists(f):
        _save({"whitelist": [], "blacklist": []})
    with open(f, "r", encoding="utf-8") as fp:
        return json.load(fp)


def _save(data: dict):
    with open(_get_data_file(), "w", encoding="utf-8") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False)


def _make_key(vid, pid, serial):
    return (vid.upper(), pid.upper(), serial.upper())


def is_whitelisted(vid, pid, serial) -> bool:
    key = _make_key(vid, pid, serial)
    for d in _load()["whitelist"]:
        if _make_key(d["vid"], d["pid"], d["serial"]) == key:
            return True
    return False


def is_blacklisted(vid, pid, serial) -> bool:
    key = _make_key(vid, pid, serial)
    for d in _load()["blacklist"]:
        if _make_key(d["vid"], d["pid"], d["serial"]) == key:
            return True
    return False


def add_to_whitelist(vid, pid, serial, name):
    data = _load()
    key  = _make_key(vid, pid, serial)
    data["blacklist"] = [
        d for d in data["blacklist"]
        if _make_key(d["vid"], d["pid"], d["serial"]) != key
    ]
    if not is_whitelisted(vid, pid, serial):
        data["whitelist"].append({
            "vid": vid.upper(), "pid": pid.upper(),
            "serial": serial.upper(), "name": name,
            "added_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
    _save(data)


def add_to_blacklist(vid, pid, serial, name):
    data = _load()
    key  = _make_key(vid, pid, serial)
    data["whitelist"] = [
        d for d in data["whitelist"]
        if _make_key(d["vid"], d["pid"], d["serial"]) != key
    ]
    if not is_blacklisted(vid, pid, serial):
        data["blacklist"].append({
            "vid": vid.upper(), "pid": pid.upper(),
            "serial": serial.upper(), "name": name,
            "added_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
    _save(data)


def remove_from_whitelist(vid, pid, serial):
    data = _load()
    key  = _make_key(vid, pid, serial)
    data["whitelist"] = [
        d for d in data["whitelist"]
        if _make_key(d["vid"], d["pid"], d["serial"]) != key
    ]
    _save(data)


def remove_from_blacklist(vid, pid, serial):
    data = _load()
    key  = _make_key(vid, pid, serial)
    data["blacklist"] = [
        d for d in data["blacklist"]
        if _make_key(d["vid"], d["pid"], d["serial"]) != key
    ]
    _save(data)


def get_whitelist() -> list:
    return _load()["whitelist"]


def get_blacklist() -> list:
    return _load()["blacklist"]
