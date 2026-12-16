"""
Weather Infotainment Screen & National Weather Service / Geocoding Helpers (PySide6).
"""

import json
import math
import urllib.parse
import urllib.request
from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QCursor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

USER_AGENT = "(CarOS-Unified-Demo/2.0, student-project@example.com)"
WEATHER_REFRESH_MS = 15 * 60 * 1000
PRESET_CITIES = ["Austin, TX", "Seattle, WA", "Denver, CO", "Chicago, IL", "Miami, FL"]

US_STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming", "DC": "District of Columbia",
}


def http_get_json(url: str, timeout: int = 15):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/geo+json, application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _geocode_search(name: str):
    url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
        {"name": name, "count": 10, "language": "en", "format": "json", "countryCode": "US"}
    )
    data = http_get_json(url)
    return (data.get("results") if isinstance(data, dict) else None) or []


def geocode_city(query: str):
    cleaned = " ".join((query or "").split())
    if not cleaned:
        raise ValueError("Please enter a US city name.")

    city_part = cleaned
    state_filter = None
    if "," in cleaned:
        left, right = [part.strip() for part in cleaned.split(",", 1)]
        if left:
            city_part = left
        if right:
            state_filter = US_STATE_NAMES.get(right.upper(), right).lower()

    try:
        results = _geocode_search(city_part)
        if not results and city_part != cleaned:
            results = _geocode_search(cleaned)
    except Exception as e:
        raise ValueError(f"Location lookup failed: {e}")

    if not results:
        raise ValueError(f"Couldn't find a US city matching '{cleaned}'")

    if state_filter:
        matched = [
            r for r in results
            if state_filter in str(r.get("admin1", "")).lower()
        ]
        if matched:
            results = matched

    top = results[0]
    if "latitude" not in top or "longitude" not in top:
        raise ValueError(f"Invalid coordinate data for '{cleaned}'")
    return float(top["latitude"]), float(top["longitude"])


def fetch_weather(lat: float, lon: float):
    point_resp = http_get_json(f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}")
    point = (point_resp or {}).get("properties") or {}
    forecast_hourly_url = point.get("forecastHourly")
    forecast_url = point.get("forecast")
    if not forecast_hourly_url or not forecast_url:
        raise ValueError("NWS point metadata missing forecast URLs for this location.")

    rel_props = ((point.get("relativeLocation") or {}).get("properties")) or {}
    city = rel_props.get("city") or f"{lat:.2f}, {lon:.2f}"
    state = rel_props.get("state") or ""
    city_label = f"{city}, {state}" if state else city

    hourly_resp = http_get_json(forecast_hourly_url)
    hourly = (((hourly_resp or {}).get("properties") or {}).get("periods")) or []
    if not hourly:
        raise ValueError("NWS returned no hourly forecast periods.")

    daily_resp = http_get_json(forecast_url)
    daily = (((daily_resp or {}).get("properties") or {}).get("periods")) or []

    alerts = []
    try:
        alert_data = http_get_json(f"https://api.weather.gov/alerts/active?point={lat:.4f},{lon:.4f}")
        for feat in (alert_data or {}).get("features") or []:
            props = (feat or {}).get("properties") or {}
            if props.get("event"):
                alerts.append({
                    "event": props.get("event", "Weather Alert"),
                    "headline": props.get("headline", ""),
                    "severity": props.get("severity", "Moderate"),
                })
    except Exception:
        alerts = []

    return {
        "city": city_label,
        "now": hourly[0],
        "hourly": hourly[:12],
        "daily": daily[:6],
        "alerts": alerts,
    }


def classify_weather(text: str, is_day: bool = True) -> str:
    t = (text or "").lower()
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


def compute_road_advisory(now_period: dict):
    now_period = now_period or {}
    short = str(now_period.get("shortForecast") or "").lower()
    temp_raw = now_period.get("temperature", 70)
    temp = temp_raw if isinstance(temp_raw, (int, float)) else 70
    wind_str = str(now_period.get("windSpeed") or "0 mph")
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


