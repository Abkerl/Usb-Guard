import sys
import os

# ── Make sure our project root is in the path ────────────────
if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, BASE_DIR)
sys.path.insert(0, os.path.join(BASE_DIR, "ui"))
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtCore import Qt

import device_control as dc
from monitor import USBMonitor
from tray import TrayIcon
from ui.main_window import MainWindow


# ─────────────────────────────────────────────
# ADMIN CHECK
# ─────────────────────────────────────────────

def check_admin():
    """
    If not running as Administrator, show a message and
    relaunch the process with elevated privileges.
    """
    if not dc.is_admin():
        # Need a temporary QApplication just to show the dialog
        temp_app = QApplication.instance() or QApplication(sys.argv)
        msg = QMessageBox()
        msg.setWindowTitle("USB Guard — Admin Required")
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setText(
            "USB Guard needs Administrator privileges to block USB devices.\n\n"
            "Click OK to relaunch as Administrator."
        )
        msg.setStyleSheet("""
            QMessageBox {
                background-color: #0f1117;
                color: #e2e8f0;
                font-family: 'Segoe UI';
            }
            QLabel { color: #e2e8f0; }
            QPushButton {
                background: #00e5a0;
                color: #000;
                border: none;
                padding: 8px 20px;
                border-radius: 6px;
                font-weight: bold;
            }
        """)
        msg.exec()
        dc.request_admin_restart()
        sys.exit(0)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    # 1. Check admin rights first
    check_admin()

    # 2. Create Qt application
    app = QApplication(sys.argv)
    app.setApplicationName("USB Guard")
    app.setQuitOnLastWindowClosed(False)  # Keep running in tray

    # 3. Check system tray is available
    if not TrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(
            None,
            "USB Guard",
            "System tray is not available on this system."
        )
        sys.exit(1)

    # 4. Build main window (pass device_control module)
    window = MainWindow(device_control=dc)

    # 5. Build tray icon
    tray = TrayIcon(main_window=window, app=app)
    tray.show()

    # 6. Hook tray notifications into main window events
    #    Wrap on_device_arrived to also trigger tray notifications
    original_handler = window.on_device_arrived

    def on_device_arrived_with_notify(device_info: dict):
        # Call the original handler (updates UI)
        original_handler(device_info)

        # Trigger appropriate tray notification
        name   = device_info.get("name",   "Unknown Device")
        vid    = device_info.get("vid",    "0000")
        pid    = device_info.get("pid",    "0000")
        is_hid = device_info.get("is_hid", False)

        import whitelist as wl
        serial = device_info.get("serial", "N/A")

        if wl.is_whitelisted(vid, pid, serial):
            pass  # No notification for known devices
        elif wl.is_blacklisted(vid, pid, serial):
            tray.notify_blocked(name, vid, pid)
        elif is_hid:
            
            tray.notify_hid_danger(name)
        else:
            tray.notify_blocked(name, vid, pid)

    # 7. Start USB monitor thread
    monitor = USBMonitor(
        on_device_arrived=on_device_arrived_with_notify
    )
    monitor.start()

    # 8. Show main window on first launch
    window.show()

    # 9. Run the app
    sys.exit(app.exec())


if __name__ == "__main__":
    main()