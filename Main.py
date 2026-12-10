"""
Main entry point for CarOS Unified Infotainment System.
"""

from datetime import datetime
import tkinter as tk

from diagnostics import DiagnosticsPage
from weather import WeatherPage
from welcome import WelcomePage


class UnifiedCarOSApp(tk.Tk):
    """
    Root application window managing screen resolution scaling, fullscreen toggles,
    shared clock synchronization, and page navigation between Welcome, Weather,
    and Diagnostics screens.
    """

    def __init__(self):
        super().__init__()
        self.withdraw()

        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        scale = max(0.70, min(1.30, min(screen_width / 1600, screen_height / 900)))

        self.title("CarOS — Info Tech Center")
        self.geometry(f"{screen_width}x{screen_height}+0+0")
        self.minsize(960, 620)
        self.configure(bg="#050709")
        self.attributes("-fullscreen", True)

        self.user_name = ""
        self.shared_cabin_temp = 72
        self.live_outside_temp = None
        self.live_outside_city = ""
        self.pages = {}

        container = tk.Frame(self, bg="#050709")
        container.pack(fill="both", expand=True)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        self.pages["welcome"] = WelcomePage(container, self)
        self.pages["weather"] = WeatherPage(container, self)
        self.pages["diagnostics"] = DiagnosticsPage(container, self, scale=scale)

        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")

        self.bind("<F11>", self._toggle_fullscreen)
        self.bind("<Escape>", lambda _e: self.attributes("-fullscreen", False))

        self._tick_clock()
        self.show_page("welcome")
        self.deiconify()

    def set_user_name(self, name):
        self.user_name = name

    def set_shared_cabin_temp(self, temp_f):
        self.shared_cabin_temp = temp_f
        weather_page = getattr(self, "pages", {}).get("weather")
        if weather_page and hasattr(weather_page, "sync_cabin_temp"):
            weather_page.sync_cabin_temp(temp_f)

    def set_live_outside_weather(self, temp_f, city_name):
        self.live_outside_temp = temp_f
        self.live_outside_city = city_name

    def show_page(self, page_key):
        page = self.pages.get(page_key)
        if page:
            page.tkraise()
            if hasattr(page, "on_show"):
                page.on_show()

    def _toggle_fullscreen(self, _event=None):
        self.attributes("-fullscreen", not self.attributes("-fullscreen"))

    def _tick_clock(self):
        now = datetime.now()
        for page in self.pages.values():
            if hasattr(page, "update_clock"):
                page.update_clock(now)
        self.after(1000, self._tick_clock)


if __name__ == "__main__":
    app = UnifiedCarOSApp()
    app.mainloop()