def paint_weather_icon(painter: QPainter, cx: float, cy: float, s: float, kind: str, bg_color: str = "#141820"):
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    sun_color = QColor("#ffc83d")
    cloud_color = QColor("#aab4c3")
    rain_color = QColor("#4da3ff")
    snow_color = QColor("#e8f4ff")
    bolt_color = QColor("#ffe066")
    muted_color = QColor("#8892a4")

    def cloud(x, y, k, color=cloud_color):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawEllipse(QRectF(x - 0.40 * k, y - 0.10 * k, 0.35 * k, 0.35 * k))
        painter.drawEllipse(QRectF(x - 0.22 * k, y - 0.32 * k, 0.44 * k, 0.52 * k))
        painter.drawEllipse(QRectF(x + 0.02 * k, y - 0.14 * k, 0.38 * k, 0.39 * k))
        painter.drawRect(QRectF(x - 0.25 * k, y, 0.50 * k, 0.25 * k))

    def sun(x, y, r):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#2a2618")))
        painter.drawEllipse(QRectF(x - r * 1.35, y - r * 1.35, r * 2.7, r * 2.7))
        pen = QPen(sun_color, max(2.0, s / 26.0), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        for i in range(8):
            a = i * math.pi / 4
            painter.drawLine(
                QPointF(x + math.cos(a) * r * 1.35, y + math.sin(a) * r * 1.35),
                QPointF(x + math.cos(a) * r * 1.8, y + math.sin(a) * r * 1.8),
            )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(sun_color))
        painter.drawEllipse(QRectF(x - r, y - r, r * 2, r * 2))

    if kind == "sun":
        sun(cx, cy, s * 0.21)
    elif kind == "moon":
        r = s * 0.28
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#1b2230")))
        painter.drawEllipse(QRectF(cx - r * 1.25, cy - r * 1.25, r * 2.5, r * 2.5))
        painter.setBrush(QBrush(QColor("#dfe6f0")))
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        painter.setBrush(QBrush(QColor(bg_color)))
        painter.drawEllipse(QRectF(cx - r * 0.45, cy - r * 1.15, r * 1.8, r * 1.85))
    elif kind == "partly":
        sun(cx - s * 0.15, cy - s * 0.15, s * 0.16)
        cloud(cx + s * 0.05, cy + s * 0.08, s * 0.95)
    elif kind == "cloud":
        cloud(cx, cy, s)
    elif kind == "fog":
        cloud(cx, cy - s * 0.1, s * 0.9)
        pen = QPen(muted_color, max(2.0, s / 25.0), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        for i in range(3):
            y = cy + s * (0.22 + i * 0.1)
            painter.drawLine(QPointF(cx - s * 0.35, y), QPointF(cx + s * 0.35, y))
    elif kind in ("rain", "storm", "snow"):
        cloud(cx, cy - s * 0.15, s, color=QColor("#7c8697") if kind == "storm" else cloud_color)
        if kind == "rain":
            pen = QPen(rain_color, max(2.0, s / 24.0), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            for i in range(3):
                x = cx - s * 0.2 + i * s * 0.2
                painter.drawLine(QPointF(x, cy + s * 0.2), QPointF(x - s * 0.06, cy + s * 0.38))
        elif kind == "snow":
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(snow_color))
            for i in range(3):
                x = cx - s * 0.2 + i * s * 0.2
                d = max(3.0, s / 22.0)
                painter.drawEllipse(QRectF(x - d, cy + s * 0.28 - d, d * 2, d * 2))
        else:
            poly = QPolygonF([
                QPointF(cx, cy + s * 0.1),
                QPointF(cx - s * 0.12, cy + s * 0.3),
                QPointF(cx - s * 0.01, cy + s * 0.3),
                QPointF(cx - s * 0.08, cy + s * 0.48),
                QPointF(cx + s * 0.14, cy + s * 0.24),
                QPointF(cx + s * 0.02, cy + s * 0.24),
            ])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(bolt_color))
            painter.drawPolygon(poly)


