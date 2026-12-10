"""
Weather Infotainment Screen & National Weather Service / Geocoding Helpers.
"""

import json
import math
import threading
import tkinter as tk
import urllib.parse
import urllib.request
from datetime import datetime

USER_AGENT = "CarOS-Unified-Demo/2.0 (student-project@example.com)"
WEATHER_REFRESH_MS = 15 * 60 * 1000
PRESET_CITIES = ["Austin, TX", "Seattle, WA", "Denver, CO", "Chicago, IL", "Miami, FL"]


def http_get_json(url, timeout=15):
    """Fetch and parse JSON from a URL with a custom User-Agent."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/geo+json, application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _geocode_search(name):
    """Query Open-Meteo geocoding API for US cities."""
    url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
        {"name": name, "count": 5, "language": "en", "format": "json", "countryCode": "US"}
    )
    return http_get_json(url).get("results") or []


def geocode_city(query):
    """Resolve a US city name (e.g., 'Austin, TX') into (latitude, longitude)."""
    query = " ".join(query.split())
    try:
        results = _geocode_search(query)
        if not results and "," in query:
            results = _geocode_search(query.split(",")[0].strip())
    except Exception as e:
        raise ValueError(f"Location lookup failed: {e}")

    if not results:
        raise ValueError(f"Couldn't find a US city matching '{query}'")
    return float(results[0]["latitude"]), float(results[0]["longitude"])


def fetch_weather(lat, lon):
    """Fetch current hourly conditions, 6-period forecast, and active alerts from api.weather.gov."""
    point = http_get_json(f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}")["properties"]
    rel = point["relativeLocation"]["properties"]
    city = f"{rel['city']}, {rel['state']}"
    hourly = http_get_json(point["forecastHourly"])["properties"]["periods"]
    daily = http_get_json(point["forecast"])["properties"]["periods"]

    alerts = []
    try:
        alert_data = http_get_json(f"https://api.weather.gov/alerts/active?point={lat:.4f},{lon:.4f}")
        for feat in alert_data.get("features") or []:
            props = feat.get("properties") or {}
            if props.get("event"):
                alerts.append({
                    "event": props.get("event", "Weather Alert"),
                    "headline": props.get("headline", ""),
                    "severity": props.get("severity", "Moderate"),
                })
    except Exception:
        alerts = []

    return {
        "city": city,
        "now": hourly[0],
        "hourly": hourly[:12],
        "daily": daily[:6],
        "alerts": alerts,
    }


def classify_weather(text, is_day=True):
    """Map NWS forecast text into an internal icon key."""
    t = text.lower()
    if "thunder" in t:
        return "storm"
    if "snow" in t or "sleet" in t or "flurr" in t or "ice" in t:
        return "snow"
    if "rain" in t or "shower" in t or "drizzle" in t:
        return "rain"
    if "fog" in t or "haze" in t or "mist" in t or "smoke" in t:
        return "fog"
    if "cloud" in t or "overcast" in t:
        return "partly" if ("partly" in t or "mostly sunny" in t) else "cloud"
    return "sun" if is_day else "moon"


def compute_road_advisory(now_period):
    """Generate a driver-focused road & visibility advisory from current NWS data."""
    short = now_period.get("shortForecast", "").lower()
    temp = now_period.get("temperature", 70)
    wind_str = now_period.get("windSpeed", "0 mph")
    nums = [int(tok) for tok in wind_str.split() if tok.isdigit()]
    max_wind = max(nums) if nums else 0

    if "thunder" in short or "storm" in short:
        return ("SEVERE WEATHER", "Hydroplaning & lightning risk — reduce speed & keep headlights on.", "#ff6b6b")
    if "snow" in short or "ice" in short or "sleet" in short or temp <= 32:
        return ("ICY / WINTER RISK", "Potential black ice & reduced traction — increase following distance.", "#63b3ff")
    if "fog" in short or "mist" in short or "haze" in short:
        return ("LOW VISIBILITY", "Use low-beam headlights and fog lamps; avoid high beams.", "#f2b957")
    if "rain" in short or "shower" in short or "drizzle" in short:
        return ("WET PAVEMENT", "Slick road surfaces expected — allow extra braking distance.", "#4da3ff")
    if max_wind >= 25:
        return ("HIGH CROSSWINDS", f"Gusty winds ({wind_str}) — maintain firm steering control.", "#f2b957")
    return ("OPTIMAL DRIVING", "Clear road visibility and favorable traction conditions.", "#34d399")


def draw_weather_icon(canvas, cx, cy, s, kind, bg_color="#141820"):
    """Render vector-style weather icons on a Tkinter Canvas."""
    sun_color = "#ffc83d"
    cloud_color = "#aab4c3"
    rain_color = "#4da3ff"
    snow_color = "#e8f4ff"
    bolt_color = "#ffe066"
    muted_color = "#8892a4"

    def cloud(x, y, k, color=cloud_color):
        canvas.create_oval(x - 0.40 * k, y - 0.10 * k, x - 0.05 * k, y + 0.25 * k, fill=color, outline="")
        canvas.create_oval(x - 0.22 * k, y - 0.32 * k, x + 0.22 * k, y + 0.20 * k, fill=color, outline="")
        canvas.create_oval(x + 0.02 * k, y - 0.14 * k, x + 0.40 * k, y + 0.25 * k, fill=color, outline="")
        canvas.create_rectangle(x - 0.25 * k, y, x + 0.25 * k, y + 0.25 * k, fill=color, outline="")

    def sun(x, y, r):
        canvas.create_oval(x - r * 1.35, y - r * 1.35, x + r * 1.35, y + r * 1.35, fill="#2a2618", outline="")
        for i in range(8):
            a = i * math.pi / 4
            canvas.create_line(
                x + math.cos(a) * r * 1.35,
                y + math.sin(a) * r * 1.35,
                x + math.cos(a) * r * 1.8,
                y + math.sin(a) * r * 1.8,
                fill=sun_color,
                width=max(2, int(s // 26)),
                capstyle="round",
            )
        canvas.create_oval(x - r, y - r, x + r, y + r, fill=sun_color, outline="")

    if kind == "sun":
        sun(cx, cy, s * 0.21)
    elif kind == "moon":
        r = s * 0.28
        canvas.create_oval(cx - r * 1.25, cy - r * 1.25, cx + r * 1.25, cy + r * 1.25, fill="#1b2230", outline="")
        canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#dfe6f0", outline="")
        canvas.create_oval(cx - r * 0.45, cy - r * 1.15, cx + r * 1.35, cy + r * 0.7, fill=bg_color, outline="")
    elif kind == "partly":
        sun(cx - s * 0.15, cy - s * 0.15, s * 0.16)
        cloud(cx + s * 0.05, cy + s * 0.08, s * 0.95)
    elif kind == "cloud":
        cloud(cx, cy, s)
    elif kind == "fog":
        cloud(cx, cy - s * 0.1, s * 0.9)
        for i in range(3):
            y = cy + s * (0.22 + i * 0.1)
            canvas.create_line(
                cx - s * 0.35,
                y,
                cx + s * 0.35,
                y,
                fill=muted_color,
                width=max(2, int(s // 25)),
                capstyle="round",
            )
    elif kind in ("rain", "storm", "snow"):
        cloud(cx, cy - s * 0.15, s, color="#7c8697" if kind == "storm" else cloud_color)
        if kind == "rain":
            for i in range(3):
                x = cx - s * 0.2 + i * s * 0.2
                canvas.create_line(
                    x,
                    cy + s * 0.2,
                    x - s * 0.06,
                    cy + s * 0.38,
                    fill=rain_color,
                    width=max(2, int(s // 24)),
                    capstyle="round",
                )
        elif kind == "snow":
            for i in range(3):
                x = cx - s * 0.2 + i * s * 0.2
                d = max(3, int(s // 22))
                canvas.create_oval(x - d, cy + s * 0.28 - d, x + d, cy + s * 0.28 + d, fill=snow_color, outline="")
        else:
            canvas.create_polygon(
                cx,
                cy + s * 0.1,
                cx - s * 0.12,
                cy + s * 0.3,
                cx - s * 0.01,
                cy + s * 0.3,
                cx - s * 0.08,
                cy + s * 0.48,
                cx + s * 0.14,
                cy + s * 0.24,
                cx + s * 0.02,
                cy + s * 0.24,
                fill=bolt_color,
                outline="",
            )


class WeatherPage(tk.Frame):
    """
    Rich dark-themed NWS Weather Infotainment screen with city search, quick
    presets, expanded 6-metric telemetry grid, road & visibility advisory banner,
    6-period extended outlook, and a multi-column destination hub.
    """

    BG = "#0b0d11"
    PANEL = "#141820"
    PANEL_2 = "#1c212c"
    PANEL_HOVER = "#252c3a"
    BORDER = "#262d3b"
    TEXT = "#f1f3f5"
    MUTED = "#8892a4"
    ACCENT = "#3b9eff"
    ACCENT_HOVER = "#63b3ff"
    SUCCESS = "#34d399"
    WARNING = "#f2b957"
    ERROR = "#ff6b6b"

    def __init__(self, parent, controller):
        super().__init__(parent, bg=self.BG)
        self.controller = controller
        self.coords = None
        self.recent_cities = []
        self._refresh_job = None

        self._build_ui()
        self.show_manual()
        self.set_status("Select a preset or enter a US city to initialize weather telemetry.")

    def _build_ui(self):
        top = tk.Frame(self, bg=self.PANEL, highlightbackground=self.BORDER, highlightthickness=1)
        top.pack(fill="x", padx=20, pady=(14, 8))

        brand_frame = tk.Frame(top, bg=self.PANEL)
        brand_frame.pack(side="left", padx=16, pady=10)
        tk.Label(brand_frame, text="◉", bg=self.PANEL, fg=self.ACCENT, font=("Segoe UI", 14, "bold")).pack(side="left")
        tk.Label(brand_frame, text=" CarOS", bg=self.PANEL, fg=self.TEXT, font=("Segoe UI", 13, "bold")).pack(side="left")
        tk.Label(
            brand_frame, text="  |  WEATHER", bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 10, "bold")
        ).pack(side="left")

        pills = tk.Frame(top, bg=self.PANEL)
        pills.pack(side="left", padx=18)
        self.cabin_badge = self._badge(pills, "CABIN 72°F", self.MUTED)
        self.cabin_badge.pack(side="left", padx=4)
        self.gps_badge = self._badge(pills, "● NWS ONLINE", self.SUCCESS)
        self.gps_badge.pack(side="left", padx=4)

        right_top = tk.Frame(top, bg=self.PANEL)
        right_top.pack(side="right", padx=14, pady=8)

        clock_box = tk.Frame(right_top, bg=self.PANEL)
        clock_box.pack(side="right", padx=(12, 0))
        self.clock = tk.Label(clock_box, text="", bg=self.PANEL, fg=self.TEXT, font=("Segoe UI", 13, "bold"), anchor="e")
        self.clock.pack(anchor="e")
        self.date_lbl = tk.Label(clock_box, text="", bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 8, "bold"), anchor="e")
        self.date_lbl.pack(anchor="e")

        self._button(right_top, "⌂ Home", lambda: self.controller.show_page("welcome")).pack(side="right", padx=4)
        self._button(right_top, "⛽ Diagnostics", lambda: self.controller.show_page("diagnostics")).pack(side="right", padx=4)
        self.refresh_btn = self._button(right_top, "↻ Refresh", self.manual_refresh)
        self.refresh_btn.pack(side="right", padx=4)
        self._button(right_top, "Change City", self.show_manual).pack(side="right", padx=4)

        self.workspace = tk.Frame(self, bg=self.BG)
        self.workspace.pack(fill="both", expand=True, padx=20, pady=(0, 6))

        # --- VIEW A: Main Weather Dashboard ---
        self.main = tk.Frame(self.workspace, bg=self.BG)

        self.alert_banner = tk.Frame(
            self.main, bg="#3a161a", highlightbackground="#ff6b6b", highlightthickness=1, padx=14, pady=7
        )
        self.alert_title_lbl = tk.Label(
            self.alert_banner,
            text="⚠ NWS WEATHER ALERT",
            bg="#3a161a",
            fg="#ff6b6b",
            font=("Segoe UI", 9, "bold"),
        )
        self.alert_title_lbl.pack(side="left", padx=(0, 10))
        self.alert_msg_lbl = tk.Label(
            self.alert_banner,
            text="",
            bg="#3a161a",
            fg="#ffe3e3",
            font=("Segoe UI", 9),
            anchor="w",
        )
        self.alert_msg_lbl.pack(side="left", fill="x", expand=True)

        quick_bar = tk.Frame(self.main, bg=self.PANEL, highlightbackground=self.BORDER, highlightthickness=1)
        quick_bar.pack(fill="x", pady=(0, 8))
        tk.Label(
            quick_bar, text="QUICK CITIES:", bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 8, "bold")
        ).pack(side="left", padx=(14, 8), pady=7)
        for city_name in PRESET_CITIES:
            chip = tk.Label(
                quick_bar,
                text=city_name,
                bg=self.PANEL_2,
                fg=self.TEXT,
                font=("Segoe UI", 8, "bold"),
                padx=10,
                pady=3,
                cursor="hand2",
            )
            chip.pack(side="left", padx=3, pady=5)
            chip.bind("<Button-1>", lambda _e, c=city_name: self._select_preset(c))
            chip.bind("<Enter>", lambda _e, w=chip: w.config(bg=self.PANEL_HOVER, fg=self.ACCENT))
            chip.bind("<Leave>", lambda _e, w=chip: w.config(bg=self.PANEL_2, fg=self.TEXT))

        hero = tk.Frame(self.main, bg=self.PANEL, highlightbackground=self.BORDER, highlightthickness=1)
        hero.pack(fill="both", expand=True, pady=(0, 8))

        icon_wrap = tk.Frame(hero, bg=self.PANEL)
        icon_wrap.pack(side="left", padx=(22, 10), pady=10)
        self.icon = tk.Canvas(icon_wrap, width=190, height=190, bg=self.PANEL, highlightthickness=0)
        self.icon.pack()

        mid = tk.Frame(hero, bg=self.PANEL)
        mid.pack(side="left", fill="both", expand=True, pady=14, padx=(0, 12))

        loc_row = tk.Frame(mid, bg=self.PANEL)
        loc_row.pack(fill="x")
        self.city_lbl = tk.Label(loc_row, text="—", bg=self.PANEL, fg=self.TEXT, font=("Segoe UI", 20, "bold"), anchor="w")
        self.city_lbl.pack(side="left")
        self.coords_lbl = tk.Label(loc_row, text="", bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 9), anchor="w")
        self.coords_lbl.pack(side="left", padx=(10, 0), pady=(6, 0))

        temp_row = tk.Frame(mid, bg=self.PANEL)
        temp_row.pack(fill="x", pady=(2, 0))
        self.temp_lbl = tk.Label(temp_row, text="--°", bg=self.PANEL, fg=self.TEXT, font=("Segoe UI", 60, "bold"), anchor="w")
        self.temp_lbl.pack(side="left")

        cond_box = tk.Frame(temp_row, bg=self.PANEL)
        cond_box.pack(side="left", padx=(16, 0), pady=(12, 0))
        self.cond_lbl = tk.Label(
            cond_box, text="Awaiting Data", bg=self.PANEL, fg=self.ACCENT, font=("Segoe UI", 15, "bold"), anchor="w"
        )
        self.cond_lbl.pack(anchor="w")
        self.period_lbl = tk.Label(
            cond_box, text="Current Conditions", bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 10), anchor="w"
        )
        self.period_lbl.pack(anchor="w")

        self.advisory_box = tk.Frame(
            mid, bg=self.PANEL_2, padx=12, pady=7, highlightbackground=self.BORDER, highlightthickness=1
        )
        self.advisory_box.pack(fill="x", pady=(8, 6))
        self.advisory_badge = tk.Label(
            self.advisory_box,
            text="ROAD ADVISORY",
            bg=self.PANEL_2,
            fg=self.SUCCESS,
            font=("Segoe UI", 8, "bold"),
        )
        self.advisory_badge.pack(side="left", padx=(0, 10))
        self.advisory_text = tk.Label(
            self.advisory_box,
            text="Clear road visibility and favorable traction conditions.",
            bg=self.PANEL_2,
            fg=self.TEXT,
            font=("Segoe UI", 9),
            anchor="w",
        )
        self.advisory_text.pack(side="left", fill="x", expand=True)

        detail_box = tk.Frame(mid, bg=self.PANEL_2, padx=12, pady=8)
        detail_box.pack(fill="both", expand=True)
        self.detail_lbl = tk.Label(
            detail_box,
            text="Forecast summary will appear here once location telemetry is loaded.",
            bg=self.PANEL_2,
            fg=self.MUTED,
            font=("Segoe UI", 9),
            anchor="nw",
            justify="left",
            wraplength=460,
        )
        self.detail_lbl.pack(fill="both", expand=True)

        stats_grid = tk.Frame(hero, bg=self.PANEL)
        stats_grid.pack(side="right", padx=18, pady=14)

        self.stat_vals = {}
        metrics = [
            ("Wind", "WIND SPEED"),
            ("Humidity", "HUMIDITY"),
            ("Rain chance", "PRECIP PROB"),
            ("Dewpoint", "DEWPOINT"),
            ("Feels Like", "FEELS LIKE"),
            ("High / Low", "24H RANGE"),
        ]
        for idx, (key, title) in enumerate(metrics):
            r, c_idx = divmod(idx, 2)
            box = tk.Frame(
                stats_grid, bg=self.PANEL_2, padx=14, pady=9, highlightbackground=self.BORDER, highlightthickness=1
            )
            box.grid(row=r, column=c_idx, padx=5, pady=4, sticky="nsew")
            tk.Label(box, text=title, bg=self.PANEL_2, fg=self.MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
            v = tk.Label(box, text="--", bg=self.PANEL_2, fg=self.TEXT, font=("Segoe UI", 13, "bold"), width=11, anchor="w")
            v.pack(anchor="w", pady=(2, 0))
            self.stat_vals[key] = v

        spark_card = tk.Frame(self.main, bg=self.PANEL, highlightbackground=self.BORDER, highlightthickness=1, padx=14, pady=8)
        spark_card.pack(fill="x", pady=(0, 8))

        spark_head = tk.Frame(spark_card, bg=self.PANEL)
        spark_head.pack(fill="x", pady=(0, 4))
        tk.Label(
            spark_head, text="12-HOUR TEMPERATURE TREND", bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 8, "bold")
        ).pack(side="left")
        self.spark_range_lbl = tk.Label(
            spark_head, text="HOURLY FORECAST CURVE", bg=self.PANEL, fg=self.ACCENT, font=("Segoe UI", 8, "bold")
        ).pack(side="right")

        self.spark_canvas = tk.Canvas(spark_card, height=64, bg=self.PANEL, highlightthickness=0)
        self.spark_canvas.pack(fill="x")
        self._last_hourly = []
        self.spark_canvas.bind("<Configure>", lambda _e: self._draw_sparkline(self._last_hourly))

        strip_header = tk.Frame(self.main, bg=self.BG)
        strip_header.pack(fill="x", pady=(0, 5))
        tk.Label(strip_header, text="EXTENDED OUTLOOK", bg=self.BG, fg=self.MUTED, font=("Segoe UI", 9, "bold")).pack(
            side="left"
        )
        self.outlook_hint = tk.Label(
            strip_header, text="6-PERIOD NATIONAL WEATHER SERVICE FORECAST", bg=self.BG, fg=self.MUTED, font=("Segoe UI", 8)
        )
        self.outlook_hint.pack(side="right")

        self.strip = tk.Frame(self.main, bg=self.BG)
        self.strip.pack(fill="x")
        self.cards = []
        for i in range(6):
            card = tk.Frame(
                self.strip, bg=self.PANEL, padx=8, pady=9, highlightbackground=self.BORDER, highlightthickness=1
            )
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 4, 0 if i == 5 else 4))
            self.strip.columnconfigure(i, weight=1, uniform="c")

            name = tk.Label(card, text="—", bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 9, "bold"))
            name.pack()
            cv = tk.Canvas(card, width=68, height=52, bg=self.PANEL, highlightthickness=0)
            cv.pack(pady=2)
            temp = tk.Label(card, text="--°", bg=self.PANEL, fg=self.TEXT, font=("Segoe UI", 14, "bold"))
            temp.pack()
            sub = tk.Label(card, text="—", bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 8))
            sub.pack(pady=(2, 0))
            self.cards.append((name, cv, temp, sub))

        # --- VIEW B: Rich Destination Weather Hub ---
        self.manual = tk.Frame(self.workspace, bg=self.BG)
        self.manual.grid_columnconfigure(0, weight=13, uniform="wmanual")
        self.manual.grid_columnconfigure(1, weight=10, uniform="wmanual")
        self.manual.grid_rowconfigure(0, weight=1)

        left_search = tk.Frame(self.manual, bg=self.PANEL, highlightbackground=self.BORDER, highlightthickness=1)
        left_search.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        search_inner = tk.Frame(left_search, bg=self.PANEL)
        search_inner.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(
            search_inner, text="DESTINATION WEATHER TELEMETRY", bg=self.PANEL, fg=self.ACCENT, font=("Segoe UI", 10, "bold")
        ).pack()
        tk.Label(
            search_inner, text="Where are you heading?", bg=self.PANEL, fg=self.TEXT, font=("Segoe UI", 22, "bold")
        ).pack(pady=(4, 4))
        tk.Label(
            search_inner,
            text="Enter a US city and state (e.g. Austin, TX) to sync live NWS radar & road conditions",
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 10),
        ).pack()

        entry_wrap = tk.Frame(
            search_inner, bg=self.PANEL_2, highlightbackground=self.BORDER, highlightthickness=1, padx=12, pady=4
        )
        entry_wrap.pack(pady=18)
        self.entry = tk.Entry(
            entry_wrap,
            font=("Segoe UI", 16),
            bg=self.PANEL_2,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            relief="flat",
            justify="center",
            width=26,
        )
        self.entry.pack(ipady=4)
        self.entry.bind("<Return>", lambda _e: self.submit_city())

        self._button(search_inner, "Sync Weather Telemetry", self.submit_city, primary=True).pack()

        preset_wrap = tk.Frame(search_inner, bg=self.PANEL)
        preset_wrap.pack(pady=(26, 0))
        tk.Label(
            preset_wrap, text="POPULAR ROUTE HUBS", bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 8, "bold")
        ).pack(pady=(0, 8))
        btn_row = tk.Frame(preset_wrap, bg=self.PANEL)
        btn_row.pack()
        for city_name in PRESET_CITIES:
            self._button(btn_row, city_name, lambda c=city_name: self._select_preset(c)).pack(side="left", padx=4)

        right_hub = tk.Frame(self.manual, bg=self.PANEL, highlightbackground=self.BORDER, highlightthickness=1, padx=22, pady=20)
        right_hub.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        tk.Label(
            right_hub, text="FEATURED CORRIDORS", bg=self.PANEL, fg=self.ACCENT, font=("Segoe UI", 10, "bold")
        ).pack(anchor="w")
        tk.Label(
            right_hub,
            text="Tap any corridor below for instant NWS weather & road traction briefing",
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 14))

        corridors = [
            ("South Gull Lake, MI", "Local Region  •  Great Lakes Corridor", "partly"),
            ("Denver, CO", "Mountain Pass  •  I-70 Elevation Route", "snow"),
            ("Austin, TX", "Central Texas  •  I-35 Corridor", "sun"),
            ("Seattle, WA", "Pacific Northwest  •  I-5 Coastal Route", "rain"),
        ]
        for city_label, desc, icon_kind in corridors:
            card = tk.Frame(
                right_hub,
                bg=self.PANEL_2,
                highlightbackground=self.BORDER,
                highlightthickness=1,
                padx=14,
                pady=10,
                cursor="hand2",
            )
            card.pack(fill="x", pady=5)

            cv = tk.Canvas(card, width=42, height=42, bg=self.PANEL_2, highlightthickness=0, cursor="hand2")
            cv.pack(side="left", padx=(0, 12))
            draw_weather_icon(cv, 21, 21, 34, icon_kind, bg_color=self.PANEL_2)

            txt_box = tk.Frame(card, bg=self.PANEL_2, cursor="hand2")
            txt_box.pack(side="left", fill="x", expand=True)
            t_lbl = tk.Label(
                txt_box, text=city_label, bg=self.PANEL_2, fg=self.TEXT, font=("Segoe UI", 11, "bold"), anchor="w", cursor="hand2"
            )
            t_lbl.pack(anchor="w")
            d_lbl = tk.Label(
                txt_box, text=desc, bg=self.PANEL_2, fg=self.MUTED, font=("Segoe UI", 9), anchor="w", cursor="hand2"
            )
            d_lbl.pack(anchor="w")

            go_lbl = tk.Label(
                card, text="LOAD →", bg=self.PANEL_2, fg=self.ACCENT, font=("Segoe UI", 9, "bold"), cursor="hand2"
            )
            go_lbl.pack(side="right")

            def _bind_corridor(w_list, target_city):
                def on_in(_e):
                    card.config(bg=self.PANEL_HOVER, highlightbackground=self.ACCENT)
                    cv.config(bg=self.PANEL_HOVER)
                    for w in w_list:
                        w.config(bg=self.PANEL_HOVER)

                def on_out(_e):
                    card.config(bg=self.PANEL_2, highlightbackground=self.BORDER)
                    cv.config(bg=self.PANEL_2)
                    for w in w_list:
                        w.config(bg=self.PANEL_2)

                for w in [card, cv] + w_list:
                    w.bind("<Button-1>", lambda _e, c=target_city: self._select_preset(c))
                    w.bind("<Enter>", on_in)
                    w.bind("<Leave>", on_out)

            _bind_corridor([txt_box, t_lbl, d_lbl, go_lbl], city_label)

        info_strip = tk.Frame(
            right_hub, bg=self.PANEL_2, highlightbackground=self.BORDER, highlightthickness=1, padx=14, pady=10
        )
        info_strip.pack(fill="x", side="bottom", pady=(10, 0))
        tk.Label(
            info_strip, text="LIVE TELEMETRY FEEDS", bg=self.PANEL_2, fg=self.SUCCESS, font=("Segoe UI", 8, "bold")
        ).pack(anchor="w")
        tk.Label(
            info_strip,
            text="Hourly temperature, wind vectors, dewpoint, precipitation probability & 6-period outlook.",
            bg=self.PANEL_2,
            fg=self.MUTED,
            font=("Segoe UI", 9),
            wraplength=420,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        footer = tk.Frame(self, bg=self.BG)
        footer.pack(fill="x", padx=22, pady=(2, 12))
        self.status = tk.Label(footer, text="", bg=self.BG, fg=self.MUTED, font=("Segoe UI", 9), anchor="w")
        self.status.pack(side="left")
        tk.Label(footer, text="NWS API · AUTO-REFRESH 15M", bg=self.BG, fg=self.MUTED, font=("Segoe UI", 8, "bold")).pack(
            side="right"
        )

    def _badge(self, parent, text, fg_color):
        return tk.Label(
            parent, text=text, bg=self.PANEL_2, fg=fg_color, font=("Segoe UI", 8, "bold"), padx=8, pady=3
        )

    def _button(self, parent, text, cmd, primary=False):
        bg = self.ACCENT if primary else self.PANEL_2
        hover_bg = self.ACCENT_HOVER if primary else self.PANEL_HOVER
        fg = "#07101d" if primary else self.TEXT
        b = tk.Label(
            parent, text=text, bg=bg, fg=fg, font=("Segoe UI", 10, "bold"), padx=14, pady=7, cursor="hand2"
        )
        b.bind("<Button-1>", lambda _e: cmd())
        b.bind("<Enter>", lambda _e: b.config(bg=hover_bg))
        b.bind("<Leave>", lambda _e: b.config(bg=bg))
        return b

    def _select_preset(self, city_name):
        self.entry.delete(0, "end")
        self.entry.insert(0, city_name)
        self.submit_city()

    def update_clock(self, now):
        self.clock.config(text=now.strftime("%I:%M %p").lstrip("0"))
        self.date_lbl.config(text=now.strftime("%a, %b %d").upper())

    def sync_cabin_temp(self, temp_f):
        self.cabin_badge.config(text=f"CABIN {temp_f}°F")

    def on_show(self):
        self.sync_cabin_temp(self.controller.shared_cabin_temp)
        if self.manual.winfo_ismapped():
            self.entry.focus_set()

    def set_status(self, msg, error=False):
        self.status.config(text=msg, fg=self.ERROR if error else self.MUTED)

    def show_manual(self):
        self.main.pack_forget()
        self.manual.pack(fill="both", expand=True)
        self.entry.focus_set()
        self.entry.select_range(0, "end")

    def show_main(self):
        self.manual.pack_forget()
        self.main.pack(fill="both", expand=True)

    def manual_refresh(self):
        if self.coords:
            self.load_weather(*self.coords)
        else:
            self.set_status("Select a city first before refreshing.", error=True)

    def submit_city(self):
        q = self.entry.get().strip()
        if not q:
            self.set_status("Please type a city name.", error=True)
            return
        self.set_status(f"Looking up coordinates for {q}…")
        threading.Thread(target=self._geocode_worker, args=(q,), daemon=True).start()

    def _geocode_worker(self, q):
        try:
            lat, lon = geocode_city(q)
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self.set_status(msg, error=True))
            return
        self.after(0, lambda: self.load_weather(lat, lon))

    def load_weather(self, lat, lon):
        self.coords = (lat, lon)
        self.set_status("Syncing telemetry with National Weather Service…")
        threading.Thread(target=self._weather_worker, args=(lat, lon), daemon=True).start()

    def _weather_worker(self, lat, lon):
        try:
            data = fetch_weather(lat, lon)
        except Exception as e:
            msg = "NWS has no data for this location (US only)." if "404" in str(e) else f"Weather error: {e}"
            self.after(0, lambda: self._weather_failed(msg))
            return
        self.after(0, lambda: self.render(data))

    def _weather_failed(self, msg):
        self.show_manual()
        self.set_status(msg, error=True)

    def render(self, data):
        self.show_main()
        now = data["now"]
        daily = data["daily"]
        hourly = data.get("hourly") or []
        alerts = data.get("alerts") or []

        if alerts:
            top_alert = alerts[0]
            extra = f" (+{len(alerts) - 1} more)" if len(alerts) > 1 else ""
            self.alert_title_lbl.config(text=f"⚠ {top_alert['event'].upper()}{extra}")
            self.alert_msg_lbl.config(text=top_alert["headline"] or "Active National Weather Service alert in effect.")
            if not self.alert_banner.winfo_ismapped():
                self.alert_banner.pack(fill="x", pady=(0, 8), before=self.main.winfo_children()[1])
        else:
            self.alert_banner.pack_forget()

        self.city_lbl.config(text=data["city"])
        if self.coords:
            self.coords_lbl.config(text=f"({self.coords[0]:.2f}°, {self.coords[1]:.2f}°)")

        temp_val = now["temperature"]
        unit = now["temperatureUnit"]
        self.temp_lbl.config(text=f"{temp_val}°{unit}")
        self.cond_lbl.config(text=now["shortForecast"])
        self.period_lbl.config(text="Daytime Telemetry" if now.get("isDaytime", True) else "Nighttime Telemetry")

        self.controller.set_live_outside_weather(temp_val, data["city"])

        adv_title, adv_msg, adv_color = compute_road_advisory(now)
        self.advisory_badge.config(text=f"● {adv_title}", fg=adv_color)
        self.advisory_text.config(text=adv_msg)

        if daily and daily[0].get("detailedForecast"):
            self.detail_lbl.config(text=daily[0]["detailedForecast"], fg=self.TEXT)
        else:
            self.detail_lbl.config(text=f"Current conditions: {now['shortForecast']}.", fg=self.MUTED)

        self.icon.delete("all")
        draw_weather_icon(
            self.icon, 95, 95, 165, classify_weather(now["shortForecast"], now.get("isDaytime", True)), bg_color=self.PANEL
        )

        pop = (now.get("probabilityOfPrecipitation") or {}).get("value") or 0
        hum = (now.get("relativeHumidity") or {}).get("value")
        dew = (now.get("dewpoint") or {}).get("value")

        self.stat_vals["Wind"].config(text=f"{now['windSpeed']} {now['windDirection']}")
        self.stat_vals["Humidity"].config(text=f"{hum:.0f}%" if hum is not None else "--")
        self.stat_vals["Rain chance"].config(text=f"{pop:.0f}%")
        if dew is not None:
            dew_f = (dew * 9 / 5) + 32
            self.stat_vals["Dewpoint"].config(text=f"{dew_f:.0f}°F")
        else:
            self.stat_vals["Dewpoint"].config(text="--")

        nums = [int(tok) for tok in now.get("windSpeed", "").split() if tok.isdigit()]
        wind_mph = max(nums) if nums else 0
        if temp_val <= 50 and wind_mph > 3:
            feels = round(
                35.74 + 0.6215 * temp_val - 35.75 * (wind_mph ** 0.16) + 0.4275 * temp_val * (wind_mph ** 0.16)
            )
        elif temp_val >= 80 and hum is not None and hum >= 40:
            feels = round(temp_val + 0.1 * (hum - 40))
        else:
            feels = temp_val
        self.stat_vals["Feels Like"].config(text=f"{feels}°{unit}")

        if len(daily) >= 2:
            temps = [p["temperature"] for p in daily[:2]]
            self.stat_vals["High / Low"].config(text=f"{max(temps)}° / {min(temps)}°")
        else:
            self.stat_vals["High / Low"].config(text=f"{temp_val}°")

        self._last_hourly = hourly
        self._draw_sparkline(hourly)

        for (name, cv, temp, sub), p in zip(self.cards, daily):
            name.config(text=p["name"][:12].upper())
            temp.config(text=f"{p['temperature']}°")
            short = p["shortForecast"]
            sub.config(text=(short[:15] + "…") if len(short) > 16 else short)
            cv.delete("all")
            draw_weather_icon(cv, 34, 26, 44, classify_weather(short, p.get("isDaytime", True)), bg_color=self.PANEL)

        self.set_status(f"Last synced {datetime.now().strftime('%I:%M %p').lstrip('0')} · Source: api.weather.gov")

        if self._refresh_job:
            self.after_cancel(self._refresh_job)
        self._refresh_job = self.after(WEATHER_REFRESH_MS, lambda: self.load_weather(*self.coords))

    def _draw_sparkline(self, hourly):
        c = self.spark_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w <= 20 or not hourly:
            return

        temps = [p["temperature"] for p in hourly]
        t_min, t_max = min(temps), max(temps)
        span = max(1, t_max - t_min)
        self.spark_range_lbl.config(text=f"LOW {t_min}°  •  HIGH {t_max}°")

        pad_x = 28
        pad_top = 18
        pad_bot = 16
        plot_w = max(10, w - pad_x * 2)
        plot_h = max(10, h - pad_top - pad_bot)

        pts = []
        n = len(hourly)
        for idx, p in enumerate(hourly):
            x = pad_x + (idx / max(1, n - 1)) * plot_w
            norm = (p["temperature"] - t_min) / span
            y = pad_top + (1.0 - norm) * plot_h
            pts.append((x, y, p))

        c.create_line(pad_x, h - pad_bot, w - pad_x, h - pad_bot, fill="#222a38", width=1)

        poly = [(pts[0][0], h - pad_bot)] + [(x, y) for x, y, _ in pts] + [(pts[-1][0], h - pad_bot)]
        c.create_polygon([coord for pt in poly for coord in pt], fill="#17273b", outline="")

        line_coords = [coord for x, y, _ in pts for coord in (x, y)]
        if len(line_coords) >= 4:
            c.create_line(*line_coords, fill=self.ACCENT, width=2.5, smooth=True)

        for idx, (x, y, p) in enumerate(pts):
            is_peak = p["temperature"] in (t_min, t_max) or idx in (0, n - 1)
            r = 3.5 if is_peak else 2.2
            c.create_oval(x - r, y - r, x + r, y + r, fill="#ffffff" if idx == 0 else self.ACCENT, outline="")
            if idx % 2 == 0 or idx == n - 1:
                c.create_text(
                    x, y - 9, text=f"{p['temperature']}°", fill=self.TEXT if idx == 0 else self.MUTED, font=("Segoe UI", 8, "bold")
                )
                start_iso = p.get("startTime", "")
                hr_label = "NOW"
                if idx > 0 and "T" in start_iso:
                    try:
                        hr_int = int(start_iso.split("T")[1][:2])
                        hr_label = f"{(hr_int % 12) or 12}{'a' if hr_int < 12 else 'p'}"
                    except Exception:
                        hr_label = f"+{idx}h"
                c.create_text(x, h - 7, text=hr_label, fill=self.MUTED, font=("Segoe UI", 7))