from PyQt6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PyQt6.QtCore import Qt, QSize


# ─────────────────────────────────────────────
# GENERATE TRAY ICON PROGRAMMATICALLY
# (No external image files needed)
# ─────────────────────────────────────────────

def _make_icon(color: str) -> QIcon:
    """
    Draw a simple shield icon using QPainter.
    color: '#00e5a0' for active, '#ff3b3b' for disabled
    """
    size = 64
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)

    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Shield background
    shield_color = QColor(color)
    painter.setBrush(shield_color)
    painter.setPen(Qt.PenStyle.NoPen)

    # Draw shield shape as a rounded rect + triangle bottom
    painter.drawRoundedRect(8, 4, 48, 40, 8, 8)

    # Triangle point at bottom
    from PyQt6.QtGui import QPolygon
    from PyQt6.QtCore import QPoint
    triangle = QPolygon([
        QPoint(8,  36),
        QPoint(56, 36),
        QPoint(32, 60),
    ])
    painter.drawPolygon(triangle)

    # Letter "U" in center
    painter.setPen(QColor("#0f1117"))
    painter.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
    painter.drawText(px.rect(), Qt.AlignmentFlag.AlignCenter, "U")

    painter.end()
    return QIcon(px)


ICON_ACTIVE   = None
ICON_DISABLED = None


def _get_icons():
    global ICON_ACTIVE, ICON_DISABLED
    if ICON_ACTIVE is None:
        ICON_ACTIVE   = _make_icon("#00e5a0")
        ICON_DISABLED = _make_icon("#ff3b3b")


# ─────────────────────────────────────────────
# TRAY CLASS
# ─────────────────────────────────────────────

class TrayIcon(QSystemTrayIcon):

    def __init__(self, main_window, app: QApplication):
        _get_icons()
        super().__init__(ICON_ACTIVE)
        self.main_window = main_window
        self.app = app
        self._protection_on = True

        self.setToolTip("USB Guard — Protection Active")
        self._build_menu()

        # Single click → show/hide window
        self.activated.connect(self._on_activated)

    # ─────────────────────────────────────────
    # MENU
    # ─────────────────────────────────────────

    def _build_menu(self):
        menu = QMenu()
        menu.setStyleSheet("""
            QMenu {
                background-color: #111318;
                color: #e2e8f0;
                border: 1px solid #1e2530;
                border-radius: 8px;
                padding: 4px;
                font-family: 'Segoe UI';
                font-size: 13px;
            }
            QMenu::item {
                padding: 8px 20px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #1e2530;
                color: #00e5a0;
            }
            QMenu::separator {
                height: 1px;
                background: #1e2530;
                margin: 4px 8px;
            }
        """)

        # Status label (non-clickable)
        self._status_action = menu.addAction("● Protection Active")
        self._status_action.setEnabled(False)
        self._status_action.setFont(QFont("Consolas", 10))

        menu.addSeparator()

        # Open dashboard
        open_action = menu.addAction("🖥  Open Dashboard")
        open_action.triggered.connect(self._show_window)

        menu.addSeparator()

        # Toggle protection
        self._toggle_action = menu.addAction("⛔  Disable Protection")
        self._toggle_action.triggered.connect(self._toggle_protection)

        menu.addSeparator()

        # Quit
        quit_action = menu.addAction("✕  Quit USB Guard")
        quit_action.triggered.connect(self._quit)

        self.setContextMenu(menu)

    # ─────────────────────────────────────────
    # NOTIFICATIONS
    # ─────────────────────────────────────────

    def notify_blocked(self, device_name: str, vid: str, pid: str):
        """Show tray balloon when a device is auto-blocked."""
        self.showMessage(
            "🚨 USB Blocked",
            f"{device_name}\nVID: {vid}  PID: {pid}\nDevice blocked — waiting for your approval.",
            QSystemTrayIcon.MessageIcon.Warning,
            5000  # 5 seconds
        )

    def notify_allowed(self, device_name: str):
        """Show tray balloon when a device is allowed."""
        self.showMessage(
            "✅ USB Allowed",
            f"{device_name} has been approved and enabled.",
            QSystemTrayIcon.MessageIcon.Information,
            3000
        )

    def notify_hid_danger(self, device_name: str):
        """Extra warning for HID devices."""
        self.showMessage(
            "⚠️ DANGER — HID Device Detected!",
            f"{device_name}\nThis could be a BadUSB / keystroke injector.\nDevice has been blocked. Please review.",
            QSystemTrayIcon.MessageIcon.Critical,
            8000  # 8 seconds
        )

    # ─────────────────────────────────────────
    # HANDLERS
    # ─────────────────────────────────────────

    def _on_activated(self, reason):
        """Single click on tray icon → toggle window."""
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._show_window()

    def _show_window(self):
        self.main_window.show()
        self.main_window.raise_()
        self.main_window.activateWindow()

    def _toggle_protection(self):
        self._protection_on = not self._protection_on

        if self._protection_on:
            self.setIcon(ICON_ACTIVE)
            self.setToolTip("USB Guard — Protection Active")
            self._status_action.setText("● Protection Active")
            self._toggle_action.setText("⛔  Disable Protection")
        else:
            self.setIcon(ICON_DISABLED)
            self.setToolTip("USB Guard — Protection DISABLED")
            self._status_action.setText("● Protection Disabled")
            self._toggle_action.setText("✅  Enable Protection")

        # Sync with main window
        self.main_window._toggle_protection()

    def _quit(self):
        self.hide()
        self.app.quit()