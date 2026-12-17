"""
Main entry point for CarOS Unified Infotainment System (PySide6).
"""

import sys
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget

from diagnostics import DiagnosticsPage
from music import MusicPage
from weather import WeatherPage
from welcome import WelcomePage


class UnifiedCarOSApp(QMainWindow):
    """
    Root application window managing screen resolution scaling, fullscreen toggles,
    shared clock synchronization, and page navigation between Welcome, Weather,
    Diagnostics, and Media/Browser screens.
    """

    PAGE_INDEX = {
        "welcome": 0,
        "weather": 1,
        "diagnostics": 2,
        "music": 3,
    }

    def __init__(self):
        super().__init__()

        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        screen_width = avail.width() if avail else 1600
        screen_height = avail.height() if avail else 900
        self.scale = max(0.70, min(1.30, min(screen_width / 1600.0, screen_height / 900.0)))

        self.user_name = ""
        self.shared_cabin_temp = 72
        self.live_outside_temp = None
        self.live_outside_city = ""

        self.setWindowTitle("CarOS — Info Tech Center")
        self.resize(screen_width, screen_height)
        self.setMinimumSize(960, 620)
        self.setStyleSheet("QMainWindow { background-color: #050709; }")

        self.stack = QStackedWidget(self)
        self.stack.setStyleSheet("QStackedWidget { background-color: #050709; }")
        self.setCentralWidget(self.stack)

        self.welcome_page = WelcomePage(self, self)
        self.weather_page = WeatherPage(self, self)
        self.diagnostics_page = DiagnosticsPage(self, self, scale=self.scale)
        self.music_page = MusicPage(self, self)

        self.pages = {
            "welcome": self.welcome_page,
            "weather": self.weather_page,
            "diagnostics": self.diagnostics_page,
            "music": self.music_page,
        }

        self.stack.addWidget(self.welcome_page)
        self.stack.addWidget(self.weather_page)
        self.stack.addWidget(self.diagnostics_page)
        self.stack.addWidget(self.music_page)

        QShortcut(QKeySequence(Qt.Key.Key_F11), self, activated=self._toggle_fullscreen)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, activated=self._exit_fullscreen)

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._tick_clock)
        self.clock_timer.start(1000)

        self.showFullScreen()
        self._tick_clock()
        self.show_page("welcome")

    def set_user_name(self, name: str):
        self.user_name = name

    def set_shared_cabin_temp(self, temp_f: int):
        self.shared_cabin_temp = temp_f
        if hasattr(self.weather_page, "sync_cabin_temp"):
            self.weather_page.sync_cabin_temp(temp_f)

    def set_live_outside_weather(self, temp_f, city_name: str):
        self.live_outside_temp = temp_f
        self.live_outside_city = city_name

    def show_page(self, page_key: str):
        idx = self.PAGE_INDEX.get(page_key)
        page = self.pages.get(page_key)
        if idx is not None and page is not None:
            self.stack.setCurrentIndex(idx)
            if hasattr(page, "on_show"):
                page.on_show()

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _exit_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()

    def _tick_clock(self):
        now = datetime.now()
        for page in self.pages.values():
            if hasattr(page, "update_clock"):
                page.update_clock(now)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = UnifiedCarOSApp()
    window.show()
    sys.exit(app.exec())