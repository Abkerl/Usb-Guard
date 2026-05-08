from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QColor, QPalette


# ─────────────────────────────────────────────
# WHAT COULD'VE HAPPENED — shown for HID devices
# ─────────────────────────────────────────────

_BADUSB_CONSEQUENCES = [
    ("💻", "Open a hidden PowerShell window",
           "Bypasses your terminal history and UAC prompts."),
    ("🛡", "Disable Windows Defender",
           "Turns off realtime protection, leaving your system exposed."),
    ("⬇", "Download & run a remote payload",
           "Fetches malware from an attacker-controlled server silently."),
    ("🔑", "Dump your saved credentials",
           "Extracts passwords from LSASS memory and browser storage."),
    ("📡", "Open a reverse shell",
           "Gives an attacker live remote access to your machine."),
    ("🔁", "Install a persistence backdoor",
           "Adds itself to registry startup — survives reboots."),
    ("🗑", "Wipe Windows event logs",
           "Erases all evidence of the intrusion from your system."),
]


class AlertDialog(QDialog):
    """
    Popup shown when an unknown USB device is detected.
    Emits approved(device_info) or blocked(device_info) signal.
    """

    approved = pyqtSignal(dict)
    blocked  = pyqtSignal(dict)

    def __init__(self, device_info: dict, parent=None):
        super().__init__(parent)
        self.device_info = device_info
        self._build_ui()

    def _build_ui(self):
        self.setWindowTitle("USB Guard — Unknown Device Detected")
        self.setModal(True)
        self.setWindowFlags(
            Qt.WindowType.Dialog |
            Qt.WindowType.WindowStaysOnTopHint
        )

        is_hid = self.device_info.get("is_hid", False)
        self.setFixedWidth(500 if is_hid else 460)

        self.setStyleSheet("""
            QDialog {
                background-color: #0f1117;
                border: 1px solid #ff3b3b;
                border-radius: 12px;
            }
            QLabel {
                color: #e2e8f0;
                background: transparent;
            }
            QFrame#card {
                background-color: #181c23;
                border: 1px solid #1e2530;
                border-radius: 10px;
            }
            QFrame#consequenceCard {
                background-color: rgba(255, 59, 59, 0.05);
                border: 1px solid rgba(255, 59, 59, 0.25);
                border-radius: 10px;
            }
            QFrame#consequenceRow {
                background: transparent;
                border: none;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        # ── Header ───────────────────────────────────────────────
        header = QHBoxLayout()

        icon = QLabel("⚠️")
        icon.setFont(QFont("Segoe UI Emoji", 28))
        icon.setFixedWidth(50)

        title_col = QVBoxLayout()
        title = QLabel("Unknown USB Device Detected!")
        title.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        title.setStyleSheet("color: #ffb800;")

        sub = QLabel("Device has been blocked until you decide.")
        sub.setFont(QFont("Segoe UI", 9))
        sub.setStyleSheet("color: #4a5568;")

        title_col.addWidget(title)
        title_col.addWidget(sub)
        title_col.setSpacing(2)

        header.addWidget(icon)
        header.addLayout(title_col)
        root.addLayout(header)

        # ── Divider ──────────────────────────────────────────────
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #1e2530;")
        root.addWidget(line)

        # ── Device Info Card ─────────────────────────────────────
        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 14, 16, 14)
        card_layout.setSpacing(8)

        fields = [
            ("Device Name",   self.device_info.get("name",      "Unknown")),
            ("Type",          self.device_info.get("type",      "Unknown")),
            ("VID",           self.device_info.get("vid",       "0000")),
            ("PID",           self.device_info.get("pid",       "0000")),
            ("Serial Number", self.device_info.get("serial",    "N/A")),
            ("Device ID",     self.device_info.get("device_id", "N/A")),
        ]

        for label_text, value_text in fields:
            row = QHBoxLayout()
            row.setSpacing(8)

            lbl = QLabel(f"{label_text}:")
            lbl.setFont(QFont("Consolas", 9))
            lbl.setStyleSheet("color: #4a5568;")
            lbl.setFixedWidth(110)

            val = QLabel(str(value_text))
            val.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
            val.setStyleSheet("color: #e2e8f0;")
            val.setWordWrap(True)

            row.addWidget(lbl)
            row.addWidget(val, 1)
            card_layout.addLayout(row)

        root.addWidget(card)

        # ── HID Warning ──────────────────────────────────────────
        if is_hid:
            hid_warn = QLabel(
                "🚨  HID device detected — this could be a BadUSB / keystroke injector.\n"
                "    Only approve if you physically recognize this device."
            )
            hid_warn.setFont(QFont("Segoe UI", 9))
            hid_warn.setStyleSheet(
                "color: #ff6b6b;"
                "background: rgba(255,59,59,0.08);"
                "border: 1px solid rgba(255,59,59,0.25);"
                "border-radius: 8px;"
                "padding: 10px;"
            )
            hid_warn.setWordWrap(True)
            root.addWidget(hid_warn)

            # ── FEATURE: What Could've Happened Panel ────────────
            root.addWidget(self._build_consequences_panel())

        # ── Buttons ──────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        btn_approve = QPushButton("✓  Approve & Enable")
        btn_approve.setFixedHeight(42)
        btn_approve.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        btn_approve.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_approve.setStyleSheet("""
            QPushButton {
                background-color: #00e5a0;
                color: #000;
                border: none;
                border-radius: 8px;
            }
            QPushButton:hover   { background-color: #00c988; }
            QPushButton:pressed { background-color: #00a870; }
        """)

        btn_block = QPushButton("✕  Block & Blacklist")
        btn_block.setFixedHeight(42)
        btn_block.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        btn_block.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_block.setStyleSheet("""
            QPushButton {
                background-color: #ff3b3b;
                color: #fff;
                border: none;
                border-radius: 8px;
            }
            QPushButton:hover   { background-color: #e03030; }
            QPushButton:pressed { background-color: #c02828; }
        """)

        btn_approve.clicked.connect(self._on_approve)
        btn_block.clicked.connect(self._on_block)

        btn_row.addWidget(btn_approve)
        btn_row.addWidget(btn_block)
        root.addLayout(btn_row)

    # ─────────────────────────────────────────
    # FEATURE 3 — WHAT COULD'VE HAPPENED PANEL
    # ─────────────────────────────────────────

    def _build_consequences_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("consequenceCard")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        # Title
        title_row = QHBoxLayout()
        skull = QLabel("💀")
        skull.setFont(QFont("Segoe UI Emoji", 14))
        skull.setFixedWidth(26)

        title_lbl = QLabel("What Could've Happened Without USB Guard:")
        title_lbl.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        title_lbl.setStyleSheet("color: #ff6b6b;")

        title_row.addWidget(skull)
        title_row.addWidget(title_lbl)
        title_row.addStretch()
        layout.addLayout(title_row)

        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet("color: rgba(255,59,59,0.2);")
        layout.addWidget(div)

        # Consequence rows
        for emoji, action, detail in _BADUSB_CONSEQUENCES:
            row_widget = QFrame()
            row_widget.setObjectName("consequenceRow")
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(8)

            em_lbl = QLabel(emoji)
            em_lbl.setFont(QFont("Segoe UI Emoji", 11))
            em_lbl.setFixedWidth(22)

            text_col = QVBoxLayout()
            text_col.setSpacing(0)

            action_lbl = QLabel(action)
            action_lbl.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            action_lbl.setStyleSheet("color: #e2e8f0;")

            detail_lbl = QLabel(detail)
            detail_lbl.setFont(QFont("Segoe UI", 8))
            detail_lbl.setStyleSheet("color: #4a5568;")
            detail_lbl.setWordWrap(True)

            text_col.addWidget(action_lbl)
            text_col.addWidget(detail_lbl)

            row_layout.addWidget(em_lbl)
            row_layout.addLayout(text_col, 1)
            layout.addWidget(row_widget)

        # Footer
        footer = QLabel("USB Guard blocked this device instantly. These actions never ran.")
        footer.setFont(QFont("Segoe UI", 8))
        footer.setStyleSheet(
            "color: #00e5a0;"
            "background: rgba(0,229,160,0.07);"
            "border: 1px solid rgba(0,229,160,0.2);"
            "border-radius: 6px;"
            "padding: 6px 10px;"
        )
        footer.setWordWrap(True)
        layout.addWidget(footer)

        return panel

    # ─────────────────────────────────────────
    # HANDLERS
    # ─────────────────────────────────────────

    def _on_approve(self):
        self.approved.emit(self.device_info)
        self.accept()

    def _on_block(self):
        self.blocked.emit(self.device_info)
        self.reject()