class WeatherIconWidget(QWidget):
    def __init__(self, width: int, height: int, scale_size: float, kind: str = "sun", bg_color: str = "#141820", parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self.scale_size = scale_size
        self.kind = kind
        self.bg_color = bg_color
        self.setStyleSheet(f"background-color: {bg_color}; border: none;")

    def set_icon(self, kind: str, bg_color: str = None):
        self.kind = kind
        if bg_color:
            self.bg_color = bg_color
            self.setStyleSheet(f"background-color: {bg_color}; border: none;")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_weather_icon(painter, self.width() / 2.0, self.height() / 2.0, self.scale_size, self.kind, self.bg_color)


class SparklineWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(64)
        self.hourly = []

    def set_hourly(self, hourly):
        self.hourly = [
            p for p in (hourly or [])
            if isinstance(p, dict) and isinstance(p.get("temperature"), (int, float))
        ]
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())
        if w <= 20 or not self.hourly:
            return

        temps = [p["temperature"] for p in self.hourly]
        t_min, t_max = min(temps), max(temps)
        span = max(1, t_max - t_min)

        pad_x = 28.0
        pad_top = 18.0
        pad_bot = 16.0
        plot_w = max(10.0, w - pad_x * 2)
        plot_h = max(10.0, h - pad_top - pad_bot)

        pts = []
        n = len(self.hourly)
        for idx, p in enumerate(self.hourly):
            x = pad_x + (idx / max(1, n - 1)) * plot_w
            norm = (p["temperature"] - t_min) / span
            y = pad_top + (1.0 - norm) * plot_h
            pts.append((x, y, p))

        painter.setPen(QPen(QColor("#222a38"), 1))
        painter.drawLine(QPointF(pad_x, h - pad_bot), QPointF(w - pad_x, h - pad_bot))

        area_path = QPainterPath()
        area_path.moveTo(pts[0][0], h - pad_bot)
        for x, y, _ in pts:
            area_path.lineTo(x, y)
        area_path.lineTo(pts[-1][0], h - pad_bot)
        area_path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#17273b")))
        painter.drawPath(area_path)

        line_path = QPainterPath()
        line_path.moveTo(pts[0][0], pts[0][1])
        for x, y, _ in pts[1:]:
            line_path.lineTo(x, y)
        painter.setPen(QPen(QColor("#3b9eff"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(line_path)

        for idx, (x, y, p) in enumerate(pts):
            is_peak = p["temperature"] in (t_min, t_max) or idx in (0, n - 1)
            r = 3.5 if is_peak else 2.2
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#ffffff" if idx == 0 else "#3b9eff")))
            painter.drawEllipse(QPointF(x, y), r, r)

            if idx % 2 == 0 or idx == n - 1:
                painter.setPen(QColor("#f1f3f5" if idx == 0 else "#8892a4"))
                painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
                painter.drawText(QRectF(x - 20, y - 16, 40, 12), Qt.AlignmentFlag.AlignCenter, f"{p['temperature']:.0f}°")

                start_iso = str(p.get("startTime") or "")
                hr_label = "NOW"
                if idx > 0 and "T" in start_iso:
                    try:
                        hr_int = int(start_iso.split("T")[1][:2])
                        hr_label = f"{(hr_int % 12) or 12}{'a' if hr_int < 12 else 'p'}"
                    except Exception:
                        hr_label = f"+{idx}h"
                painter.setPen(QColor("#8892a4"))
                painter.setFont(QFont("Segoe UI", 7))
                painter.drawText(QRectF(x - 20, h - 13, 40, 12), Qt.AlignmentFlag.AlignCenter, hr_label)


class CorridorCard(QFrame):
    clicked = Signal(str)

    def __init__(self, city_label: str, desc: str, icon_kind: str, parent=None):
        super().__init__(parent)
        self.city_label = city_label
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setStyleSheet(
            "QFrame { background-color: #1c212c; border: 1px solid #262d3b; }"
            "QFrame:hover { background-color: #252c3a; border: 1px solid #3b9eff; }"
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 14, 10)

        self.icon_w = WeatherIconWidget(42, 42, 34, icon_kind, bg_color="#1c212c")
        row.addWidget(self.icon_w)
        row.addSpacing(12)

        txt = QVBoxLayout()
        txt.setSpacing(1)
        t_lbl = QLabel(city_label)
        t_lbl.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        t_lbl.setStyleSheet("color: #f1f3f5; border: none; background: transparent;")
        d_lbl = QLabel(desc)
        d_lbl.setFont(QFont("Segoe UI", 9))
        d_lbl.setStyleSheet("color: #8892a4; border: none; background: transparent;")
        txt.addWidget(t_lbl)
        txt.addWidget(d_lbl)
        row.addLayout(txt, stretch=1)

        go_lbl = QLabel("LOAD →")
        go_lbl.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        go_lbl.setStyleSheet("color: #3b9eff; border: none; background: transparent;")
        row.addWidget(go_lbl)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.city_label)
        super().mousePressEvent(event)


class GeocodeWorker(QThread):
    finished_ok = Signal(float, float)
    failed = Signal(str)

    def __init__(self, query: str):
        super().__init__()
        self.query = query

    def run(self):
        try:
            lat, lon = geocode_city(self.query)
            self.finished_ok.emit(lat, lon)
        except Exception as e:
            self.failed.emit(str(e))


class WeatherFetchWorker(QThread):
    finished_ok = Signal(dict)
    failed = Signal(str)

    def __init__(self, lat: float, lon: float):
        super().__init__()
        self.lat = lat
        self.lon = lon

    def run(self):
        try:
            data = fetch_weather(self.lat, self.lon)
            self.finished_ok.emit(data)
        except Exception as e:
            msg = "NWS has no data for this location (US only)." if "404" in str(e) else f"Weather error: {e}"
            self.failed.emit(msg)


class WeatherPage(QWidget):
    """
    Dark-themed NWS Weather Infotainment screen with city search, quick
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
        super().__init__(parent)
        self.controller = controller
        self.coords = None
        self._threads = set()

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.timeout.connect(self._on_auto_refresh)

        self._build_ui()
        self.show_manual()
        self.set_status("Select a preset or enter a US city to initialize weather telemetry.")

    def _badge(self, text: str, fg_color: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        lbl.setStyleSheet(
            f"background-color: {self.PANEL_2}; color: {fg_color}; padding: 3px 8px; border: none;"
        )
        return lbl

    def _button(self, text: str, cmd, primary: bool = False) -> QPushButton:
        bg = self.ACCENT if primary else self.PANEL_2
        hover_bg = self.ACCENT_HOVER if primary else self.PANEL_HOVER
        fg = "#07101d" if primary else self.TEXT
        btn = QPushButton(text)
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {bg}; color: {fg}; padding: 7px 14px; border: none; }}"
            f"QPushButton:hover {{ background-color: {hover_bg}; }}"
        )
        btn.clicked.connect(cmd)
        return btn

    def _build_ui(self):
        self.setStyleSheet(f"background-color: {self.BG};")
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 12)
        root.setSpacing(8)

        # Top Bar
        top = QFrame(self)
        top.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        top_layout = QHBoxLayout(top)
        top_layout.setContentsMargins(16, 8, 14, 8)

        brand_lbl = QLabel("◉")
        brand_lbl.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        brand_lbl.setStyleSheet(f"color: {self.ACCENT}; border: none; background: transparent;")
        caros_lbl = QLabel(" CarOS")
        caros_lbl.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        caros_lbl.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")
        wx_lbl = QLabel("  |  WEATHER")
        wx_lbl.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        wx_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")

        top_layout.addWidget(brand_lbl)
        top_layout.addWidget(caros_lbl)
        top_layout.addWidget(wx_lbl)
        top_layout.addSpacing(18)

        self.cabin_badge = self._badge("CABIN 72°F", self.MUTED)
        self.gps_badge = self._badge("● NWS ONLINE", self.SUCCESS)
        top_layout.addWidget(self.cabin_badge)
        top_layout.addWidget(self.gps_badge)
        top_layout.addStretch()

        top_layout.addWidget(self._button("Change City", self.show_manual))
        self.refresh_btn = self._button("↻ Refresh", self.manual_refresh)
        top_layout.addWidget(self.refresh_btn)
        top_layout.addWidget(self._button("⛽ Diagnostics", lambda: self.controller.show_page("diagnostics")))
        top_layout.addWidget(self._button("⌂ Home", lambda: self.controller.show_page("welcome")))

        clock_box = QVBoxLayout()
        clock_box.setSpacing(0)
        clock_box.setContentsMargins(12, 0, 0, 0)
        self.clock = QLabel("")
        self.clock.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.clock.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        self.clock.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")
        self.date_lbl = QLabel("")
        self.date_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.date_lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        self.date_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
        clock_box.addWidget(self.clock)
        clock_box.addWidget(self.date_lbl)
        top_layout.addLayout(clock_box)

        root.addWidget(top)

        # Stacked Workspace (Main vs Manual)
        self.stack = QStackedWidget(self)
        self.stack.setStyleSheet(f"background-color: {self.BG};")
        self.main_view = self._build_main_view()
        self.manual_view = self._build_manual_view()
        self.stack.addWidget(self.main_view)
        self.stack.addWidget(self.manual_view)
        root.addWidget(self.stack, stretch=1)

        # Footer
        footer = QHBoxLayout()
        footer.setContentsMargins(2, 2, 2, 0)
        self.status = QLabel("")
        self.status.setFont(QFont("Segoe UI", 9))
        self.status.setStyleSheet(f"color: {self.MUTED};")
        src_lbl = QLabel("NWS API · AUTO-REFRESH 15M")
        src_lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        src_lbl.setStyleSheet(f"color: {self.MUTED};")
        footer.addWidget(self.status)
        footer.addStretch()
        footer.addWidget(src_lbl)
        root.addLayout(footer)

    def _build_main_view(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Alert Banner
        self.alert_banner = QFrame()
        self.alert_banner.hide()
        self.alert_banner.setStyleSheet(
            "QFrame { background-color: #3a161a; border: 1px solid #ff6b6b; }"
        )
        alert_row = QHBoxLayout(self.alert_banner)
        alert_row.setContentsMargins(14, 7, 14, 7)
        self.alert_title_lbl = QLabel("⚠ NWS WEATHER ALERT")
        self.alert_title_lbl.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        self.alert_title_lbl.setStyleSheet("color: #ff6b6b; border: none; background: transparent;")
        self.alert_msg_lbl = QLabel("")
        self.alert_msg_lbl.setFont(QFont("Segoe UI", 9))
        self.alert_msg_lbl.setStyleSheet("color: #ffe3e3; border: none; background: transparent;")
        alert_row.addWidget(self.alert_title_lbl)
        alert_row.addWidget(self.alert_msg_lbl, stretch=1)
        layout.addWidget(self.alert_banner)

        # Quick Cities Bar
        quick_bar = QFrame()
        quick_bar.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        q_row = QHBoxLayout(quick_bar)
        q_row.setContentsMargins(14, 5, 14, 5)
        q_lbl = QLabel("QUICK CITIES:")
        q_lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        q_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
        q_row.addWidget(q_lbl)
        for city_name in PRESET_CITIES:
            chip = QPushButton(city_name)
            chip.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            chip.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
            chip.setStyleSheet(
                f"QPushButton {{ background-color: {self.PANEL_2}; color: {self.TEXT}; padding: 3px 10px; border: none; }}"
                f"QPushButton:hover {{ background-color: {self.PANEL_HOVER}; color: {self.ACCENT}; }}"
            )
            chip.clicked.connect(lambda _chk=False, c=city_name: self._select_preset(c))
            q_row.addWidget(chip)
        q_row.addStretch()
        layout.addWidget(quick_bar)

        # Hero Panel
        hero = QFrame()
        hero.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        hero_row = QHBoxLayout(hero)
        hero_row.setContentsMargins(22, 14, 18, 14)

        self.icon_widget = WeatherIconWidget(190, 190, 165, "sun", bg_color=self.PANEL)
        hero_row.addWidget(self.icon_widget)
        hero_row.addSpacing(10)

        mid = QVBoxLayout()
        mid.setSpacing(4)

        loc_row = QHBoxLayout()
        self.city_lbl = QLabel("—")
        self.city_lbl.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        self.city_lbl.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")
        self.coords_lbl = QLabel("")
        self.coords_lbl.setFont(QFont("Segoe UI", 9))
        self.coords_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
        loc_row.addWidget(self.city_lbl)
        loc_row.addWidget(self.coords_lbl)
        loc_row.addStretch()
        mid.addLayout(loc_row)

        temp_row = QHBoxLayout()
        self.temp_lbl = QLabel("--°")
        self.temp_lbl.setFont(QFont("Segoe UI", 60, QFont.Weight.Bold))
        self.temp_lbl.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")
        temp_row.addWidget(self.temp_lbl)

        cond_box = QVBoxLayout()
        cond_box.setContentsMargins(16, 12, 0, 0)
        self.cond_lbl = QLabel("Awaiting Data")
        self.cond_lbl.setFont(QFont("Segoe UI", 15, QFont.Weight.Bold))
        self.cond_lbl.setStyleSheet(f"color: {self.ACCENT}; border: none; background: transparent;")
        self.period_lbl = QLabel("Current Conditions")
        self.period_lbl.setFont(QFont("Segoe UI", 10))
        self.period_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
        cond_box.addWidget(self.cond_lbl)
        cond_box.addWidget(self.period_lbl)
        temp_row.addLayout(cond_box)
        temp_row.addStretch()
        mid.addLayout(temp_row)

        adv_frame = QFrame()
        adv_frame.setStyleSheet(f"QFrame {{ background-color: {self.PANEL_2}; border: 1px solid {self.BORDER}; }}")
        adv_row = QHBoxLayout(adv_frame)
        adv_row.setContentsMargins(12, 7, 12, 7)
        self.advisory_badge = QLabel("● ROAD ADVISORY")
        self.advisory_badge.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        self.advisory_badge.setStyleSheet(f"color: {self.SUCCESS}; border: none; background: transparent;")
        self.advisory_text = QLabel("Clear road visibility and favorable traction conditions.")
        self.advisory_text.setFont(QFont("Segoe UI", 9))
        self.advisory_text.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")
        adv_row.addWidget(self.advisory_badge)
        adv_row.addWidget(self.advisory_text, stretch=1)
        mid.addWidget(adv_frame)

        detail_frame = QFrame()
        detail_frame.setStyleSheet(f"QFrame {{ background-color: {self.PANEL_2}; border: none; }}")
        d_lay = QVBoxLayout(detail_frame)
        d_lay.setContentsMargins(12, 8, 12, 8)
        self.detail_lbl = QLabel("Forecast summary will appear here once location telemetry is loaded.")
        self.detail_lbl.setWordWrap(True)
        self.detail_lbl.setFont(QFont("Segoe UI", 9))
        self.detail_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
        d_lay.addWidget(self.detail_lbl)
        mid.addWidget(detail_frame, stretch=1)

        hero_row.addLayout(mid, stretch=1)
        hero_row.addSpacing(12)

        # 6-Metric Stats Grid
        stats_grid = QGridLayout()
        stats_grid.setSpacing(8)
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
            box = QFrame()
            box.setStyleSheet(f"QFrame {{ background-color: {self.PANEL_2}; border: 1px solid {self.BORDER}; }}")
            b_lay = QVBoxLayout(box)
            b_lay.setContentsMargins(14, 9, 14, 9)
            b_lay.setSpacing(2)
            t_lbl = QLabel(title)
            t_lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
            t_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
            v_lbl = QLabel("--")
            v_lbl.setMinimumWidth(110)
            v_lbl.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
            v_lbl.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")
            b_lay.addWidget(t_lbl)
            b_lay.addWidget(v_lbl)
            stats_grid.addWidget(box, r, c_idx)
            self.stat_vals[key] = v_lbl
        hero_row.addLayout(stats_grid)

        layout.addWidget(hero, stretch=1)

        # 12-Hour Sparkline Card
        spark_card = QFrame()
        spark_card.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        s_lay = QVBoxLayout(spark_card)
        s_lay.setContentsMargins(14, 8, 14, 8)
        s_lay.setSpacing(4)

        s_head = QHBoxLayout()
        s_title = QLabel("12-HOUR TEMPERATURE TREND")
        s_title.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        s_title.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
        self.spark_range_lbl = QLabel("HOURLY FORECAST CURVE")
        self.spark_range_lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        self.spark_range_lbl.setStyleSheet(f"color: {self.ACCENT}; border: none; background: transparent;")
        s_head.addWidget(s_title)
        s_head.addStretch()
        s_head.addWidget(self.spark_range_lbl)
        s_lay.addLayout(s_head)

        self.spark_widget = SparklineWidget(spark_card)
        s_lay.addWidget(self.spark_widget)
        layout.addWidget(spark_card)

        # Extended Outlook Header & 6 Cards
        strip_header = QHBoxLayout()
        out_lbl = QLabel("EXTENDED OUTLOOK")
        out_lbl.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        out_lbl.setStyleSheet(f"color: {self.MUTED};")
        hint_lbl = QLabel("6-PERIOD NATIONAL WEATHER SERVICE FORECAST")
        hint_lbl.setFont(QFont("Segoe UI", 8))
        hint_lbl.setStyleSheet(f"color: {self.MUTED};")
        strip_header.addWidget(out_lbl)
        strip_header.addStretch()
        strip_header.addWidget(hint_lbl)
        layout.addLayout(strip_header)

        strip_row = QHBoxLayout()
        strip_row.setSpacing(8)
        self.cards = []
        for _ in range(6):
            card = QFrame()
            card.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(8, 9, 8, 9)
            c_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            c_lay.setSpacing(2)

            name_lbl = QLabel("—")
            name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name_lbl.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            name_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")

            icon_w = WeatherIconWidget(68, 52, 44, "sun", bg_color=self.PANEL)

            temp_lbl = QLabel("--°")
            temp_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            temp_lbl.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
            temp_lbl.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")

            sub_lbl = QLabel("—")
            sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            sub_lbl.setFont(QFont("Segoe UI", 8))
            sub_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")

            c_lay.addWidget(name_lbl)
            c_lay.addWidget(icon_w, alignment=Qt.AlignmentFlag.AlignCenter)
            c_lay.addWidget(temp_lbl)
            c_lay.addWidget(sub_lbl)
            strip_row.addWidget(card, stretch=1)
            self.cards.append((name_lbl, icon_w, temp_lbl, sub_lbl))

        layout.addLayout(strip_row)
        return w

    def _build_manual_view(self) -> QWidget:
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # Left Search Card
        left = QFrame()
        left.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        l_lay = QVBoxLayout(left)
        l_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        tag = QLabel("DESTINATION WEATHER TELEMETRY")
        tag.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tag.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        tag.setStyleSheet(f"color: {self.ACCENT}; border: none; background: transparent;")

        heading = QLabel("Where are you heading?")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
        heading.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")

        sub = QLabel("Enter a US city and state (e.g. Austin, TX) to sync live NWS radar & road conditions")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setFont(QFont("Segoe UI", 10))
        sub.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")

        entry_wrap = QFrame()
        entry_wrap.setStyleSheet(f"QFrame {{ background-color: {self.PANEL_2}; border: 1px solid {self.BORDER}; }}")
        e_lay = QHBoxLayout(entry_wrap)
        e_lay.setContentsMargins(12, 4, 12, 4)

        self.entry = QLineEdit()
        self.entry.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.entry.setFixedWidth(320)
        self.entry.setFont(QFont("Segoe UI", 16))
        self.entry.setStyleSheet(f"QLineEdit {{ background: {self.PANEL_2}; color: {self.TEXT}; border: none; padding: 4px; }}")
        self.entry.returnPressed.connect(self.submit_city)
        e_lay.addWidget(self.entry)

        sync_btn = self._button("Sync Weather Telemetry", self.submit_city, primary=True)

        preset_lbl = QLabel("POPULAR ROUTE HUBS")
        preset_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preset_lbl.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        preset_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")

        preset_row = QHBoxLayout()
        preset_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for city_name in PRESET_CITIES:
            preset_row.addWidget(self._button(city_name, lambda _chk=False, c=city_name: self._select_preset(c)))

        l_lay.addWidget(tag)
        l_lay.addWidget(heading)
        l_lay.addWidget(sub)
        l_lay.addSpacing(18)
        l_lay.addWidget(entry_wrap, alignment=Qt.AlignmentFlag.AlignCenter)
        l_lay.addSpacing(14)
        l_lay.addWidget(sync_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        l_lay.addSpacing(26)
        l_lay.addWidget(preset_lbl)
        l_lay.addSpacing(8)
        l_lay.addLayout(preset_row)

        # Right Featured Corridors Card
        right = QFrame()
        right.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(22, 20, 22, 20)

        r_tag = QLabel("FEATURED CORRIDORS")
        r_tag.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        r_tag.setStyleSheet(f"color: {self.ACCENT}; border: none; background: transparent;")
        r_sub = QLabel("Tap any corridor below for instant NWS weather & road traction briefing")
        r_sub.setFont(QFont("Segoe UI", 9))
        r_sub.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
        r_lay.addWidget(r_tag)
        r_lay.addWidget(r_sub)
        r_lay.addSpacing(12)

        corridors = [
            ("Richland, MI", "Local Region  •  Great Lakes Corridor", "partly"),
            ("Denver, CO", "Mountain Pass  •  I-70 Elevation Route", "snow"),
            ("Austin, TX", "Central Texas  •  I-35 Corridor", "sun"),
            ("Seattle, WA", "Pacific Northwest  •  I-5 Coastal Route", "rain"),
        ]
        for city_label, desc, icon_kind in corridors:
            c_card = CorridorCard(city_label, desc, icon_kind)
            c_card.clicked.connect(self._select_preset)
            r_lay.addWidget(c_card)

        r_lay.addStretch()

        info_strip = QFrame()
        info_strip.setStyleSheet(f"QFrame {{ background-color: {self.PANEL_2}; border: 1px solid {self.BORDER}; }}")
        i_lay = QVBoxLayout(info_strip)
        i_lay.setContentsMargins(14, 10, 14, 10)
        i_title = QLabel("LIVE TELEMETRY FEEDS")
        i_title.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        i_title.setStyleSheet(f"color: {self.SUCCESS}; border: none; background: transparent;")
        i_desc = QLabel("Hourly temperature, wind vectors, dewpoint, precipitation probability & 6-period outlook.")
        i_desc.setWordWrap(True)
        i_desc.setFont(QFont("Segoe UI", 9))
        i_desc.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")
        i_lay.addWidget(i_title)
        i_lay.addWidget(i_desc)
        r_lay.addWidget(info_strip)

        layout.addWidget(left, stretch=13)
        layout.addWidget(right, stretch=10)
        return w

    def _run_worker(self, worker: QThread):
        self._threads.add(worker)
        worker.finished.connect(lambda w=worker: self._threads.discard(w))
        worker.start()

    def _select_preset(self, city_name: str):
        self.entry.setText(city_name)
        self.submit_city()

    def update_clock(self, now: datetime):
        self.clock.setText(now.strftime("%I:%M %p").lstrip("0"))
        self.date_lbl.setText(now.strftime("%a, %b %d").upper())

    def sync_cabin_temp(self, temp_f: int):
        self.cabin_badge.setText(f"CABIN {temp_f}°F")

    def on_show(self):
        cabin_temp = getattr(self.controller, "shared_cabin_temp", None)
        if cabin_temp is not None:
            self.sync_cabin_temp(cabin_temp)
        if self.stack.currentWidget() is self.manual_view:
            self.entry.setFocus()

    def set_status(self, msg: str, error: bool = False):
        self.status.setText(msg)
        self.status.setStyleSheet(f"color: {self.ERROR if error else self.MUTED};")

    def show_manual(self):
        self.stack.setCurrentWidget(self.manual_view)
        self.entry.setFocus()
        self.entry.selectAll()

    def show_main(self):
        self.stack.setCurrentWidget(self.main_view)

    def manual_refresh(self):
        if self.coords:
            self.load_weather(*self.coords)
        else:
            self.set_status("Select a city first before refreshing.", error=True)

    def _on_auto_refresh(self):
        if self.coords:
            self.load_weather(*self.coords)

    def submit_city(self):
        q = self.entry.text().strip()
        if not q:
            self.set_status("Please type a city name.", error=True)
            return
        self.set_status(f"Looking up coordinates for {q}…")
        geo_worker = GeocodeWorker(q)
        geo_worker.finished_ok.connect(self.load_weather)
        geo_worker.failed.connect(lambda msg: self.set_status(msg, error=True))
        self._run_worker(geo_worker)

    def load_weather(self, lat: float, lon: float):
        self.coords = (lat, lon)
        self.set_status("Syncing telemetry with National Weather Service…")
        wx_worker = WeatherFetchWorker(lat, lon)
        wx_worker.finished_ok.connect(self.render)
        wx_worker.failed.connect(self._weather_failed)
        self._run_worker(wx_worker)

    def _weather_failed(self, msg: str):
        self.show_manual()
        self.set_status(msg, error=True)

    def render(self, data: dict):
        if not isinstance(data, dict) or not isinstance(data.get("now"), dict):
            self._weather_failed("Received incomplete weather telemetry.")
            return

        self.show_main()
        now = data["now"]
        daily = [p for p in (data.get("daily") or []) if isinstance(p, dict)]
        hourly = [p for p in (data.get("hourly") or []) if isinstance(p, dict)]
        alerts = [a for a in (data.get("alerts") or []) if isinstance(a, dict)]

        if alerts:
            top_alert = alerts[0]
            extra = f" (+{len(alerts) - 1} more)" if len(alerts) > 1 else ""
            self.alert_title_lbl.setText(f"⚠ {str(top_alert.get('event') or 'Weather Alert').upper()}{extra}")
            self.alert_msg_lbl.setText(str(top_alert.get("headline") or "Active National Weather Service alert in effect."))
            self.alert_banner.show()
        else:
            self.alert_banner.hide()

        city_name = str(data.get("city") or "Unknown Location")
        self.city_lbl.setText(city_name)
        if self.coords:
            self.coords_lbl.setText(f"({self.coords[0]:.2f}°, {self.coords[1]:.2f}°)")

        temp_raw = now.get("temperature")
        temp_val = temp_raw if isinstance(temp_raw, (int, float)) else 0
        unit = str(now.get("temperatureUnit") or "F")
        short_cond = str(now.get("shortForecast") or "Unavailable")
        is_day = bool(now.get("isDaytime", True))

        self.temp_lbl.setText(f"{temp_val:.0f}°{unit}" if isinstance(temp_raw, (int, float)) else "--°")
        self.cond_lbl.setText(short_cond)
        self.period_lbl.setText("Daytime Telemetry" if is_day else "Nighttime Telemetry")

        if hasattr(self.controller, "set_live_outside_weather") and isinstance(temp_raw, (int, float)):
            self.controller.set_live_outside_weather(temp_val, city_name)

        adv_title, adv_msg, adv_color = compute_road_advisory(now)
        self.advisory_badge.setText(f"● {adv_title}")
        self.advisory_badge.setStyleSheet(f"color: {adv_color}; border: none; background: transparent;")
        self.advisory_text.setText(adv_msg)

        if daily and daily[0].get("detailedForecast"):
            self.detail_lbl.setText(str(daily[0]["detailedForecast"]))
            self.detail_lbl.setStyleSheet(f"color: {self.TEXT}; border: none; background: transparent;")
        else:
            self.detail_lbl.setText(f"Current conditions: {short_cond}.")
            self.detail_lbl.setStyleSheet(f"color: {self.MUTED}; border: none; background: transparent;")

        self.icon_widget.set_icon(classify_weather(short_cond, is_day), self.PANEL)

        pop_val = (now.get("probabilityOfPrecipitation") or {}).get("value")
        pop = pop_val if isinstance(pop_val, (int, float)) else 0
        hum_val = (now.get("relativeHumidity") or {}).get("value")
        hum = hum_val if isinstance(hum_val, (int, float)) else None
        dew_val = (now.get("dewpoint") or {}).get("value")
        dew = dew_val if isinstance(dew_val, (int, float)) else None

        wind_speed = str(now.get("windSpeed") or "--")
        wind_dir = str(now.get("windDirection") or "").strip()
        self.stat_vals["Wind"].setText(f"{wind_speed} {wind_dir}".strip())
        self.stat_vals["Humidity"].setText(f"{hum:.0f}%" if hum is not None else "--")
        self.stat_vals["Rain chance"].setText(f"{pop:.0f}%")

        if dew is not None:
            dew_f = (dew * 9 / 5) + 32
            self.stat_vals["Dewpoint"].setText(f"{dew_f:.0f}°F")
        else:
            self.stat_vals["Dewpoint"].setText("--")

        nums = [int(tok) for tok in wind_speed.split() if tok.isdigit()]
        wind_mph = max(nums) if nums else 0
        if isinstance(temp_raw, (int, float)):
            if temp_val <= 50 and wind_mph > 3:
                feels = round(
                    35.74 + 0.6215 * temp_val - 35.75 * (wind_mph ** 0.16) + 0.4275 * temp_val * (wind_mph ** 0.16)
                )
            elif temp_val >= 80 and hum is not None and hum >= 40:
                feels = round(temp_val + 0.1 * (hum - 40))
            else:
                feels = round(temp_val)
            self.stat_vals["Feels Like"].setText(f"{feels}°{unit}")
        else:
            self.stat_vals["Feels Like"].setText("--")

        two_day_temps = [p["temperature"] for p in daily[:2] if isinstance(p.get("temperature"), (int, float))]
        if len(two_day_temps) >= 2:
            self.stat_vals["High / Low"].setText(f"{max(two_day_temps):.0f}° / {min(two_day_temps):.0f}°")
        elif len(two_day_temps) == 1:
            self.stat_vals["High / Low"].setText(f"{two_day_temps[0]:.0f}°")
        elif isinstance(temp_raw, (int, float)):
            self.stat_vals["High / Low"].setText(f"{temp_val:.0f}°")
        else:
            self.stat_vals["High / Low"].setText("--")

        h_temps = [p["temperature"] for p in hourly if isinstance(p.get("temperature"), (int, float))]
        if h_temps:
            self.spark_range_lbl.setText(f"LOW {min(h_temps):.0f}°  •  HIGH {max(h_temps):.0f}°")
        else:
            self.spark_range_lbl.setText("HOURLY FORECAST CURVE")
        self.spark_widget.set_hourly(hourly)

        for idx, (name_lbl, icon_w, temp_lbl, sub_lbl) in enumerate(self.cards):
            if idx < len(daily):
                p = daily[idx]
                p_name = str(p.get("name") or "—")
                p_temp = p.get("temperature")
                p_short = str(p.get("shortForecast") or "—")
                p_day = bool(p.get("isDaytime", True))

                name_lbl.setText(p_name[:12].upper())
                temp_lbl.setText(f"{p_temp:.0f}°" if isinstance(p_temp, (int, float)) else "--°")
                sub_lbl.setText((p_short[:15] + "…") if len(p_short) > 16 else p_short)
                icon_w.set_icon(classify_weather(p_short, p_day), self.PANEL)
            else:
                name_lbl.setText("—")
                temp_lbl.setText("--°")
                sub_lbl.setText("—")
                icon_w.set_icon("sun", self.PANEL)

        self.set_status(f"Last synced {datetime.now().strftime('%I:%M %p').lstrip('0')} · Source: api.weather.gov")
        self._refresh_timer.start(WEATHER_REFRESH_MS)