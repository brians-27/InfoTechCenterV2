"""
Vehicle Fuel, Telemetry & Diagnostics Screen for CarOS.
"""

import math
import random
import tkinter as tk


class DiagnosticsPage(tk.Frame):
    """
    Full-featured vehicle diagnostics & fuel telemetry dashboard featuring speed,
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

    def __init__(self, parent, controller, scale=1.0):
        super().__init__(parent, bg=self.BG)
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

        self.randomize_telemetry(update_widgets=False)
        self._build_ui()
        self._animate_climate_loop()

    def px(self, value):
        return int(value * self.scale)

    def randomize_telemetry(self, update_widgets=True):
        """Generate coherent, realistic randomized vehicle & fuel telemetry."""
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

    def _fuel_color(self, fuel_pct):
        if fuel_pct <= 20:
            return self.RED
        if fuel_pct <= 35:
            return self.ORANGE
        return self.GREEN

    def _tire_color(self, psi):
        if psi <= 30:
            return self.RED
        if psi <= 32:
            return self.ORANGE
        return self.GREEN

    def _mode_color(self, mode):
        return {
            "ECO": self.CYAN,
            "NORMAL": self.GREEN,
            "COMFORT": self.GREEN,
            "SPORT": self.ORANGE,
        }.get(mode, self.GREEN)

    def _apply_telemetry_to_ui(self):
        v = self.vehicle
        f_color = self._fuel_color(v["fuel"])
        rpm_pct = min(v["rpm"] / 7000 * 100, 100)
        rpm_color = self.RED if v["rpm"] >= 5500 else (self.ORANGE if v["rpm"] >= 3200 else self.CYAN)

        self.speed_val_lbl.config(text=str(v["speed"]))
        self.gear_val_lbl.config(text=v["gear"])
        self.rpm_val_lbl.config(text=f'{v["rpm"]:,} RPM')
        self.mode_val_lbl.config(text=v["drive_mode"], fg=self._mode_color(v["drive_mode"]))

        for m_name, pill in self.mode_pills.items():
            if m_name == v["drive_mode"]:
                pill.config(bg=self._mode_color(m_name), fg="#050709")
            else:
                pill.config(bg=self.PANEL, fg=self.MUTED)

        self.fuel_val_lbl.config(text=f'{v["fuel"]}%', fg=f_color)
        self.fuel_status_lbl.config(
            text="LOW FUEL" if v["fuel"] <= 20 else "REMAINING",
            fg=self.RED if v["fuel"] <= 20 else self.MUTED,
        )
        self.range_val_lbl.config(text=f'{v["range"]} MI')

        eng_color = self.RED if v["engine_temp"] >= 215 else (self.ORANGE if v["engine_temp"] >= 205 else self.GREEN)
        bat_color = self.ORANGE if v["battery"] < 12.4 else self.GREEN
        self.stat_value_labels["ENGINE TEMP"].config(text=str(v["engine_temp"]), fg=eng_color)
        self.stat_value_labels["BATTERY"].config(text=str(v["battery"]), fg=bat_color)
        self.stat_value_labels["ODOMETER"].config(text=f'{v["odometer"]:,}')
        self.stat_value_labels["TRIP A"].config(text=str(v["trip"]))

        for pos, psi in v["tires"].items():
            self.tire_value_labels[pos].config(text=str(psi), fg=self._tire_color(psi))

        self.cabin_temp_lbl.config(text=f'{v["cabin_temp"]}°F')
        if self.controller.live_outside_city:
            self.outside_source_lbl.config(text=f"OUTSIDE ({self.controller.live_outside_city.upper()})", fg=self.CYAN)
        else:
            self.outside_source_lbl.config(text="OUTSIDE (AMBIENT SENSOR)", fg=self.MUTED)
        self.outside_temp_lbl.config(text=f'{v["outside_temp"]}°F')

        self._refresh_climate_controls_ui()
        self.after(20, lambda: self._draw_bar(self.rpm_canvas, rpm_pct, rpm_color))
        self.after(20, lambda: self._draw_bar(self.fuel_canvas, v["fuel"], f_color))

    def set_drive_mode(self, mode):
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
        self.refuel_btn.config(text="⛽ FILLING...", fg=self.CYAN)

        def step():
            if self.vehicle["fuel"] < 100:
                self.vehicle["fuel"] = min(100, self.vehicle["fuel"] + 3)
                mult = (
                    4.45
                    if self.vehicle["drive_mode"] == "ECO"
                    else (3.5 if self.vehicle["drive_mode"] == "SPORT" else 4.0)
                )
                self.vehicle["range"] = int(round(self.vehicle["fuel"] * mult))
                f_color = self._fuel_color(self.vehicle["fuel"])
                self.fuel_val_lbl.config(text=f'{self.vehicle["fuel"]}%', fg=f_color)
                self.fuel_status_lbl.config(text="REFUELING", fg=self.CYAN)
                self.range_val_lbl.config(text=f'{self.vehicle["range"]} MI')
                self._draw_bar(self.fuel_canvas, self.vehicle["fuel"], f_color)
                self.after(28, step)
            else:
                self._refuel_animating = False
                self.fuel_status_lbl.config(text="FULL TANK", fg=self.GREEN)
                self.refuel_btn.config(text="⛽ Refuel", fg=self.WHITE)

        step()

    def reset_trip_a(self):
        self.vehicle["trip"] = 0.0
        self.stat_value_labels["TRIP A"].config(text="0.0", fg=self.CYAN)
        self.after(600, lambda: self.stat_value_labels["TRIP A"].config(fg=self.WHITE))

    def adjust_cabin_temp(self, delta):
        new_temp = max(60, min(82, self.vehicle["cabin_temp"] + delta))
        self.vehicle["cabin_temp"] = new_temp
        self._target_temp_display = float(new_temp)
        self.controller.set_shared_cabin_temp(new_temp)

        tint = "#63b3ff" if delta < 0 else self.ORANGE
        self.cabin_temp_lbl.config(fg=tint)
        self.after(450, lambda: self.cabin_temp_lbl.config(fg=self.CYAN))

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
        self.fan_lbl.config(text="FAN OFF" if fan == 0 else f"FAN LVL {fan}")
        for idx, bar in enumerate(self.fan_bars):
            bar.config(bg=self.CYAN if idx < fan else "#26323C")

        ac_on = self.climate_state["ac_on"]
        self.ac_btn.config(
            bg="#1b3a4b" if ac_on else self.PANEL_ALT,
            fg="#63b3ff" if ac_on else self.MUTED,
            text="❄ A/C ON" if ac_on else "❄ A/C OFF",
        )

        rec_on = self.climate_state["recirc_on"]
        self.recirc_btn.config(
            bg="#193833" if rec_on else self.PANEL_ALT,
            fg=self.CYAN if rec_on else self.MUTED,
            text="↻ RECIRC" if rec_on else "↻ FRESH AIR",
        )

        seat = self.climate_state["seat_heat"]
        seat_colors = [self.MUTED, "#f2b957", "#f58a42", "#f16D72"]
        seat_bgs = [self.PANEL_ALT, "#2e2416", "#362015", "#3b181b"]
        self.seat_btn.config(
            bg=seat_bgs[seat],
            fg=seat_colors[seat],
            text="♨ SEAT OFF" if seat == 0 else f"♨ SEAT {'●' * seat}",
        )

    def _animate_climate_loop(self):
        diff = self._target_temp_display - self._anim_temp_display
        if abs(diff) > 0.05:
            self._anim_temp_display += diff * 0.35
            self.cabin_temp_lbl.config(text=f"{round(self._anim_temp_display)}°F")
        elif int(round(self._anim_temp_display)) != self.vehicle.get("cabin_temp", 72):
            self._anim_temp_display = float(self.vehicle["cabin_temp"])
            self.cabin_temp_lbl.config(text=f"{self.vehicle['cabin_temp']}°F")

        fan = self.climate_state["fan_speed"]
        if fan > 0:
            self._fan_angle = (self._fan_angle + fan * 0.16) % (2 * math.pi)
        self._draw_fan_turbine(fan)

        self.after(45, self._animate_climate_loop)

    def _draw_fan_turbine(self, fan_speed):
        c = self.fan_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w <= 10:
            return

        cx, cy = h / 2, h / 2
        r = min(cx, cy) - 4

        ring_color = self.CYAN if fan_speed > 0 else "#2a3642"
        c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=ring_color, width=2)

        blade_color = (
            "#63b3ff"
            if self.climate_state["ac_on"] and fan_speed > 0
            else (self.CYAN if fan_speed > 0 else "#435261")
        )
        for i in range(5):
            ang = self._fan_angle + i * (2 * math.pi / 5)
            x1 = cx + math.cos(ang) * 3
            y1 = cy + math.sin(ang) * 3
            x2 = cx + math.cos(ang + 0.35) * (r - 3)
            y2 = cy + math.sin(ang + 0.35) * (r - 3)
            c.create_line(x1, y1, x2, y2, fill=blade_color, width=3, capstyle="round")

        c.create_oval(cx - 3.5, cy - 3.5, cx + 3.5, cy + 3.5, fill=self.WHITE, outline="")

        stream_start = h + 6
        stream_end = w - 6
        if stream_end > stream_start + 12:
            for row_idx, offset_y in enumerate([-7, 0, 7]):
                y = cy + offset_y
                if fan_speed == 0:
                    c.create_line(stream_start, y, stream_end, y, fill="#222c36", width=2, dash=(4, 4))
                else:
                    phase = (self._fan_angle * 14 + row_idx * 12) % 24
                    x = stream_start + phase
                    while x < stream_end - 8:
                        seg_end = min(stream_end, x + 10)
                        c.create_line(x, y, seg_end, y, fill=blade_color, width=2, capstyle="round")
                        x += 24

    def _make_card(self, parent, padding=20):
        return tk.Frame(
            parent,
            bg=self.PANEL,
            padx=self.px(padding),
            pady=self.px(padding),
            highlightbackground=self.BORDER,
            highlightthickness=1,
        )

    def _make_label(self, parent, text, size=12, color=WHITE, weight="normal", bg=PANEL):
        return tk.Label(
            parent, text=text, font=("Segoe UI", self.px(size), weight), fg=color, bg=bg
        )

    def _card_heading(self, parent, title, subtitle=None):
        heading = tk.Frame(parent, bg=self.PANEL)
        heading.pack(fill="x", pady=(0, self.px(16)))
        self._make_label(heading, title, 12, self.MUTED, "bold").pack(side="left")
        if subtitle:
            self._make_label(heading, subtitle, 10, self.CYAN).pack(side="right")
        return heading

    def _draw_bar(self, canvas, value, color):
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width <= 1:
            return
        canvas.create_rectangle(0, 0, width, height, fill="#26323C", outline="")
        canvas.create_rectangle(0, 0, width * (value / 100), height, fill=color, outline="")

    def _create_stat(self, parent, title, value, unit, color=WHITE):
        container = tk.Frame(parent, bg=self.PANEL_ALT, padx=self.px(15), pady=self.px(13))
        self._make_label(container, title, 10, self.MUTED, "bold", self.PANEL_ALT).pack(anchor="w")

        value_row = tk.Frame(container, bg=self.PANEL_ALT)
        value_row.pack(anchor="w", pady=(self.px(7), 0))

        val_lbl = self._make_label(value_row, value, 23, color, "bold", self.PANEL_ALT)
        val_lbl.pack(side="left")
        self._make_label(value_row, unit, 10, self.MUTED, "normal", self.PANEL_ALT).pack(
            side="left", padx=(self.px(5), 0), pady=(self.px(7), 0)
        )
        return container, val_lbl

    def _nav_button(self, parent, text, cmd):
        btn = tk.Label(
            parent,
            text=text,
            font=("Segoe UI", self.px(10), "bold"),
            fg=self.WHITE,
            bg=self.PANEL_ALT,
            padx=self.px(14),
            pady=self.px(7),
            cursor="hand2",
        )
        btn.bind("<Button-1>", lambda _e: cmd())
        btn.bind("<Enter>", lambda _e: btn.config(bg=self.PANEL_HOVER))
        btn.bind("<Leave>", lambda _e: btn.config(bg=self.PANEL_ALT))
        return btn

    def _build_ui(self):
        main = tk.Frame(self, bg=self.BG)
        main.pack(fill="both", expand=True, padx=self.px(30), pady=self.px(20))

        header = tk.Frame(main, bg=self.BG)
        header.pack(fill="x", pady=(0, self.px(18)))

        logo_area = tk.Frame(header, bg=self.BG)
        logo_area.pack(side="left")

        logo = tk.Label(
            logo_area,
            text="C",
            font=("Segoe UI", self.px(22), "bold"),
            fg=self.BG,
            bg=self.CYAN,
            width=2,
            height=1,
        )
        logo.pack(side="left", padx=(0, self.px(12)))

        title_area = tk.Frame(logo_area, bg=self.BG)
        title_area.pack(side="left")
        self._make_label(title_area, "CAR OS", 19, self.WHITE, "bold", self.BG).pack(anchor="w")
        self._make_label(title_area, "DIAGNOSTICS & FUEL TELEMETRY", 8, self.MUTED, "normal", self.BG).pack(anchor="w")

        header_right = tk.Frame(header, bg=self.BG)
        header_right.pack(side="right")

        self._nav_button(header_right, "⌂ Home", lambda: self.controller.show_page("welcome")).pack(
            side="left", padx=self.px(4)
        )
        self._nav_button(header_right, "⛅ Weather", lambda: self.controller.show_page("weather")).pack(
            side="left", padx=self.px(4)
        )
        self._nav_button(header_right, "↻ New Stats", self.randomize_telemetry).pack(
            side="left", padx=(self.px(4), self.px(14))
        )

        self.driver_badge = self._make_label(
            header_right, "●  DRIVER READY", 10, self.GREEN, "bold", self.BG
        )
        self.driver_badge.pack(side="left", padx=self.px(12))

        self.time_label = self._make_label(header_right, "--:--", 19, self.WHITE, "bold", self.BG)
        self.time_label.pack(side="left", padx=self.px(10))

        self.date_label = self._make_label(header_right, "", 10, self.MUTED, "normal", self.BG)
        self.date_label.pack(side="left", padx=(self.px(6), 0))

        body = tk.Frame(main, bg=self.BG)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=11, uniform="dashboard")
        body.grid_columnconfigure(1, weight=10, uniform="dashboard")
        body.grid_columnconfigure(2, weight=10, uniform="dashboard")
        body.grid_rowconfigure(0, weight=1)

        # LEFT PANEL - SPEEDOMETER & DRIVING
        left = self._make_card(body, 22)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, self.px(12)))
        self._card_heading(left, "DRIVING", "LIVE DATA")

        speed_area = tk.Frame(left, bg=self.PANEL)
        speed_area.pack(expand=True, fill="both")

        self.speed_val_lbl = self._make_label(speed_area, str(self.vehicle["speed"]), 82, self.WHITE, "bold")
        self.speed_val_lbl.pack(pady=(self.px(16), 0))
        self._make_label(speed_area, "MPH", 13, self.MUTED, "bold").pack()

        gear_area = tk.Frame(speed_area, bg=self.PANEL)
        gear_area.pack(pady=self.px(22))
        self._make_label(gear_area, "GEAR", 10, self.MUTED, "bold").pack(side="left", padx=self.px(10))
        self.gear_val_lbl = self._make_label(gear_area, self.vehicle["gear"], 27, self.CYAN, "bold")
        self.gear_val_lbl.pack(side="left", padx=self.px(10))

        tk.Frame(left, height=1, bg=self.BORDER).pack(fill="x", pady=self.px(10))

        rpm_header = tk.Frame(left, bg=self.PANEL)
        rpm_header.pack(fill="x")
        self._make_label(rpm_header, "ENGINE RPM", 10, self.MUTED, "bold").pack(side="left")
        self.rpm_val_lbl = self._make_label(rpm_header, f'{self.vehicle["rpm"]:,} RPM', 11, self.WHITE, "bold")
        self.rpm_val_lbl.pack(side="right")

        self.rpm_canvas = tk.Canvas(left, height=self.px(12), bg=self.PANEL, highlightthickness=0)
        self.rpm_canvas.pack(fill="x", pady=(self.px(10), self.px(16)))
        self.rpm_canvas.bind(
            "<Configure>",
            lambda _e: self._draw_bar(self.rpm_canvas, min(self.vehicle["rpm"] / 7000 * 100, 100), self.CYAN),
        )

        mode_area = tk.Frame(left, bg=self.PANEL_ALT, padx=self.px(15), pady=self.px(12))
        mode_area.pack(fill="x")

        mode_top = tk.Frame(mode_area, bg=self.PANEL_ALT)
        mode_top.pack(fill="x")
        self._make_label(mode_top, "DRIVE MODE", 9, self.MUTED, "bold", self.PANEL_ALT).pack(side="left")
        self.mode_val_lbl = self._make_label(
            mode_top, self.vehicle["drive_mode"], 13, self.GREEN, "bold", self.PANEL_ALT
        )
        self.mode_val_lbl.pack(side="right")

        pills_row = tk.Frame(mode_area, bg=self.PANEL_ALT)
        pills_row.pack(fill="x", pady=(self.px(8), 0))
        self.mode_pills = {}
        for idx, m_name in enumerate(self.DRIVE_MODES):
            pills_row.grid_columnconfigure(idx, weight=1, uniform="dmode")
            active = m_name == self.vehicle["drive_mode"]
            pill = tk.Label(
                pills_row,
                text=m_name,
                font=("Segoe UI", self.px(8), "bold"),
                bg=self._mode_color(m_name) if active else self.PANEL,
                fg="#050709" if active else self.MUTED,
                pady=self.px(5),
                cursor="hand2",
            )
            pill.grid(row=0, column=idx, sticky="ew", padx=2)
            pill.bind("<Button-1>", lambda _e, m=m_name: self.set_drive_mode(m))
            self.mode_pills[m_name] = pill

        # CENTER PANEL - FUEL LEVEL & DIAGNOSTICS INFO
        center = tk.Frame(body, bg=self.BG)
        center.grid(row=0, column=1, sticky="nsew", padx=self.px(6))

        fuel_card = self._make_card(center, 20)
        fuel_card.pack(fill="x", pady=(0, self.px(12)))

        fuel_head = tk.Frame(fuel_card, bg=self.PANEL)
        fuel_head.pack(fill="x", pady=(0, self.px(10)))
        self._make_label(fuel_head, "FUEL LEVEL", 12, self.MUTED, "bold").pack(side="left")
        self.refuel_btn = tk.Label(
            fuel_head,
            text="⛽ Refuel",
            font=("Segoe UI", self.px(9), "bold"),
            fg=self.WHITE,
            bg=self.PANEL_ALT,
            padx=self.px(10),
            pady=self.px(3),
            cursor="hand2",
        )
        self.refuel_btn.pack(side="right")
        self.refuel_btn.bind("<Button-1>", lambda _e: self.refuel_tank_animated())
        self.refuel_btn.bind("<Enter>", lambda _e: self.refuel_btn.config(bg=self.PANEL_HOVER))
        self.refuel_btn.bind("<Leave>", lambda _e: self.refuel_btn.config(bg=self.PANEL_ALT))

        fuel_info = tk.Frame(fuel_card, bg=self.PANEL)
        fuel_info.pack(fill="x")
        self.fuel_val_lbl = self._make_label(fuel_info, f'{self.vehicle["fuel"]}%', 38, self.GREEN, "bold")
        self.fuel_val_lbl.pack(side="left")
        self.fuel_status_lbl = self._make_label(fuel_info, "REMAINING", 9, self.MUTED, "bold")
        self.fuel_status_lbl.pack(side="right", pady=self.px(15))

        self.fuel_canvas = tk.Canvas(fuel_card, height=self.px(13), bg=self.PANEL, highlightthickness=0)
        self.fuel_canvas.pack(fill="x", pady=self.px(12))
        self.fuel_canvas.bind(
            "<Configure>",
            lambda _e: self._draw_bar(self.fuel_canvas, self.vehicle["fuel"], self._fuel_color(self.vehicle["fuel"])),
        )

        fuel_details = tk.Frame(fuel_card, bg=self.PANEL)
        fuel_details.pack(fill="x")
        self._make_label(fuel_details, "ESTIMATED RANGE", 9, self.MUTED, "bold").pack(side="left")
        self.range_val_lbl = self._make_label(fuel_details, f'{self.vehicle["range"]} MI', 14, self.WHITE, "bold")
        self.range_val_lbl.pack(side="right")

        info_card = self._make_card(center, 20)
        info_card.pack(fill="both", expand=True)

        info_head = tk.Frame(info_card, bg=self.PANEL)
        info_head.pack(fill="x", pady=(0, self.px(12)))
        self._make_label(info_head, "SYSTEM DIAGNOSTICS", 12, self.MUTED, "bold").pack(side="left")
        reset_trip_btn = tk.Label(
            info_head,
            text="Reset Trip A",
            font=("Segoe UI", self.px(9), "bold"),
            fg=self.CYAN,
            bg=self.PANEL_ALT,
            padx=self.px(10),
            pady=self.px(3),
            cursor="hand2",
        )
        reset_trip_btn.pack(side="right")
        reset_trip_btn.bind("<Button-1>", lambda _e: self.reset_trip_a())
        reset_trip_btn.bind("<Enter>", lambda _e: reset_trip_btn.config(bg=self.PANEL_HOVER))
        reset_trip_btn.bind("<Leave>", lambda _e: reset_trip_btn.config(bg=self.PANEL_ALT))

        stats_grid = tk.Frame(info_card, bg=self.PANEL)
        stats_grid.pack(fill="both", expand=True)
        stats_grid.grid_columnconfigure(0, weight=1)
        stats_grid.grid_columnconfigure(1, weight=1)

        self.stat_value_labels = {}
        stats = [
            ("ENGINE TEMP", self.vehicle["engine_temp"], "°F", self.ORANGE),
            ("BATTERY", self.vehicle["battery"], "V", self.GREEN),
            ("ODOMETER", f'{self.vehicle["odometer"]:,}', "MI", self.WHITE),
            ("TRIP A", self.vehicle["trip"], "MI", self.WHITE),
        ]
        for i, (title, value, unit, color) in enumerate(stats):
            stat_box, val_lbl = self._create_stat(stats_grid, title, value, unit, color)
            stat_box.grid(row=i // 2, column=i % 2, sticky="nsew", padx=self.px(5), pady=self.px(5))
            self.stat_value_labels[title] = val_lbl

        # RIGHT PANEL - TIRE PRESSURE & CLIMATE
        right = tk.Frame(body, bg=self.BG)
        right.grid(row=0, column=2, sticky="nsew", padx=(self.px(12), 0))

        tire_card = self._make_card(right, 20)
        tire_card.pack(fill="x", pady=(0, self.px(12)))
        self._card_heading(tire_card, "TIRE PRESSURE", "PSI")

        tire_grid = tk.Frame(tire_card, bg=self.PANEL)
        tire_grid.pack(fill="x")
        self.tire_value_labels = {}
        for row, positions in enumerate([("FL", "FR"), ("RL", "RR")]):
            for col, position in enumerate(positions):
                pressure = self.vehicle["tires"][position]
                tire_box = tk.Frame(tire_grid, bg=self.PANEL_ALT, padx=self.px(12), pady=self.px(13))
                tire_box.grid(row=row, column=col, sticky="nsew", padx=self.px(4), pady=self.px(4))
                self._make_label(tire_box, position, 10, self.MUTED, "bold", self.PANEL_ALT).pack()
                t_val = self._make_label(tire_box, str(pressure), 25, self.GREEN, "bold", self.PANEL_ALT)
                t_val.pack()
                self._make_label(tire_box, "PSI", 8, self.MUTED, "normal", self.PANEL_ALT).pack()
                self.tire_value_labels[position] = t_val

        tire_grid.grid_columnconfigure(0, weight=1)
        tire_grid.grid_columnconfigure(1, weight=1)

        climate_card = self._make_card(right, 20)
        climate_card.pack(fill="both", expand=True)
        self._card_heading(climate_card, "CLIMATE CONTROL", "DUAL-ZONE")

        temp_ctrl_row = tk.Frame(climate_card, bg=self.PANEL)
        temp_ctrl_row.pack(fill="x")

        temp_left = tk.Frame(temp_ctrl_row, bg=self.PANEL)
        temp_left.pack(side="left")
        self._make_label(temp_left, "CABIN TARGET", 9, self.MUTED, "bold").pack(anchor="w")
        self.cabin_temp_lbl = self._make_label(temp_left, f'{self.vehicle["cabin_temp"]}°F', 34, self.CYAN, "bold")
        self.cabin_temp_lbl.pack(anchor="w", pady=(self.px(2), 0))

        stepper_box = tk.Frame(temp_ctrl_row, bg=self.PANEL)
        stepper_box.pack(side="right", pady=(self.px(8), 0))

        minus_btn = tk.Label(
            stepper_box,
            text="−",
            font=("Segoe UI", self.px(16), "bold"),
            fg="#63b3ff",
            bg=self.PANEL_ALT,
            width=3,
            pady=self.px(4),
            cursor="hand2",
        )
        minus_btn.pack(side="left", padx=(0, self.px(6)))
        minus_btn.bind("<Button-1>", lambda _e: self.adjust_cabin_temp(-1))
        minus_btn.bind("<Enter>", lambda _e: minus_btn.config(bg=self.PANEL_HOVER))
        minus_btn.bind("<Leave>", lambda _e: minus_btn.config(bg=self.PANEL_ALT))

        plus_btn = tk.Label(
            stepper_box,
            text="+",
            font=("Segoe UI", self.px(16), "bold"),
            fg=self.ORANGE,
            bg=self.PANEL_ALT,
            width=3,
            pady=self.px(4),
            cursor="hand2",
        )
        plus_btn.pack(side="left")
        plus_btn.bind("<Button-1>", lambda _e: self.adjust_cabin_temp(1))
        plus_btn.bind("<Enter>", lambda _e: plus_btn.config(bg=self.PANEL_HOVER))
        plus_btn.bind("<Leave>", lambda _e: plus_btn.config(bg=self.PANEL_ALT))

        fan_row = tk.Frame(climate_card, bg=self.PANEL_ALT, padx=self.px(10), pady=self.px(7))
        fan_row.pack(fill="x", pady=(self.px(8), self.px(8)))

        self.fan_canvas = tk.Canvas(fan_row, height=self.px(32), bg=self.PANEL_ALT, highlightthickness=0)
        self.fan_canvas.pack(side="left", fill="x", expand=True)

        fan_ctrl = tk.Frame(fan_row, bg=self.PANEL_ALT, cursor="hand2")
        fan_ctrl.pack(side="right", padx=(self.px(8), 0))
        self.fan_lbl = self._make_label(fan_ctrl, "FAN LVL 2", 8, self.CYAN, "bold", self.PANEL_ALT)
        self.fan_lbl.pack(anchor="e")

        bars_wrap = tk.Frame(fan_ctrl, bg=self.PANEL_ALT)
        bars_wrap.pack(anchor="e", pady=(3, 0))
        self.fan_bars = []
        for _ in range(4):
            b = tk.Frame(bars_wrap, width=self.px(11), height=self.px(5), bg=self.CYAN)
            b.pack(side="left", padx=1)
            self.fan_bars.append(b)

        for w in [fan_row, self.fan_canvas, fan_ctrl, self.fan_lbl, bars_wrap] + self.fan_bars:
            w.bind("<Button-1>", lambda _e: self.cycle_fan_speed())

        toggles_row = tk.Frame(climate_card, bg=self.PANEL)
        toggles_row.pack(fill="x", pady=(0, self.px(8)))
        for idx in range(3):
            toggles_row.grid_columnconfigure(idx, weight=1, uniform="climt")

        self.ac_btn = tk.Label(
            toggles_row,
            text="❄ A/C ON",
            font=("Segoe UI", self.px(8), "bold"),
            pady=self.px(6),
            cursor="hand2",
        )
        self.ac_btn.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.ac_btn.bind("<Button-1>", lambda _e: self.toggle_ac())

        self.recirc_btn = tk.Label(
            toggles_row,
            text="↻ FRESH AIR",
            font=("Segoe UI", self.px(8), "bold"),
            pady=self.px(6),
            cursor="hand2",
        )
        self.recirc_btn.grid(row=0, column=1, sticky="ew", padx=3)
        self.recirc_btn.bind("<Button-1>", lambda _e: self.toggle_recirc())

        self.seat_btn = tk.Label(
            toggles_row,
            text="♨ SEAT OFF",
            font=("Segoe UI", self.px(8), "bold"),
            pady=self.px(6),
            cursor="hand2",
        )
        self.seat_btn.grid(row=0, column=2, sticky="ew", padx=(3, 0))
        self.seat_btn.bind("<Button-1>", lambda _e: self.cycle_seat_heat())

        self._refresh_climate_controls_ui()

        tk.Frame(climate_card, height=1, bg=self.BORDER).pack(fill="x", pady=self.px(6))

        climate_bottom = tk.Frame(climate_card, bg=self.PANEL)
        climate_bottom.pack(fill="x")
        self.outside_source_lbl = self._make_label(climate_bottom, "OUTSIDE (AMBIENT SENSOR)", 9, self.MUTED, "bold")
        self.outside_source_lbl.pack(side="left")
        self.outside_temp_lbl = self._make_label(climate_bottom, f'{self.vehicle["outside_temp"]}°F', 13, self.WHITE, "bold")
        self.outside_temp_lbl.pack(side="right")

        footer = tk.Frame(main, bg=self.BG)
        footer.pack(fill="x", pady=(self.px(14), 0))
        self._make_label(footer, "CAR OS  /  DIAGNOSTICS & FUEL TELEMETRY", 9, self.MUTED, "bold", self.BG).pack(side="left")
        self._make_label(
            footer, "DEMO SYSTEM  •  DYNAMIC TELEMETRY SIMULATION", 9, self.MUTED, "normal", self.BG
        ).pack(side="right")

    def on_show(self):
        self.randomize_telemetry(update_widgets=True)
        if self.controller.user_name:
            self.driver_badge.config(text=f"●  {self.controller.user_name.upper()}")

    def update_clock(self, now):
        self.time_label.config(text=now.strftime("%I:%M %p").lstrip("0"))
        self.date_label.config(text=now.strftime("%A, %B %d, %Y"))