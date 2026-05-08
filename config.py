"""
config.py — USB Guard Settings Manager
بيقرأ ويكتب settings.json
"""
import json
import os

import sys

def _get_config_path() -> str:
    """
    لو EXE  -> AppData/Local/USBGuard/data/settings.json
    لو script → data/settings.json جنب الملف
    """
    if getattr(sys, 'frozen', False):
        base = os.environ.get('LOCALAPPDATA', os.path.expanduser('~'))
        path = os.path.join(base, 'USBGuard', 'data')
    else:
        path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), 'data'
        )
    os.makedirs(path, exist_ok=True)
    return os.path.join(path, 'settings.json')

_CONFIG_PATH = _get_config_path()

_DEFAULTS = {
    # Security Mode
    "security_mode":          "balanced",   # paranoid / balanced / relaxed

    # Security Settings
    "auto_block_attackers":   True,
    "multi_id_blocking":      True,
    "auto_blacklist":         True,
    "registry_protection":    True,

    # Detection Settings
    "kb_detection":           True,
    "kb_threshold_ms":        20,
    "kb_sensitivity":         5,
    "winr_detection":         True,

    # Custom VID Blacklist (إضافة على القايمة الأساسية)
    "custom_vids":            [],

    # Notifications
    "tray_notifications":     True,
    "discord_webhook":        "",
    "discord_enabled":        False,
    "telegram_token":         "",
    "telegram_chat_id":       "",
    "telegram_enabled":       False,

    # System Behavior
    "auto_open_on_attack":    True,
    "minimize_to_tray":       True,
    "run_at_startup":         False,
}


def load() -> dict:
    """بيحمل الـ settings من الملف، ولو مش موجود بيرجع الـ defaults."""
    try:
        path = _get_config_path()
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            # merge مع الـ defaults عشان لو في key جديد
            merged = _DEFAULTS.copy()
            merged.update(data)
            return merged
    except Exception as e:
        print(f"[config] Load error: {e}")
    return _DEFAULTS.copy()


def save(settings: dict) -> bool:
    """بيحفظ الـ settings في الملف."""
    try:
        path = _get_config_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[config] Save error: {e}")
        return False


def get(key: str, default=None):
    """بيجيب قيمة setting معينة."""
    return load().get(key, default if default is not None else _DEFAULTS.get(key))


def set(key: str, value) -> bool:
    """بيغير قيمة setting معينة."""
    settings = load()
    settings[key] = value
    return save(settings)
