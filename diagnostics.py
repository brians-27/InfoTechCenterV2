"""
Vehicle Fuel, Telemetry & Diagnostics Screen for CarOS (PySide6).
"""

import math
import random
from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QCursor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class HorizontalBarWidget(QWidget):
    def __init__(self, height: int, value: float = 0.0, color: str = "#35D6C2", parent=None):
        super().__init__(parent)
        self.setFixedHeight(height)
        self.value = max(0.0, min(100.0, float(value)))
        self.color = color
        self.setStyleSheet("background: transparent; border: none;")

    def set_value(self, value: float, color: str):
        self.value = max(0.0, min(100.0, float(value)))
        self.color = color
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        w = float(self.width())
        h = float(self.height())
        painter.fillRect(QRectF(0, 0, w, h), QColor("#26323C"))
        painter.fillRect(QRectF(0, 0, w * (self.value / 100.0), h), QColor(self.color))


class FanTurbineWidget(QWidget):
    clicked = Signal()

    def __init__(self, height: int, parent=None):
        super().__init__(parent)
        self.setFixedHeight(height)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.fan_speed = 2
        self.ac_on = True
        self.angle = 0.0
        self.setStyleSheet("background: transparent; border: none;")

    def update_state(self, fan_speed: int, ac_on: bool, angle: float):
        self.fan_speed = fan_speed
        self.ac_on = ac_on
        self.angle = angle
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())
        if w <= 10:
            return

        cx, cy = h / 2.0, h / 2.0
        r = max(4.0, min(cx, cy) - 4.0)

        ring_color = QColor("#35D6C2") if self.fan_speed > 0 else QColor("#2a3642")
        painter.setPen(QPen(ring_color, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r, r)

        blade_color = (
            QColor("#63b3ff")
            if self.ac_on and self.fan_speed > 0
            else (QColor("#35D6C2") if self.fan_speed > 0 else QColor("#435261"))
        )
        pen = QPen(blade_color, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        for i in range(5):
            ang = self.angle + i * (2 * math.pi / 5)
            x1 = cx + math.cos(ang) * 3.0
            y1 = cy + math.sin(ang) * 3.0
            x2 = cx + math.cos(ang + 0.35) * (r - 3.0)
            y2 = cy + math.sin(ang + 0.35) * (r - 3.0)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#F1F5F8")))
        painter.drawEllipse(QPointF(cx, cy), 3.5, 3.5)

        stream_start = h + 6.0
        stream_end = w - 6.0
        if stream_end > stream_start + 12.0:
            for row_idx, offset_y in enumerate([-7.0, 0.0, 7.0]):
                y = cy + offset_y
                if self.fan_speed == 0:
                    painter.setPen(QPen(QColor("#222c36"), 2, Qt.PenStyle.DashLine))
                    painter.drawLine(QPointF(stream_start, y), QPointF(stream_end, y))
                else:
                    painter.setPen(QPen(blade_color, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    phase = (self.angle * 14.0 + row_idx * 12.0) % 24.0
                    x = stream_start + phase
                    while x < stream_end - 8.0:
                        seg_end = min(stream_end, x + 10.0)
                        painter.drawLine(QPointF(x, y), QPointF(seg_end, y))
                        x += 24.0


class DiagnosticsPage(QWidget):
    """
    Vehicle diagnostics & fuel telemetry dashboard featuring speed,
    RPM bar, fuel level bar, estimated range, vehicle diagnostics, tire PSI,
    interactive animated climate controls, and adjustable vehicle settings.
    """

    BG = "#050709"
    PANEL = "#10161D"
    PANEL_ALT = "#151E27"
    PANEL_HOVER = "#1E2A36"
    BORDER = "#25323D"

    WHITE = "#F1F5F8"
    MUTED = "#81909D"
    CYAN = "#35D6C2"
    GREEN = "#65DDA0"
    ORANGE = "#F2B957"
    RED = "#F16D72"

    DRIVE_MODES = ["ECO", "NORMAL", "COMFORT", "SPORT"]

    def __init__(self, parent, controller, scale: float = 1.0):
        super().__init__(parent)
        self.controller = controller
        self.scale = scale

        self.vehicle = {}
        self.climate_state = {
            "fan_speed": 2,
            "ac_on": True,
            "recirc_on": False,
            "seat_heat": 0,
        }
        self._fan_angle = 0.0
        self._anim_temp_display = 72.0
        self._target_temp_display = 72.0
        self._refuel_animating = False

        self._refuel_timer = QTimer(self)
        self._refuel_timer.timeout.connect(self._refuel_step)

        self.randomize_telemetry(update_widgets=False)
        self._build_ui()
        self._apply_telemetry_to_ui()

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._animate_climate_loop)
        self._anim_timer.start(45)

    def px(self, value: int) -> int:
        return max(1, int(value * self.scale))

    def randomize_telemetry(self, update_widgets: bool = True):
        driving_state = random.choice(["PARKED", "CRUISING", "CITY", "HIGHWAY"])
        if driving_state == "PARKED":
            speed = 0
            gear = "P"
            rpm = random.randint(720, 950)
        elif driving_state == "CITY":
            speed = random.randint(25, 45)
            gear = random.choice(["D3", "D4"])
            rpm = random.randint(1450, 2400)
        elif driving_state == "CRUISING":
            speed = random.randint(48, 62)
            gear = random.choice(["D5", "D6"])
            rpm = random.randint(1700, 2600)
        else:
            speed = random.randint(65, 82)
            gear = random.choice(["D7", "D8"])
            rpm = random.randint(2100, 3400)

        fuel = random.randint(14, 98)
        est_range = int(round(fuel * random.uniform(3.7, 4.3)))
        engine_temp = random.randint(182, 218)
        battery = round(random.uniform(12.2, 14.4), 1)
        odometer = random.randint(12400, 94850)
        trip = round(random.uniform(8.4, 349.9), 1)
        drive_mode = random.choice(self.DRIVE_MODES)
        cabin_temp = random.randint(67, 75)

        if self.controller.live_outside_temp is not None:
            outside_temp = self.controller.live_outside_temp
        else:
            outside_temp = random.randint(28, 86)

        base_psi = random.randint(32, 36)
        tires = {
            "FL": base_psi + random.choice([-1, 0, 0, 1]),
            "FR": base_psi + random.choice([-1, 0, 0, 1]),
            "RL": base_psi + random.choice([-2, -1, 0, 0]),
            "RR": base_psi + random.choice([-2, -1, 0, 0]),
        }

        self.vehicle = {
            "speed": speed,
            "gear": gear,
            "rpm": rpm,
            "fuel": fuel,
            "range": est_range,
            "engine_temp": engine_temp,
            "battery": battery,
            "odometer": odometer,
            "trip": trip,
            "drive_mode": drive_mode,
            "cabin_temp": cabin_temp,
            "outside_temp": outside_temp,
            "tires": tires,
        }
        self._target_temp_display = float(cabin_temp)
        self._anim_temp_display = float(cabin_temp)
        self.controller.set_shared_cabin_temp(cabin_temp)

        if update_widgets:
            self._apply_telemetry_to_ui()

    def _fuel_color(self, fuel_pct: int) -> str:
        if fuel_pct <= 20:
            return self.RED
        if fuel_pct <= 35:
            return self.ORANGE
        return self.GREEN

    def _tire_color(self, psi: int) -> str:
        if psi <= 30:
            return self.RED
        if psi <= 32:
            return self.ORANGE
        return self.GREEN

    def _mode_color(self, mode: str) -> str:
        return {
            "ECO": self.CYAN,
            "NORMAL": self.GREEN,
            "COMFORT": self.GREEN,
            "SPORT": self.ORANGE,
        }.get(mode, self.GREEN)

    def _set_lbl_color(self, lbl: QLabel, color: str):
        lbl.setStyleSheet(f"color: {color}; border: none; background: transparent;")

    def _apply_telemetry_to_ui(self):
        v = self.vehicle
        f_color = self._fuel_color(v["fuel"])
        rpm_pct = min(v["rpm"] / 7000.0 * 100.0, 100.0)
        rpm_color = self.RED if v["rpm"] >= 5500 else (self.ORANGE if v["rpm"] >= 3200 else self.CYAN)

        self.speed_val_lbl.setText(str(v["speed"]))
        self.gear_val_lbl.setText(v["gear"])
        self.rpm_val_lbl.setText(f'{v["rpm"]:,} RPM')
        self.mode_val_lbl.setText(v["drive_mode"])
        self._set_lbl_color(self.mode_val_lbl, self._mode_color(v["drive_mode"]))

        for m_name, pill in self.mode_pills.items():
            if m_name == v["drive_mode"]:
                pill.setStyleSheet(
                    f"QPushButton {{ background-color: {self._mode_color(m_name)}; color: #050709; "
                    f"padding: {self.px(5)}px 4px; border: none; }}"
                )
            else:
                pill.setStyleSheet(
                    f"QPushButton {{ background-color: {self.PANEL}; color: {self.MUTED}; "
                    f"padding: {self.px(5)}px 4px; border: none; }}"
                )

        self.fuel_val_lbl.setText(f'{v["fuel"]}%')
        self._set_lbl_color(self.fuel_val_lbl, f_color)
        self.fuel_status_lbl.setText("LOW FUEL" if v["fuel"] <= 20 else "REMAINING")
        self._set_lbl_color(self.fuel_status_lbl, self.RED if v["fuel"] <= 20 else self.MUTED)
        self.range_val_lbl.setText(f'{v["range"]} MI')

        eng_color = self.RED if v["engine_temp"] >= 215 else (self.ORANGE if v["engine_temp"] >= 205 else self.GREEN)
        bat_color = self.ORANGE if v["battery"] < 12.4 else self.GREEN
        self.stat_value_labels["ENGINE TEMP"].setText(str(v["engine_temp"]))
        self._set_lbl_color(self.stat_value_labels["ENGINE TEMP"], eng_color)
        self.stat_value_labels["BATTERY"].setText(str(v["battery"]))
        self._set_lbl_color(self.stat_value_labels["BATTERY"], bat_color)
        self.stat_value_labels["ODOMETER"].setText(f'{v["odometer"]:,}')
        self.stat_value_labels["TRIP A"].setText(str(v["trip"]))

        for pos, psi in v["tires"].items():
            self.tire_value_labels[pos].setText(str(psi))
            self._set_lbl_color(self.tire_value_labels[pos], self._tire_color(psi))

        self.cabin_temp_lbl.setText(f'{v["cabin_temp"]}°F')
        if self.controller.live_outside_city:
            self.outside_source_lbl.setText(f"OUTSIDE ({self.controller.live_outside_city.upper()})")
            self._set_lbl_color(self.outside_source_lbl, self.CYAN)
        else:
            self.outside_source_lbl.setText("OUTSIDE (AMBIENT SENSOR)")
            self._set_lbl_color(self.outside_source_lbl, self.MUTED)
        self.outside_temp_lbl.setText(f'{v["outside_temp"]}°F')

        self._refresh_climate_controls_ui()
        self.rpm_bar.set_value(rpm_pct, rpm_color)
        self.fuel_bar.set_value(v["fuel"], f_color)

    def set_drive_mode(self, mode: str):
        old_mode = self.vehicle.get("drive_mode", "NORMAL")
        if mode == old_mode:
            return
        self.vehicle["drive_mode"] = mode

        base_range = self.vehicle["fuel"] * 4.0
        if mode == "ECO":
            self.vehicle["range"] = int(round(base_range * 1.12))
            self.vehicle["rpm"] = max(720, int(self.vehicle["rpm"] * 0.88))
        elif mode == "SPORT":
            self.vehicle["range"] = int(round(base_range * 0.86))
            self.vehicle["rpm"] = min(6500, int(self.vehicle["rpm"] * 1.24))
        elif mode == "COMFORT":
            self.vehicle["range"] = int(round(base_range * 1.02))
            self.vehicle["rpm"] = max(740, int(self.vehicle["rpm"] * 0.95))
        else:
            self.vehicle["range"] = int(round(base_range))

        self._apply_telemetry_to_ui()

    def refuel_tank_animated(self):
        if self._refuel_animating or self.vehicle["fuel"] >= 100:
            return
        self._refuel_animating = True
        self.refuel_btn.setText("⛽ FILLING...")
        self.refuel_btn.setStyleSheet(
            f"QPushButton {{ background-color: {self.PANEL_ALT}; color: {self.CYAN}; "
            f"padding: {self.px(3)}px {self.px(10)}px; border: none; }}"
        )
        self._refuel_timer.start(28)

    def _refuel_step(self):
        if self.vehicle["fuel"] < 100:
            self.vehicle["fuel"] = min(100, self.vehicle["fuel"] + 3)
            mult = (
                4.45
                if self.vehicle["drive_mode"] == "ECO"
                else (3.5 if self.vehicle["drive_mode"] == "SPORT" else 4.0)
            )
            self.vehicle["range"] = int(round(self.vehicle["fuel"] * mult))
            f_color = self._fuel_color(self.vehicle["fuel"])
            self.fuel_val_lbl.setText(f'{self.vehicle["fuel"]}%')
            self._set_lbl_color(self.fuel_val_lbl, f_color)
            self.fuel_status_lbl.setText("REFUELING")
            self._set_lbl_color(self.fuel_status_lbl, self.CYAN)
            self.range_val_lbl.setText(f'{self.vehicle["range"]} MI')
            self.fuel_bar.set_value(self.vehicle["fuel"], f_color)
        else:
            self._refuel_timer.stop()
            self._refuel_animating = False
            self.fuel_status_lbl.setText("FULL TANK")
            self._set_lbl_color(self.fuel_status_lbl, self.GREEN)
            self.refuel_btn.setText("⛽ Refuel")
            self.refuel_btn.setStyleSheet(
                f"QPushButton {{ background-color: {self.PANEL_ALT}; color: {self.WHITE}; "
                f"padding: {self.px(3)}px {self.px(10)}px; border: none; }}"
            )

    def reset_trip_a(self):
        self.vehicle["trip"] = 0.0
        trip_lbl = self.stat_value_labels["TRIP A"]
        trip_lbl.setText("0.0")
        self._set_lbl_color(trip_lbl, self.CYAN)
        QTimer.singleShot(600, lambda: self._set_lbl_color(trip_lbl, self.WHITE))

    def adjust_cabin_temp(self, delta: int):
        new_temp = max(60, min(82, self.vehicle["cabin_temp"] + delta))
        self.vehicle["cabin_temp"] = new_temp
        self._target_temp_display = float(new_temp)
        self.controller.set_shared_cabin_temp(new_temp)

        tint = "#63b3ff" if delta < 0 else self.ORANGE
        self._set_lbl_color(self.cabin_temp_lbl, tint)
        QTimer.singleShot(450, lambda: self._set_lbl_color(self.cabin_temp_lbl, self.CYAN))

    def cycle_fan_speed(self):
        self.climate_state["fan_speed"] = (self.climate_state["fan_speed"] + 1) % 5
        self._refresh_climate_controls_ui()

    def toggle_ac(self):
        self.climate_state["ac_on"] = not self.climate_state["ac_on"]
        self._refresh_climate_controls_ui()

    def toggle_recirc(self):
        self.climate_state["recirc_on"] = not self.climate_state["recirc_on"]
        self._refresh_climate_controls_ui()

    def cycle_seat_heat(self):
        self.climate_state["seat_heat"] = (self.climate_state["seat_heat"] + 1) % 4
        self._refresh_climate_controls_ui()

    def _refresh_climate_controls_ui(self):
        fan = self.climate_state["fan_speed"]
        self.fan_lbl.setText("FAN OFF" if fan == 0 else f"FAN LVL {fan}")
        for idx, bar in enumerate(self.fan_bars):
            bar.setStyleSheet(f"background-color: {self.CYAN if idx < fan else '#26323C'}; border: none;")

        ac_on = self.climate_state["ac_on"]
        self.ac_btn.setText("❄ A/C ON" if ac_on else "❄ A/C OFF")
        self.ac_btn.setStyleSheet(
            f"QPushButton {{ background-color: {'#1b3a4b' if ac_on else self.PANEL_ALT}; "
            f"color: {'#63b3ff' if ac_on else self.MUTED}; padding: {self.px(6)}px 4px; border: none; }}"
        )

        rec_on = self.climate_state["recirc_on"]
        self.recirc_btn.setText("↻ RECIRC" if rec_on else "↻ FRESH AIR")
        self.recirc_btn.setStyleSheet(
            f"QPushButton {{ background-color: {'#193833' if rec_on else self.PANEL_ALT}; "
            f"color: {self.CYAN if rec_on else self.MUTED}; padding: {self.px(6)}px 4px; border: none; }}"
        )

        seat = self.climate_state["seat_heat"]
        seat_colors = [self.MUTED, "#f2b957", "#f58a42", "#f16D72"]
        seat_bgs = [self.PANEL_ALT, "#2e2416", "#362015", "#3b181b"]
        self.seat_btn.setText("♨ SEAT OFF" if seat == 0 else f"♨ SEAT {'●' * seat}")
        self.seat_btn.setStyleSheet(
            f"QPushButton {{ background-color: {seat_bgs[seat]}; color: {seat_colors[seat]}; "
            f"padding: {self.px(6)}px 4px; border: none; }}"
        )

    def _animate_climate_loop(self):
        diff = self._target_temp_display - self._anim_temp_display
        if abs(diff) > 0.05:
            self._anim_temp_display += diff * 0.35
            self.cabin_temp_lbl.setText(f"{round(self._anim_temp_display)}°F")
        elif int(round(self._anim_temp_display)) != self.vehicle.get("cabin_temp", 72):
            self._anim_temp_display = float(self.vehicle["cabin_temp"])
            self.cabin_temp_lbl.setText(f"{self.vehicle['cabin_temp']}°F")

        fan = self.climate_state["fan_speed"]
        if fan > 0:
            self._fan_angle = (self._fan_angle + fan * 0.16) % (2 * math.pi)
        self.fan_widget.update_state(fan, self.climate_state["ac_on"], self._fan_angle)

    def _make_card(self, padding: int = 20) -> QFrame:
        card = QFrame()
        card.setStyleSheet(f"QFrame {{ background-color: {self.PANEL}; border: 1px solid {self.BORDER}; }}")
        lay = QVBoxLayout(card)
        p = self.px(padding)
        lay.setContentsMargins(p, p, p, p)
        return card

    def _make_label(self, text: str, size: int = 12, color: str = WHITE, bold: bool = False) -> QLabel:
        lbl = QLabel(text)
        weight = QFont.Weight.Bold if bold else QFont.Weight.Normal
        lbl.setFont(QFont("Segoe UI", self.px(size), weight))
        lbl.setStyleSheet(f"color: {color}; border: none; background: transparent;")
        return lbl

    def _card_heading(self, parent_layout: QVBoxLayout, title: str, subtitle: str = None):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, self.px(12))
        row.addWidget(self._make_label(title, 12, self.MUTED, bold=True))
        row.addStretch()
        if subtitle:
            row.addWidget(self._make_label(subtitle, 10, self.CYAN))
        parent_layout.addLayout(row)

    def _nav_button(self, text: str, cmd) -> QPushButton:
        btn = QPushButton(text)
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn.setFont(QFont("Segoe UI", self.px(10), QFont.Weight.Bold))
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {self.PANEL_ALT}; color: {self.WHITE}; "
            f"padding: {self.px(7)}px {self.px(14)}px; border: none; }}"
            f"QPushButton:hover {{ background-color: {self.PANEL_HOVER}; }}"
        )
        btn.clicked.connect(cmd)
        return btn

    def _build_ui(self):
        self.setStyleSheet(f"background-color: {self.BG};")
        root = QVBoxLayout(self)
        root.setContentsMargins(self.px(30), self.px(20), self.px(30), self.px(20))
        root.setSpacing(self.px(14))

        # Header
        header = QHBoxLayout()
        logo = QLabel("C")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(self.px(42), self.px(36))
        logo.setFont(QFont("Segoe UI", self.px(20), QFont.Weight.Bold))
        logo.setStyleSheet(f"background-color: {self.CYAN}; color: {self.BG}; border: none;")

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title_col.addWidget(self._make_label("CAR OS", 19, self.WHITE, bold=True))
        title_col.addWidget(self._make_label("DIAGNOSTICS & FUEL TELEMETRY", 8, self.MUTED))

        header.addWidget(logo)
        header.addSpacing(self.px(12))
        header.addLayout(title_col)
        header.addStretch()

        header.addWidget(self._nav_button("⌂ Home", lambda: self.controller.show_page("welcome")))
        header.addWidget(self._nav_button("⛅ Weather", lambda: self.controller.show_page("weather")))
        header.addWidget(self._nav_button("↻ New Stats", lambda: self.randomize_telemetry(True)))
        header.addSpacing(self.px(10))

        self.driver_badge = self._make_label("●  DRIVER READY", 10, self.GREEN, bold=True)
        self.time_label = self._make_label("--:--", 19, self.WHITE, bold=True)
        self.date_label = self._make_label("", 10, self.MUTED)
        header.addWidget(self.driver_badge)
        header.addSpacing(self.px(12))
        header.addWidget(self.time_label)
        header.addSpacing(self.px(8))
        header.addWidget(self.date_label)
        root.addLayout(header)

        # 3-Column Dashboard Body
        body = QHBoxLayout()
        body.setSpacing(self.px(12))

        # LEFT PANEL - SPEEDOMETER & DRIVING
        left = self._make_card(22)
        l_lay = left.layout()
        self._card_heading(l_lay, "DRIVING", "LIVE DATA")

        l_lay.addStretch()
        self.speed_val_lbl = self._make_label(str(self.vehicle["speed"]), 76, self.WHITE, bold=True)
        self.speed_val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mph_lbl = self._make_label("MPH", 13, self.MUTED, bold=True)
        mph_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l_lay.addWidget(self.speed_val_lbl)
        l_lay.addWidget(mph_lbl)
        l_lay.addSpacing(self.px(18))

        gear_row = QHBoxLayout()
        gear_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        gear_row.addWidget(self._make_label("GEAR", 10, self.MUTED, bold=True))
        gear_row.addSpacing(self.px(12))
        self.gear_val_lbl = self._make_label(self.vehicle["gear"], 27, self.CYAN, bold=True)
        gear_row.addWidget(self.gear_val_lbl)
        l_lay.addLayout(gear_row)
        l_lay.addStretch()

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background-color: {self.BORDER}; border: none;")
        l_lay.addWidget(sep)
        l_lay.addSpacing(self.px(10))

        rpm_top = QHBoxLayout()
        rpm_top.addWidget(self._make_label("ENGINE RPM", 10, self.MUTED, bold=True))
        rpm_top.addStretch()
        self.rpm_val_lbl = self._make_label(f'{self.vehicle["rpm"]:,} RPM', 11, self.WHITE, bold=True)
        rpm_top.addWidget(self.rpm_val_lbl)
        l_lay.addLayout(rpm_top)
        l_lay.addSpacing(self.px(8))

        self.rpm_bar = HorizontalBarWidget(self.px(12), 50, self.CYAN)
        l_lay.addWidget(self.rpm_bar)
        l_lay.addSpacing(self.px(14))

        mode_box = QFrame()
        mode_box.setStyleSheet(f"QFrame {{ background-color: {self.PANEL_ALT}; border: none; }}")
        m_lay = QVBoxLayout(mode_box)
        m_lay.setContentsMargins(self.px(15), self.px(12), self.px(15), self.px(12))
        m_top = QHBoxLayout()
        m_top.addWidget(self._make_label("DRIVE MODE", 9, self.MUTED, bold=True))
        m_top.addStretch()
        self.mode_val_lbl = self._make_label(self.vehicle["drive_mode"], 13, self.GREEN, bold=True)
        m_top.addWidget(self.mode_val_lbl)
        m_lay.addLayout(m_top)
        m_lay.addSpacing(self.px(8))

        pills_row = QHBoxLayout()
        pills_row.setSpacing(4)
        self.mode_pills = {}
        for m_name in self.DRIVE_MODES:
            pill = QPushButton(m_name)
            pill.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            pill.setFont(QFont("Segoe UI", self.px(8), QFont.Weight.Bold))
            pill.clicked.connect(lambda _chk=False, m=m_name: self.set_drive_mode(m))
            pills_row.addWidget(pill, stretch=1)
            self.mode_pills[m_name] = pill
        m_lay.addLayout(pills_row)
        l_lay.addWidget(mode_box)

        body.addWidget(left, stretch=11)

        # CENTER PANEL - FUEL & DIAGNOSTICS
        center_col = QVBoxLayout()
        center_col.setSpacing(self.px(12))

        fuel_card = self._make_card(20)
        f_lay = fuel_card.layout()
        f_head = QHBoxLayout()
        f_head.addWidget(self._make_label("FUEL LEVEL", 12, self.MUTED, bold=True))
        f_head.addStretch()
        self.refuel_btn = QPushButton("⛽ Refuel")
        self.refuel_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.refuel_btn.setFont(QFont("Segoe UI", self.px(9), QFont.Weight.Bold))
        self.refuel_btn.setStyleSheet(
            f"QPushButton {{ background-color: {self.PANEL_ALT}; color: {self.WHITE}; "
            f"padding: {self.px(3)}px {self.px(10)}px; border: none; }}"
            f"QPushButton:hover {{ background-color: {self.PANEL_HOVER}; }}"
        )
        self.refuel_btn.clicked.connect(self.refuel_tank_animated)
        f_head.addWidget(self.refuel_btn)
        f_lay.addLayout(f_head)
        f_lay.addSpacing(self.px(8))

        f_info = QHBoxLayout()
        self.fuel_val_lbl = self._make_label(f'{self.vehicle["fuel"]}%', 38, self.GREEN, bold=True)
        self.fuel_status_lbl = self._make_label("REMAINING", 9, self.MUTED, bold=True)
        f_info.addWidget(self.fuel_val_lbl)
        f_info.addStretch()
        f_info.addWidget(self.fuel_status_lbl)
        f_lay.addLayout(f_info)
        f_lay.addSpacing(self.px(10))

        self.fuel_bar = HorizontalBarWidget(self.px(13), self.vehicle["fuel"], self.GREEN)
        f_lay.addWidget(self.fuel_bar)
        f_lay.addSpacing(self.px(10))

        f_det = QHBoxLayout()
        f_det.addWidget(self._make_label("ESTIMATED RANGE", 9, self.MUTED, bold=True))
        f_det.addStretch()
        self.range_val_lbl = self._make_label(f'{self.vehicle["range"]} MI', 14, self.WHITE, bold=True)
        f_det.addWidget(self.range_val_lbl)
        f_lay.addLayout(f_det)
        center_col.addWidget(fuel_card)

        info_card = self._make_card(20)
        i_lay = info_card.layout()
        i_head = QHBoxLayout()
        i_head.addWidget(self._make_label("SYSTEM DIAGNOSTICS", 12, self.MUTED, bold=True))
        i_head.addStretch()
        reset_btn = QPushButton("Reset Trip A")
        reset_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        reset_btn.setFont(QFont("Segoe UI", self.px(9), QFont.Weight.Bold))
        reset_btn.setStyleSheet(
            f"QPushButton {{ background-color: {self.PANEL_ALT}; color: {self.CYAN}; "
            f"padding: {self.px(3)}px {self.px(10)}px; border: none; }}"
            f"QPushButton:hover {{ background-color: {self.PANEL_HOVER}; }}"
        )
        reset_btn.clicked.connect(self.reset_trip_a)
        i_head.addWidget(reset_btn)
        i_lay.addLayout(i_head)
        i_lay.addSpacing(self.px(10))

        stats_grid = QGridLayout()
        stats_grid.setSpacing(self.px(8))
        self.stat_value_labels = {}
        stats = [
            ("ENGINE TEMP", self.vehicle["engine_temp"], "°F", self.ORANGE),
            ("BATTERY", self.vehicle["battery"], "V", self.GREEN),
            ("ODOMETER", f'{self.vehicle["odometer"]:,}', "MI", self.WHITE),
            ("TRIP A", self.vehicle["trip"], "MI", self.WHITE),
        ]
        for idx, (title, val, unit, col) in enumerate(stats):
            box = QFrame()
            box.setStyleSheet(f"QFrame {{ background-color: {self.PANEL_ALT}; border: none; }}")
            b_lay = QVBoxLayout(box)
            b_lay.setContentsMargins(self.px(15), self.px(13), self.px(15), self.px(13))
            b_lay.addWidget(self._make_label(title, 10, self.MUTED, bold=True))
            val_row = QHBoxLayout()
            val_lbl = self._make_label(str(val), 23, col, bold=True)
            val_row.addWidget(val_lbl)
            val_row.addWidget(self._make_label(unit, 10, self.MUTED))
            val_row.addStretch()
            b_lay.addLayout(val_row)
            stats_grid.addWidget(box, idx // 2, idx % 2)
            self.stat_value_labels[title] = val_lbl
        i_lay.addLayout(stats_grid)
        center_col.addWidget(info_card, stretch=1)

        body.addLayout(center_col, stretch=10)

        # RIGHT PANEL - TIRE PRESSURE & CLIMATE
        right_col = QVBoxLayout()
        right_col.setSpacing(self.px(12))

        tire_card = self._make_card(20)
        t_lay = tire_card.layout()
        self._card_heading(t_lay, "TIRE PRESSURE", "PSI")
        tire_grid = QGridLayout()
        tire_grid.setSpacing(self.px(8))
        self.tire_value_labels = {}
        for r_idx, positions in enumerate([("FL", "FR"), ("RL", "RR")]):
            for c_idx, pos in enumerate(positions):
                psi = self.vehicle["tires"][pos]
                t_box = QFrame()
                t_box.setStyleSheet(f"QFrame {{ background-color: {self.PANEL_ALT}; border: none; }}")
                tb_lay = QVBoxLayout(t_box)
                tb_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
                tb_lay.setContentsMargins(self.px(12), self.px(13), self.px(12), self.px(13))
                pos_lbl = self._make_label(pos, 10, self.MUTED, bold=True)
                pos_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                val_lbl = self._make_label(str(psi), 25, self.GREEN, bold=True)
                val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                unit_lbl = self._make_label("PSI", 8, self.MUTED)
                unit_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                tb_lay.addWidget(pos_lbl)
                tb_lay.addWidget(val_lbl)
                tb_lay.addWidget(unit_lbl)
                tire_grid.addWidget(t_box, r_idx, c_idx)
                self.tire_value_labels[pos] = val_lbl
        t_lay.addLayout(tire_grid)
        right_col.addWidget(tire_card)

        clim_card = self._make_card(20)
        c_lay = clim_card.layout()
        self._card_heading(c_lay, "CLIMATE CONTROL", "DUAL-ZONE")

        temp_row = QHBoxLayout()
        temp_left = QVBoxLayout()
        temp_left.setSpacing(2)
        temp_left.addWidget(self._make_label("CABIN TARGET", 9, self.MUTED, bold=True))
        self.cabin_temp_lbl = self._make_label(f'{self.vehicle["cabin_temp"]}°F', 34, self.CYAN, bold=True)
        temp_left.addWidget(self.cabin_temp_lbl)
        temp_row.addLayout(temp_left)
        temp_row.addStretch()

        minus_btn = QPushButton("−")
        minus_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        minus_btn.setFixedWidth(self.px(42))
        minus_btn.setFont(QFont("Segoe UI", self.px(16), QFont.Weight.Bold))
        minus_btn.setStyleSheet(
            f"QPushButton {{ background-color: {self.PANEL_ALT}; color: #63b3ff; padding: {self.px(4)}px; border: none; }}"
            f"QPushButton:hover {{ background-color: {self.PANEL_HOVER}; }}"
        )
        minus_btn.clicked.connect(lambda: self.adjust_cabin_temp(-1))

        plus_btn = QPushButton("+")
        plus_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        plus_btn.setFixedWidth(self.px(42))
        plus_btn.setFont(QFont("Segoe UI", self.px(16), QFont.Weight.Bold))
        plus_btn.setStyleSheet(
            f"QPushButton {{ background-color: {self.PANEL_ALT}; color: {self.ORANGE}; padding: {self.px(4)}px; border: none; }}"
            f"QPushButton:hover {{ background-color: {self.PANEL_HOVER}; }}"
        )
        plus_btn.clicked.connect(lambda: self.adjust_cabin_temp(1))

        temp_row.addWidget(minus_btn)
        temp_row.addSpacing(self.px(6))
        temp_row.addWidget(plus_btn)
        c_lay.addLayout(temp_row)
        c_lay.addSpacing(self.px(8))

        fan_box = QFrame()
        fan_box.setStyleSheet(f"QFrame {{ background-color: {self.PANEL_ALT}; border: none; }}")
        fan_row = QHBoxLayout(fan_box)
        fan_row.setContentsMargins(self.px(10), self.px(7), self.px(10), self.px(7))
        self.fan_widget = FanTurbineWidget(self.px(32))
        self.fan_widget.clicked.connect(self.cycle_fan_speed)
        fan_row.addWidget(self.fan_widget, stretch=1)

        fan_right = QVBoxLayout()
        fan_right.setSpacing(3)
        self.fan_lbl = self._make_label("FAN LVL 2", 8, self.CYAN, bold=True)
        self.fan_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        fan_right.addWidget(self.fan_lbl)

        bars_row = QHBoxLayout()
        bars_row.setAlignment(Qt.AlignmentFlag.AlignRight)
        bars_row.setSpacing(2)
        self.fan_bars = []
        for _ in range(4):
            b = QFrame()
            b.setFixedSize(self.px(11), self.px(5))
            b.setStyleSheet(f"background-color: {self.CYAN}; border: none;")
            bars_row.addWidget(b)
            self.fan_bars.append(b)
        fan_right.addLayout(bars_row)
        fan_row.addLayout(fan_right)
        c_lay.addWidget(fan_box)
        c_lay.addSpacing(self.px(8))

        tog_row = QHBoxLayout()
        tog_row.setSpacing(4)
        self.ac_btn = QPushButton("❄ A/C ON")
        self.recirc_btn = QPushButton("↻ FRESH AIR")
        self.seat_btn = QPushButton("♨ SEAT OFF")
        for btn in (self.ac_btn, self.recirc_btn, self.seat_btn):
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.setFont(QFont("Segoe UI", self.px(8), QFont.Weight.Bold))
            tog_row.addWidget(btn, stretch=1)
        self.ac_btn.clicked.connect(self.toggle_ac)
        self.recirc_btn.clicked.connect(self.toggle_recirc)
        self.seat_btn.clicked.connect(self.cycle_seat_heat)
        c_lay.addLayout(tog_row)

        c_sep = QFrame()
        c_sep.setFixedHeight(1)
        c_sep.setStyleSheet(f"background-color: {self.BORDER}; border: none;")
        c_lay.addSpacing(self.px(6))
        c_lay.addWidget(c_sep)
        c_lay.addSpacing(self.px(6))

        c_bot = QHBoxLayout()
        self.outside_source_lbl = self._make_label("OUTSIDE (AMBIENT SENSOR)", 9, self.MUTED, bold=True)
        self.outside_temp_lbl = self._make_label(f'{self.vehicle["outside_temp"]}°F', 13, self.WHITE, bold=True)
        c_bot.addWidget(self.outside_source_lbl)
        c_bot.addStretch()
        c_bot.addWidget(self.outside_temp_lbl)
        c_lay.addLayout(c_bot)

        right_col.addWidget(clim_card, stretch=1)
        body.addLayout(right_col, stretch=10)

        root.addLayout(body, stretch=1)

        # Footer
        footer = QHBoxLayout()
        footer.addWidget(self._make_label("CAR OS  /  DIAGNOSTICS & FUEL TELEMETRY", 9, self.MUTED, bold=True))
        footer.addStretch()
        footer.addWidget(self._make_label("DEMO SYSTEM  •  DYNAMIC TELEMETRY SIMULATION", 9, self.MUTED))
        root.addLayout(footer)

        self._refresh_climate_controls_ui()

    def on_show(self):
        self.randomize_telemetry(update_widgets=True)
        if self.controller.user_name:
            self.driver_badge.setText(f"●  {self.controller.user_name.upper()}")

    def update_clock(self, now: datetime):
        self.time_label.setText(now.strftime("%I:%M %p").lstrip("0"))
        self.date_label.setText(now.strftime("%A, %B %d, %Y"))