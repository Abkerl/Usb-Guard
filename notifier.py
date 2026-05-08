"""
notifier.py — USB Guard Notification System
Discord Webhook + Telegram Bot
"""
import threading
import urllib.request
import urllib.parse
import json


def _post(url: str, data: dict) -> bool:
    """بيبعت HTTP POST request في background thread."""
    try:
        body = json.dumps(data).encode("utf-8")
        req  = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status in (200, 204)
    except Exception as e:
        print(f"[notifier] POST error: {e}")
        return False


def send_discord(webhook_url: str, device_info: dict, action: str):
    """بيبعت Discord embed message في background thread."""
    if not webhook_url:
        return

    risk  = device_info.get("_risk_badge", "UNKNOWN")
    name  = device_info.get("name",  "Unknown Device")
    vid   = device_info.get("vid",   "????")
    pid   = device_info.get("pid",   "????")
    kind  = device_info.get("kind",  "Unknown")
    speed = device_info.get("_block_ms", "--")

    # لون الـ embed حسب الـ risk
    color_map = {
        "SUSPICIOUS": 0xFF2D55,
        "HIGH":       0xFF6B00,
        "MEDIUM":     0xFFB800,
        "LOW":        0x00E5A0,
    }
    color = color_map.get(risk, 0xFF2D55)

    # اختار الـ emoji
    if action == "BLOCKED":
        title = "🚨 USB Guard — Device BLOCKED"
    elif action == "ALLOWED":
        title = "✅ USB Guard — Device Allowed"
    else:
        title = "⚠️ USB Guard — Device Detected"

    payload = {
        "embeds": [{
            "title":       title,
            "color":       color,
            "fields": [
                {"name": "Device",      "value": name,  "inline": True},
                {"name": "Kind",        "value": kind,  "inline": True},
                {"name": "Risk Score",  "value": risk,  "inline": True},
                {"name": "VID",         "value": vid,   "inline": True},
                {"name": "PID",         "value": pid,   "inline": True},
                {"name": "Block Speed", "value": speed, "inline": True},
            ],
            "footer": {"text": "USB Guard Security Monitor"},
        }]
    }

    threading.Thread(
        target=_post, args=(webhook_url, payload), daemon=True
    ).start()


def send_telegram(token: str, chat_id: str, device_info: dict, action: str):
    """بيبعت Telegram message في background thread."""
    if not token or not chat_id:
        return

    risk  = device_info.get("_risk_badge", "UNKNOWN")
    name  = device_info.get("name",  "Unknown Device")
    vid   = device_info.get("vid",   "????")
    pid   = device_info.get("pid",   "????")
    speed = device_info.get("_block_ms", "--")

    emoji = "🚨" if action == "BLOCKED" else "✅"

    text = (
        f"{emoji} *USB Guard Alert*\n"
        f"─────────────────\n"
        f"*Action:* `{action}`\n"
        f"*Device:* `{name}`\n"
        f"*Risk:* `{risk}`\n"
        f"*VID/PID:* `{vid} / {pid}`\n"
        f"*Speed:* `{speed}`\n"
        f"─────────────────\n"
        f"_USB Guard Security Monitor_"
    )

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id":    chat_id,
        "text":       text,
        "parse_mode": "Markdown"
    }

    threading.Thread(
        target=_post, args=(url, payload), daemon=True
    ).start()


def send_alert(device_info: dict, action: str, cfg: dict):
    """
    الـ main function — بيبعت لكل الـ channels المفعّلة.
    استدعيها من main_window.py بعد كل block أو allow.
    """
    if cfg.get("discord_enabled") and cfg.get("discord_webhook"):
        send_discord(cfg["discord_webhook"], device_info, action)

    if cfg.get("telegram_enabled") and cfg.get("telegram_token"):
        send_telegram(
            cfg["telegram_token"],
            cfg["telegram_chat_id"],
            device_info,
            action
        )


def test_discord(webhook_url: str) -> bool:
    """بيبعت test message للتأكد إن الـ webhook صح."""
    payload = {
        "embeds": [{
            "title":       "✅ USB Guard — Test Notification",
            "description": "Webhook is working correctly!",
            "color":       0x00E5A0,
            "footer":      {"text": "USB Guard Security Monitor"},
        }]
    }
    return _post(webhook_url, payload)


def test_telegram(token: str, chat_id: str) -> bool:
    """بيبعت test message للتأكد إن الـ bot صح."""
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id":    chat_id,
        "text":       "✅ USB Guard — Telegram is working correctly!",
        "parse_mode": "Markdown"
    }
    return _post(url, payload)
