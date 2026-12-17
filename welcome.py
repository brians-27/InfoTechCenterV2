"""
Welcome / Home Hub Screen for CarOS (PySide6).
"""

import random
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QCursor, QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

WELCOME_MESSAGES = [
    "Welcome back, {name}. All systems nominal.",
    "Good to see you, {name}. Ready for the road ahead.",
    "Driver profile loaded. Welcome, {name}.",
    "Telemetry online — where are we heading today, {name}?",
    "Cabin primed and diagnostics green. Welcome, {name}.",
    "Hello, {name}. Navigation and weather feeds are standing by.",
    "Engines ready, {name}. Safe travels today.",
    "Welcome aboard, {name}. CarOS is at your command.",
    "Systems calibrated for {name}. Have a smooth drive.",
    "Great to have you behind the wheel, {name}.",
    "All sensors active. Let's hit the road, {name}.",
    "Welcome, {name}. Your personalized cockpit is ready.",
]


class ClickableFrame(QFrame):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class WelcomePage(QWidget):
    """
    Initial landing view. Prompts the user for their name, runs a smooth
    fade-out/fade-in transition with randomized personalized welcome messages,
    and reveals navigation buttons to launch Weather, Diagnostics, or Media/Browser.
    """

    BG = "#0a0a0a"
    ACCENT_COLOR = "#c9a227"
    ACCENT_HOVER = "#d4b03a"
    TEXT_PRIMARY = "#e8e6e3"
    TEXT_SECONDARY = "#8a8a8a"
    ERROR_COLOR = "#b04a3a"
    CARD_BG = "#141414"
    CARD_HOVER = "#1e1e1e"

    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller

        self._submitted = False
        self._animating = False
        self._pending_name = ""
        self._last_msg_idx = -1

        self._fade_out_anim = None
        self._fade_in_anim = None

        self._setup_ui()

    @staticmethod
    def _lerp_color(c1: str, c2: str, t: float) -> str:
        col1 = QColor(c1)
        col2 = QColor(c2)
        r = int(col1.red() + (col2.red() - col1.red()) * t)
        g = int(col1.green() + (col2.green() - col1.green()) * t)
        b = int(col1.blue() + (col2.blue() - col1.blue()) * t)
        return f"#{r:02x}{g:02x}{b:02x}"

    def _pick_welcome_message(self, name: str) -> str:
        hour = datetime.now().hour
        if hour < 12:
            tod_msg = f"Good morning, {name}. Ready for today's drive."
        elif hour < 18:
            tod_msg = f"Good afternoon, {name}. All telemetry systems online."
        else:
            tod_msg = f"Good evening, {name}. Night cockpit mode active."

        pool = WELCOME_MESSAGES + [tod_msg]
        choices = [i for i in range(len(pool)) if i != self._last_msg_idx]
        idx = random.choice(choices)
        self._last_msg_idx = idx
        return pool[idx].format(name=name)

    def _setup_ui(self):
        self.setStyleSheet(f"background-color: {self.BG};")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(2, 2, 2, 2)
        outer.setSpacing(0)

        main_frame = QFrame(self)
        main_frame.setStyleSheet(
            f"QFrame#WelcomeMain {{ background-color: {self.BG}; border: 1px solid #2a2a2a; }}"
        )
        main_frame.setObjectName("WelcomeMain")
        outer.addWidget(main_frame)

        root_layout = QVBoxLayout(main_frame)
        root_layout.setContentsMargins(40, 25, 40, 18)
        root_layout.setSpacing(0)

        # Top Bar
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)

        brand_lbl = QLabel("I n f o  T e c h  C e n t e r")
        brand_lbl.setFont(QFont("Helvetica Neue", 12))
        brand_lbl.setStyleSheet(f"color: {self.TEXT_SECONDARY}; border: none; background: transparent;")
        top_bar.addWidget(brand_lbl)
        top_bar.addStretch()

        dot_lbl = QLabel("●")
        dot_lbl.setFont(QFont("Helvetica", 10))
        dot_lbl.setStyleSheet(f"color: {self.ACCENT_COLOR}; border: none; background: transparent;")
        active_lbl = QLabel("SYSTEM ACTIVE")
        active_lbl.setFont(QFont("Helvetica Neue", 10))
        active_lbl.setStyleSheet(f"color: {self.TEXT_SECONDARY}; border: none; background: transparent;")
        top_bar.addWidget(dot_lbl)
        top_bar.addWidget(active_lbl)
        root_layout.addLayout(top_bar)

        # Center Content Area
        center_widget = QWidget(main_frame)
        center_widget.setStyleSheet("background: transparent; border: none;")
        self.center_layout = QVBoxLayout(center_widget)
        self.center_layout.setContentsMargins(20, 20, 20, 20)
        self.center_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.time_label = QLabel("")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_label.setFont(QFont("SF Mono", 60))
        self.time_label.setStyleSheet(f"color: {self.TEXT_PRIMARY}; background: transparent;")
        self.center_layout.addWidget(self.time_label)

        self.date_label = QLabel("")
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.date_label.setFont(QFont("Helvetica Neue", 15))
        self.date_label.setStyleSheet(f"color: {self.TEXT_SECONDARY}; background: transparent;")
        self.center_layout.addSpacing(8)
        self.center_layout.addWidget(self.date_label)

        self.center_layout.addSpacing(20)
        divider = QFrame(center_widget)
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #2a2a2a; border: none;")
        self.center_layout.addWidget(divider)
        self.center_layout.addSpacing(20)

        # Name Input Section
        self.input_frame = QWidget(center_widget)
        self.input_frame.setStyleSheet("background: transparent;")
        input_layout = QVBoxLayout(self.input_frame)
        input_layout.setContentsMargins(0, 0, 0, 0)
        input_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.identify_label = QLabel("IDENTIFY YOURSELF")
        self.identify_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.identify_label.setFont(QFont("Helvetica Neue", 11))
        self.identify_label.setStyleSheet(f"color: {self.TEXT_SECONDARY};")
        input_layout.addWidget(self.identify_label)
        input_layout.addSpacing(16)

        self.entry_container = QFrame(self.input_frame)
        self.entry_container.setStyleSheet(
            "QFrame { background-color: #1a1a1a; border: 1px solid #333333; }"
        )
        entry_box = QHBoxLayout(self.entry_container)
        entry_box.setContentsMargins(20, 14, 20, 14)

        self.name_entry = QLineEdit(self.entry_container)
        self.name_entry.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_entry.setFixedWidth(340)
        self.name_entry.setFont(QFont("Helvetica Neue", 16))
        self.name_entry.setStyleSheet(
            f"QLineEdit {{ background: #1a1a1a; color: {self.TEXT_PRIMARY}; border: none; }}"
        )
        self.name_entry.returnPressed.connect(self.show_welcome)
        self.name_entry.installEventFilter(self)
        entry_box.addWidget(self.name_entry)
        input_layout.addWidget(self.entry_container, alignment=Qt.AlignmentFlag.AlignCenter)
        input_layout.addSpacing(24)

        self.submit_btn = QPushButton("ENTER", self.input_frame)
        self.submit_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.submit_btn.setFont(QFont("Helvetica Neue", 12, QFont.Weight.Bold))
        self.submit_btn.setStyleSheet(
            f"QPushButton {{ background-color: {self.ACCENT_COLOR}; color: {self.BG}; "
            f"padding: 12px 42px; border: none; }}"
            f"QPushButton:hover:!disabled {{ background-color: {self.ACCENT_HOVER}; }}"
        )
        self.submit_btn.clicked.connect(self.show_welcome)
        input_layout.addWidget(self.submit_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        self.center_layout.addWidget(self.input_frame)

        # Welcome Greeting Label + Shuffle Greeting Pill
        self.welcome_font = QFont("Helvetica Neue", 18)
        self.welcome_label = QLabel("")
        self.welcome_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.welcome_label.setWordWrap(True)
        self.welcome_label.setMaximumWidth(900)
        self.welcome_label.setFont(self.welcome_font)
        self.welcome_label.setStyleSheet(f"color: {self.BG}; background: transparent;")
        self.center_layout.addWidget(self.welcome_label, alignment=Qt.AlignmentFlag.AlignCenter)

        self.shuffle_btn = QPushButton("↻ New Greeting", center_widget)
        self.shuffle_btn.hide()
        self.shuffle_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.shuffle_btn.setFont(QFont("Helvetica Neue", 9, QFont.Weight.Bold))
        self.shuffle_btn.setStyleSheet(
            f"QPushButton {{ background-color: #161616; color: {self.TEXT_SECONDARY}; "
            f"padding: 4px 12px; border: none; }}"
            f"QPushButton:hover {{ background-color: #1f1f1f; color: {self.ACCENT_COLOR}; }}"
        )
        self.shuffle_btn.clicked.connect(self.cycle_greeting)
        self.center_layout.addSpacing(8)
        self.center_layout.addWidget(self.shuffle_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        # Navigation Buttons Container (revealed after welcome greeting fades in)
        self.nav_buttons_widget = QWidget(center_widget)
        self.nav_buttons_widget.hide()
        self.nav_buttons_widget.setStyleSheet("background: transparent;")
        nav_row = QHBoxLayout(self.nav_buttons_widget)
        nav_row.setContentsMargins(0, 24, 0, 0)
        nav_row.setSpacing(24)

        nav_row.addWidget(
            self._build_nav_card(
                icon="⛅",
                title="WEATHER TELEMETRY",
                subtitle="Live NWS Forecast & Road Conditions",
                accent="#3b9eff",
                command=lambda: self.controller.show_page("weather"),
            )
        )
        nav_row.addWidget(
            self._build_nav_card(
                icon="⛽",
                title="FUEL & DIAGNOSTICS",
                subtitle="Fuel Range, Speedometer, Tires & Diagnostics",
                accent="#35D6C2",
                command=lambda: self.controller.show_page("diagnostics"),
            )
        )
        nav_row.addWidget(
            self._build_nav_card(
                icon="▶",
                title="WEB & MEDIA BROWSER",
                subtitle="YouTube, YouTube Music & Web Links",
                accent="#ff9f1c",
                command=lambda: self.controller.show_page("music"),
            )
        )
        self.center_layout.addWidget(self.nav_buttons_widget, alignment=Qt.AlignmentFlag.AlignCenter)

        root_layout.addWidget(center_widget, stretch=1)

        # Bottom Bar
        bottom_bar = QHBoxLayout()
        bottom_bar.setContentsMargins(0, 0, 0, 0)
        left_foot = QLabel("LOCAL TIME  •  PRESS ESC TO EXIT FULLSCREEN")
        left_foot.setFont(QFont("Helvetica Neue", 9))
        left_foot.setStyleSheet("color: #4a4a4a; border: none; background: transparent;")
        right_foot = QLabel("CAR OS UNIFIED v3.0")
        right_foot.setFont(QFont("Helvetica Neue", 9))
        right_foot.setStyleSheet("color: #4a4a4a; border: none; background: transparent;")
        bottom_bar.addWidget(left_foot)
        bottom_bar.addStretch()
        bottom_bar.addWidget(right_foot)
        root_layout.addLayout(bottom_bar)

        self.name_entry.setFocus()

    def eventFilter(self, obj, event):
        if obj is self.name_entry and not self._submitted:
            if event.type() == event.Type.FocusIn:
                self.entry_container.setStyleSheet(
                    f"QFrame {{ background-color: #1a1a1a; border: 1px solid {self.ACCENT_COLOR}; }}"
                )
            elif event.type() == event.Type.FocusOut:
                self.entry_container.setStyleSheet(
                    "QFrame { background-color: #1a1a1a; border: 1px solid #333333; }"
                )
        return super().eventFilter(obj, event)

    def _build_nav_card(self, icon: str, title: str, subtitle: str, accent: str, command):
        card = ClickableFrame()
        card.setStyleSheet(
            f"QFrame {{ background-color: {self.CARD_BG}; border: 1px solid #2f2f2f; }}"
            f"QFrame:hover {{ background-color: {self.CARD_HOVER}; border: 1px solid {accent}; }}"
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_lbl = QLabel(icon)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setFont(QFont("Segoe UI", 26))
        icon_lbl.setStyleSheet(f"color: {accent}; border: none; background: transparent;")
        layout.addWidget(icon_lbl)
        layout.addSpacing(8)

        title_lbl = QLabel(title)
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setFont(QFont("Helvetica Neue", 13, QFont.Weight.Bold))
        title_lbl.setStyleSheet(f"color: {self.TEXT_PRIMARY}; border: none; background: transparent;")
        layout.addWidget(title_lbl)

        sub_lbl = QLabel(subtitle)
        sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub_lbl.setFont(QFont("Helvetica Neue", 10))
        sub_lbl.setStyleSheet(f"color: {self.TEXT_SECONDARY}; border: none; background: transparent;")
        layout.addWidget(sub_lbl)
        layout.addSpacing(14)

        open_lbl = QLabel("OPEN MODULE  →")
        open_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        open_lbl.setFont(QFont("Helvetica Neue", 10, QFont.Weight.Bold))
        open_lbl.setStyleSheet(
            f"background-color: {accent}; color: #080a0e; padding: 6px 16px; border: none;"
        )
        layout.addWidget(open_lbl)

        card.clicked.connect(command)
        return card

    def on_show(self):
        if self._submitted and not self._animating and self._pending_name:
            self.cycle_greeting()

    def cycle_greeting(self):
        if self._pending_name:
            self.welcome_label.setText(self._pick_welcome_message(self._pending_name))

    def update_clock(self, now: datetime):
        self.time_label.setText(now.strftime("%I:%M:%S %p"))
        self.date_label.setText(now.strftime("%A, %B %d").upper())

    def show_welcome(self):
        if self._submitted or self._animating:
            return

        name = self.name_entry.text().strip()
        if not name:
            self.welcome_label.setStyleSheet(f"color: {self.ERROR_COLOR}; background: transparent;")
            self.welcome_label.setText("NAME REQUIRED")
            QTimer.singleShot(1500, self._clear_error)
            return

        self._submitted = True
        self._animating = True
        self._pending_name = name
        self.controller.set_user_name(name)

        self.name_entry.setDisabled(True)
        self.submit_btn.setDisabled(True)

        self._fade_out_anim = QVariantAnimation(self)
        self._fade_out_anim.setStartValue(0.0)
        self._fade_out_anim.setEndValue(1.0)
        self._fade_out_anim.setDuration(360)
        self._fade_out_anim.valueChanged.connect(self._on_fade_out_step)
        self._fade_out_anim.finished.connect(self._collapse_input)
        self._fade_out_anim.start()

    def _clear_error(self):
        if not self._submitted:
            self.welcome_label.setText("")
            self.welcome_label.setStyleSheet(f"color: {self.BG}; background: transparent;")

    def _on_fade_out_step(self, val):
        t = float(val)
        fade = lambda c: self._lerp_color(c, self.BG, t)
        self.name_entry.setStyleSheet(
            f"QLineEdit {{ background: #1a1a1a; color: {fade(self.TEXT_PRIMARY)}; border: none; }}"
        )
        self.entry_container.setStyleSheet(
            f"QFrame {{ background-color: #1a1a1a; border: 1px solid {fade('#333333')}; }}"
        )
        self.identify_label.setStyleSheet(f"color: {fade(self.TEXT_SECONDARY)};")
        self.submit_btn.setStyleSheet(
            f"QPushButton {{ background-color: {fade(self.ACCENT_COLOR)}; color: {fade(self.BG)}; "
            f"padding: 12px 42px; border: none; }}"
        )

    def _collapse_input(self):
        self.input_frame.hide()
        self.welcome_label.setText(self._pick_welcome_message(self._pending_name))

        self._fade_in_anim = QVariantAnimation(self)
        self._fade_in_anim.setStartValue(0.0)
        self._fade_in_anim.setEndValue(1.0)
        self._fade_in_anim.setDuration(480)
        self._fade_in_anim.valueChanged.connect(self._on_fade_in_step)
        self._fade_in_anim.finished.connect(self._finish_welcome_reveal)
        self._fade_in_anim.start()

    def _on_fade_in_step(self, val):
        t = float(val)
        col = self._lerp_color(self.BG, self.ACCENT_COLOR, t)
        self.welcome_label.setStyleSheet(f"color: {col}; background: transparent;")
        f = QFont("Helvetica Neue", int(18 + 7 * t))
        self.welcome_label.setFont(f)

    def _finish_welcome_reveal(self):
        self._animating = False
        self.shuffle_btn.show()
        self.nav_buttons_widget.show()