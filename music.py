"""
YouTube & YouTube Music Web Browser Screen for CarOS (PySide6 + QtWebEngine).

Storage is strictly in-memory by default so testing and GitHub commits stay clean.
Data is only written to disk when the user explicitly clicks 'Save'.
"""

import json
import os
from datetime import datetime

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QCursor, QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWebEngineCore import QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

YOUTUBE_URL = "https://www.youtube.com"
YOUTUBE_MUSIC_URL = "https://music.youtube.com"
SAVE_FILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "caros_music_saved.json")

DEFAULT_PRESETS = [
    ("YouTube", YOUTUBE_URL),
    ("YouTube Music", YOUTUBE_MUSIC_URL),
    ("Lo-Fi Beats", "https://www.youtube.com/results?search_query=lofi+hip+hop+radio"),
    ("Road Trip Mix", "https://music.youtube.com/search?q=road+trip+playlist"),
]


class MusicPage(QWidget):
    """
    Infotainment media browser for YouTube and YouTube Music with manual-only
    Save / Clear persistence controls.
    """

    BG = "#080b10"
    PANEL = "#121722"
    PANEL_2 = "#19202e"
    PANEL_HOVER = "#232c3f"
    BORDER = "#252f42"
    TEXT = "#f1f5f9"
    MUTED = "#8793a8"
    ACCENT = "#ff4e45"
    ACCENT_HOVER = "#ff6b63"
    MUSIC_ACCENT = "#ff9f1c"
    SUCCESS = "#34d399"
    WARN = "#f2b957"
    ERROR = "#ff6b6b"

    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller

        self.last_youtube_url = YOUTUBE_URL
        self.last_music_url = YOUTUBE_MUSIC_URL
        self.presets = list(DEFAULT_PRESETS)

        # Off-the-record profile = memory only, no automatic disk writes
        self.profile = QWebEngineProfile(self)
        self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
        self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)

        self._build_ui()
        self._load_saved_snapshot_into_memory()
        self.url_bar.setText(self.last_music_url)
        self.web_view.setUrl(QUrl(self.last_music_url))

    def _btn(self, text: str, cmd, bg: str = None, fg: str = None, hover_bg: str = None) -> QPushButton:
        bg = bg or self.PANEL_2
        fg = fg or self.TEXT
        hover_bg = hover_bg or self.PANEL_HOVER
        btn = QPushButton(text)
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {bg}; color: {fg}; padding: 6px 12px; border: none; }}"
            f"QPushButton:hover {{ background-color: {hover_bg}; }}"
        )
        btn.clicked.connect(cmd)
        return btn

    def _build_ui(self):
        self.setStyleSheet(f"background-color: {self.BG};")
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 12, 18, 10)
        root.setSpacing(8)

        # Top Header Bar
        top = QFrame(self)
        top.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        top_lay = QHBoxLayout(top)
        top_lay.setContentsMargins(14, 8, 14, 8)

        brand_dot = QLabel("▶")
        brand_dot.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        brand_dot.setStyleSheet(f"color: {self.ACCENT}; border: none; background: transparent;")
        brand_txt = QLabel(" CarOS")
        brand_txt.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        brand_txt.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")
        mod_txt = QLabel("  |  MEDIA & WEB BROWSER")
        mod_txt.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        mod_txt.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")

        top_lay.addWidget(brand_dot)
        top_lay.addWidget(brand_txt)
        top_lay.addWidget(mod_txt)
        top_lay.addSpacing(12)

        top_lay.addWidget(
            self._btn("♪ YouTube Music", lambda: self.navigate_to(self.last_music_url), bg=self.MUSIC_ACCENT, fg="#090c10")
        )
        top_lay.addWidget(
            self._btn("▶ YouTube", lambda: self.navigate_to(self.last_youtube_url), bg=self.ACCENT, fg="#ffffff")
        )
        top_lay.addStretch()

        # Manual-only Save & Clear buttons
        top_lay.addWidget(self._btn("💾 Save", self.save_to_disk, bg="#163529", fg=self.SUCCESS, hover_bg="#1e4938"))
        top_lay.addWidget(self._btn("🗑 Clear Saved", self.clear_saved_disk))
        top_lay.addSpacing(6)

        top_lay.addWidget(self._btn("⛅ Weather", lambda: self.controller.show_page("weather")))
        top_lay.addWidget(self._btn("⛽ Diagnostics", lambda: self.controller.show_page("diagnostics")))
        top_lay.addWidget(self._btn("⌂ Home", lambda: self.controller.show_page("welcome")))

        clock_box = QVBoxLayout()
        clock_box.setSpacing(0)
        clock_box.setContentsMargins(10, 0, 0, 0)
        self.clock_lbl = QLabel("")
        self.clock_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.clock_lbl.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        self.clock_lbl.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")
        self.date_lbl = QLabel("")
        self.date_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.date_lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        self.date_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
        clock_box.addWidget(self.clock_lbl)
        clock_box.addWidget(self.date_lbl)
        top_lay.addLayout(clock_box)

        root.addWidget(top)

        # Navigation & Address Bar
        nav_bar = QFrame(self)
        nav_bar.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        nav_lay = QHBoxLayout(nav_bar)
        nav_lay.setContentsMargins(10, 6, 10, 6)
        nav_lay.setSpacing(6)

        self.web_view = QWebEngineView(self)
        self.web_view.setPage(self.web_view.page())
        from PySide6.QtWebEngineCore import QWebEnginePage
        self._page = QWebEnginePage(self.profile, self.web_view)
        self.web_view.setPage(self._page)

        nav_lay.addWidget(self._btn("←", self.web_view.back))
        nav_lay.addWidget(self._btn("→", self.web_view.forward))
        nav_lay.addWidget(self._btn("↻", self.web_view.reload))

        self.url_bar = QLineEdit(nav_bar)
        self.url_bar.setFont(QFont("Segoe UI", 10))
        self.url_bar.setPlaceholderText("Enter URL or search term (e.g. music.youtube.com or synthwave)...")
        self.url_bar.setStyleSheet(
            f"QLineEdit {{ background-color: {self.PANEL_2}; color: {self.TEXT}; "
            f"padding: 7px 12px; border: 1px solid {self.BORDER}; }}"
        )
        self.url_bar.returnPressed.connect(self._on_url_submitted)
        nav_lay.addWidget(self.url_bar, stretch=1)

        nav_lay.addWidget(self._btn("Go", self._on_url_submitted, bg="#2563eb", fg="#ffffff", hover_bg="#3b82f6"))
        nav_lay.addWidget(self._btn("+ Bookmark Current", self._bookmark_current))

        root.addWidget(nav_bar)

        # Presets / Bookmarks Strip
        self.presets_bar = QFrame(self)
        self.presets_bar.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        self.presets_lay = QHBoxLayout(self.presets_bar)
        self.presets_lay.setContentsMargins(12, 5, 12, 5)
        self.presets_lay.setSpacing(6)
        self._rebuild_preset_chips()
        root.addWidget(self.presets_bar)

        # WebEngine Viewport
        browser_frame = QFrame(self)
        browser_frame.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        b_lay = QVBoxLayout(browser_frame)
        b_lay.setContentsMargins(2, 2, 2, 2)
        b_lay.addWidget(self.web_view)
        root.addWidget(browser_frame, stretch=1)

        # Footer Status Bar
        foot = QHBoxLayout()
        self.status_lbl = QLabel("Memory-only session (nothing auto-saved to disk). Press Save to persist.")
        self.status_lbl.setFont(QFont("Segoe UI", 9))
        self.status_lbl.setStyleSheet(f"color: {self.MUTED};")

        self.mode_lbl = QLabel("STORAGE: MEMORY ONLY (NO AUTO-SAVE)")
        self.mode_lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        self.mode_lbl.setStyleSheet(f"color: {self.WARN};")

        foot.addWidget(self.status_lbl)
        foot.addStretch()
        foot.addWidget(self.mode_lbl)
        root.addLayout(foot)

        # Signals
        self.web_view.urlChanged.connect(self._on_url_changed)
        self.web_view.loadFinished.connect(self._on_load_finished)

    def _rebuild_preset_chips(self):
        while self.presets_lay.count():
            item = self.presets_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        lbl = QLabel("QUICK LINKS:")
        lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
        self.presets_lay.addWidget(lbl)

        for title, url in self.presets:
            chip = QPushButton(title)
            chip.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            chip.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
            chip.setStyleSheet(
                f"QPushButton {{ background-color: {self.PANEL_2}; color: {self.TEXT}; padding: 4px 10px; border: none; }}"
                f"QPushButton:hover {{ background-color: {self.PANEL_HOVER}; color: {self.MUSIC_ACCENT}; }}"
            )
            chip.clicked.connect(lambda _chk=False, u=url: self.navigate_to(u))
            self.presets_lay.addWidget(chip)

        self.presets_lay.addStretch()

    @staticmethod
    def _normalize_input(raw: str) -> str:
        text = raw.strip()
        if not text:
            return YOUTUBE_MUSIC_URL
        if " " in text or ("." not in text and not text.startswith(("http://", "https://"))):
            q = text.replace(" ", "+")
            return f"https://www.youtube.com/results?search_query={q}"
        if not text.startswith(("http://", "https://")):
            return "https://" + text
        return text

    def navigate_to(self, url_or_query: str):
        target = self._normalize_input(url_or_query)
        self.url_bar.setText(target)
        self.web_view.setUrl(QUrl(target))
        self._set_status(f"Loading {target}...")

    def _on_url_submitted(self):
        self.navigate_to(self.url_bar.text())

    def _on_url_changed(self, qurl: QUrl):
        url_str = qurl.toString()
        if not url_str:
            return
        self.url_bar.setText(url_str)
        if "music.youtube.com" in url_str:
            self.last_music_url = url_str
        elif "youtube.com" in url_str or "youtu.be" in url_str:
            self.last_youtube_url = url_str

    def _on_load_finished(self, ok: bool):
        url_str = self.web_view.url().toString()
        if ok:
            self._set_status(f"Loaded: {url_str}")
        else:
            self._set_status(f"Failed to load: {url_str}", error=True)

    def _bookmark_current(self):
        url_str = self.web_view.url().toString().strip()
        if not url_str:
            return
        title = self.web_view.title().strip() or url_str[:24]
        label = title[:24]
        if not any(u == url_str for _, u in self.presets):
            self.presets.append((label, url_str))
            self._rebuild_preset_chips()
        self._set_status(f"Added '{label}' to session links (press Save to keep across restarts).")

    def _load_saved_snapshot_into_memory(self):
        if not os.path.exists(SAVE_FILE_PATH):
            return
        try:
            with open(SAVE_FILE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data.get("presets"), list):
                cleaned = [
                    (str(item[0]), str(item[1]))
                    for item in data["presets"]
                    if isinstance(item, (list, tuple)) and len(item) == 2
                ]
                if cleaned:
                    self.presets = cleaned
                    self._rebuild_preset_chips()
            if data.get("last_youtube_url"):
                self.last_youtube_url = str(data["last_youtube_url"])
            if data.get("last_music_url"):
                self.last_music_url = str(data["last_music_url"])
            self._set_status(f"Loaded saved snapshot from {os.path.basename(SAVE_FILE_PATH)} (auto-save remains OFF).")
        except Exception as e:
            self._set_status(f"Could not read saved file: {e}", error=True)

    def save_to_disk(self):
        """Explicitly persist current session bookmarks and last URLs when Save is pressed."""
        payload = {
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "current_url": self.web_view.url().toString(),
            "last_youtube_url": self.last_youtube_url,
            "last_music_url": self.last_music_url,
            "presets": self.presets,
        }
        try:
            with open(SAVE_FILE_PATH, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            self._set_status(f"Saved state to {os.path.basename(SAVE_FILE_PATH)}.")
        except Exception as e:
            self._set_status(f"Save failed: {e}", error=True)

    def clear_saved_disk(self):
        """Remove the saved JSON file from disk if present."""
        try:
            if os.path.exists(SAVE_FILE_PATH):
                os.remove(SAVE_FILE_PATH)
                self._set_status("Removed saved file from disk.")
            else:
                self._set_status("No saved file on disk to remove.")
        except Exception as e:
            self._set_status(f"Could not remove saved file: {e}", error=True)

    def _set_status(self, msg: str, error: bool = False):
        self.status_lbl.setText(msg)
        self.status_lbl.setStyleSheet(f"color: {self.ERROR if error else self.MUTED};")

    def on_show(self):
        pass

    def update_clock(self, now: datetime):
        self.clock_lbl.setText(now.strftime("%I:%M %p").lstrip("0"))
        self.date_lbl.setText(now.strftime("%a, %b %d").upper())