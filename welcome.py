"""
Welcome / Home Hub Screen for CarOS.
"""

import random
import tkinter as tk
from tkinter import font as tkfont
from datetime import datetime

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


class WelcomePage(tk.Frame):
    """
    Initial landing view. Prompts the user for their name, runs a smooth
    fade-out/fade-in transition with randomized personalized welcome messages,
    and reveals navigation buttons to launch the Weather or Diagnostics views.
    """

    def __init__(self, parent, controller):
        super().__init__(parent, bg="#0a0a0a")
        self.controller = controller

        self.bg = "#0a0a0a"
        self.accent_color = "#c9a227"
        self.accent_hover = "#d4b03a"
        self.text_primary = "#e8e6e3"
        self.text_secondary = "#8a8a8a"
        self.error_color = "#b04a3a"
        self.card_bg = "#141414"
        self.card_hover = "#1e1e1e"

        self.time_font = tkfont.Font(family="SF Mono", size=60)
        self.welcome_font = tkfont.Font(family="Helvetica Neue", size=18)

        self._submitted = False
        self._animating = False
        self._pending_name = ""
        self._last_msg_idx = -1

        self._setup_ui()

    @staticmethod
    def _lerp_color(c1, c2, t):
        r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
        r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
        return "#%02x%02x%02x" % (
            int(r1 + (r2 - r1) * t),
            int(g1 + (g2 - g1) * t),
            int(b1 + (b2 - b1) * t),
        )

    def _pick_welcome_message(self, name):
        """Choose a random personalized welcome greeting (including time-of-day flair)."""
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
        main_frame = tk.Frame(
            self, bg=self.bg, highlightbackground="#2a2a2a", highlightthickness=1
        )
        main_frame.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        # Top Bar
        top_bar = tk.Frame(main_frame, bg=self.bg, height=60)
        top_bar.pack(fill=tk.X, padx=40, pady=(25, 0))
        top_bar.pack_propagate(False)

        tk.Label(
            top_bar,
            text="I n f o  T e c h  C e n t e r",
            font=("Helvetica Neue", 12),
            bg=self.bg,
            fg=self.text_secondary,
        ).pack(side=tk.LEFT)

        status_frame = tk.Frame(top_bar, bg=self.bg)
        status_frame.pack(side=tk.RIGHT)
        tk.Label(
            status_frame, text="\u25cf", font=("Helvetica", 10), bg=self.bg, fg=self.accent_color
        ).pack(side=tk.LEFT, padx=(0, 5))
        tk.Label(
            status_frame,
            text="SYSTEM ACTIVE",
            font=("Helvetica Neue", 10),
            bg=self.bg,
            fg=self.text_secondary,
        ).pack(side=tk.LEFT)

        # Center Content Area
        self.center_frame = tk.Frame(main_frame, bg=self.bg)
        self.center_frame.pack(expand=True, fill=tk.BOTH, padx=60)

        self.time_label = tk.Label(
            self.center_frame, text="", font=self.time_font, bg=self.bg, fg=self.text_primary
        )
        self.time_label.pack(pady=(35, 8))

        self.date_label = tk.Label(
            self.center_frame,
            text="",
            font=("Helvetica Neue", 15),
            bg=self.bg,
            fg=self.text_secondary,
        )
        self.date_label.pack(pady=(0, 20))

        divider = tk.Frame(self.center_frame, bg="#2a2a2a", height=1)
        divider.pack(fill=tk.X, pady=20)

        # Name Input Section
        self.input_frame = tk.Frame(self.center_frame, bg=self.bg)
        self.input_frame.pack()

        self.identify_label = tk.Label(
            self.input_frame,
            text="IDENTIFY YOURSELF",
            font=("Helvetica Neue", 11),
            bg=self.bg,
            fg=self.text_secondary,
        )
        self.identify_label.pack(pady=(0, 16))

        self.entry_container = tk.Frame(
            self.input_frame, bg=self.bg, highlightbackground="#333333", highlightthickness=1
        )
        self.entry_container.pack(pady=8)

        self.name_entry = tk.Entry(
            self.entry_container,
            font=("Helvetica Neue", 16),
            bg="#1a1a1a",
            fg=self.text_primary,
            disabledforeground=self.text_primary,
            insertbackground=self.accent_color,
            relief=tk.FLAT,
            width=30,
            justify=tk.CENTER,
        )
        self.name_entry.pack(padx=20, pady=14)
        self.name_entry.bind("<Return>", lambda e: self.show_welcome())
        self.name_entry.bind("<FocusIn>", self.on_entry_focus_in)
        self.name_entry.bind("<FocusOut>", self.on_entry_focus_out)

        self.submit_btn = tk.Label(
            self.input_frame,
            text="ENTER",
            font=("Helvetica Neue", 12, "bold"),
            bg=self.accent_color,
            fg=self.bg,
            padx=42,
            pady=12,
            cursor="hand2",
        )
        self.submit_btn.pack(pady=(24, 0))
        self.submit_btn.bind("<Button-1>", lambda e: self.show_welcome())
        self.submit_btn.bind("<Enter>", self.on_btn_hover)
        self.submit_btn.bind("<Leave>", self.on_btn_leave)

        # Welcome Greeting Label + Shuffle Greeting Pill
        self.welcome_label = tk.Label(
            self.center_frame,
            text="",
            font=self.welcome_font,
            bg=self.bg,
            fg=self.bg,
            wraplength=900,
            justify=tk.CENTER,
        )
        self.welcome_label.pack(pady=(22, 0))

        self.shuffle_lbl = tk.Label(
            self.center_frame,
            text="↻ New Greeting",
            font=("Helvetica Neue", 9, "bold"),
            bg="#161616",
            fg=self.text_secondary,
            padx=12,
            pady=4,
            cursor="hand2",
        )
        self.shuffle_lbl.bind("<Button-1>", lambda _e: self.cycle_greeting())
        self.shuffle_lbl.bind("<Enter>", lambda _e: self.shuffle_lbl.config(fg=self.accent_color, bg="#1f1f1f"))
        self.shuffle_lbl.bind("<Leave>", lambda _e: self.shuffle_lbl.config(fg=self.text_secondary, bg="#161616"))

        # Navigation Buttons Container (revealed after welcome greeting fades in)
        self.nav_buttons_frame = tk.Frame(self.center_frame, bg=self.bg)

        self._build_nav_card(
            self.nav_buttons_frame,
            icon="⛅",
            title="WEATHER TELEMETRY",
            subtitle="Live NWS Forecast & Road Conditions",
            accent="#3b9eff",
            command=lambda: self.controller.show_page("weather"),
        ).pack(side=tk.LEFT, padx=16)

        self._build_nav_card(
            self.nav_buttons_frame,
            icon="⛽",
            title="FUEL & DIAGNOSTICS",
            subtitle="Fuel Range, Speedometer, Tires & Diagnostics",
            accent="#35D6C2",
            command=lambda: self.controller.show_page("diagnostics"),
        ).pack(side=tk.LEFT, padx=16)

        # Bottom Bar
        bottom_bar = tk.Frame(main_frame, bg=self.bg, height=40)
        bottom_bar.pack(fill=tk.X, side=tk.BOTTOM, padx=40, pady=(0, 18))
        bottom_bar.pack_propagate(False)
        tk.Label(
            bottom_bar,
            text="LOCAL TIME  •  PRESS ESC TO EXIT FULLSCREEN",
            font=("Helvetica Neue", 9),
            bg=self.bg,
            fg="#4a4a4a",
        ).pack(side=tk.LEFT)
        tk.Label(
            bottom_bar,
            text="CAR OS UNIFIED v3.0",
            font=("Helvetica Neue", 9),
            bg=self.bg,
            fg="#4a4a4a",
        ).pack(side=tk.RIGHT)

        self.name_entry.focus_set()

    def _build_nav_card(self, parent, icon, title, subtitle, accent, command):
        """Create an interactive automotive module launcher button."""
        card = tk.Frame(
            parent,
            bg=self.card_bg,
            highlightbackground="#2f2f2f",
            highlightthickness=1,
            padx=28,
            pady=22,
            cursor="hand2",
        )

        icon_lbl = tk.Label(card, text=icon, font=("Segoe UI", 26), bg=self.card_bg, fg=accent, cursor="hand2")
        icon_lbl.pack(pady=(0, 8))

        title_lbl = tk.Label(
            card, text=title, font=("Helvetica Neue", 13, "bold"), bg=self.card_bg, fg=self.text_primary, cursor="hand2"
        )
        title_lbl.pack()

        sub_lbl = tk.Label(
            card, text=subtitle, font=("Helvetica Neue", 10), bg=self.card_bg, fg=self.text_secondary, cursor="hand2"
        )
        sub_lbl.pack(pady=(4, 14))

        open_lbl = tk.Label(
            card,
            text="OPEN MODULE  →",
            font=("Helvetica Neue", 10, "bold"),
            bg=accent,
            fg="#080a0e",
            padx=16,
            pady=6,
            cursor="hand2",
        )
        open_lbl.pack()

        widgets = [card, icon_lbl, title_lbl, sub_lbl, open_lbl]

        def on_enter(_e):
            card.config(bg=self.card_hover, highlightbackground=accent)
            for w in (icon_lbl, title_lbl, sub_lbl):
                w.config(bg=self.card_hover)

        def on_leave(_e):
            card.config(bg=self.card_bg, highlightbackground="#2f2f2f")
            for w in (icon_lbl, title_lbl, sub_lbl):
                w.config(bg=self.card_bg)

        for w in widgets:
            w.bind("<Button-1>", lambda _e: command())
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", on_leave)

        return card

    def on_show(self):
        if self._submitted and not self._animating and self._pending_name:
            self.cycle_greeting()

    def cycle_greeting(self):
        if self._pending_name:
            self.welcome_label.config(text=self._pick_welcome_message(self._pending_name))

    def update_clock(self, now):
        self.time_label.config(text=now.strftime("%I:%M:%S %p"))
        self.date_label.config(text=now.strftime("%A, %B %d").upper())

    def on_entry_focus_in(self, _event):
        if not self._submitted:
            self.entry_container.config(highlightbackground=self.accent_color)

    def on_entry_focus_out(self, _event):
        if not self._submitted:
            self.entry_container.config(highlightbackground="#333333")

    def on_btn_hover(self, _event):
        if not self._submitted and not self._animating:
            self.submit_btn.config(bg=self.accent_hover)

    def on_btn_leave(self, _event):
        if not self._submitted and not self._animating:
            self.submit_btn.config(bg=self.accent_color)

    def show_welcome(self):
        if self._submitted or self._animating:
            return

        name = self.name_entry.get().strip()
        if not name:
            self.welcome_label.config(text="NAME REQUIRED", fg=self.error_color)
            self.after(1500, self._clear_error)
            return

        self._submitted = True
        self._animating = True
        self._pending_name = name
        self.controller.set_user_name(name)

        self.name_entry.config(state="disabled")
        for seq in ("<Button-1>", "<Enter>", "<Leave>"):
            self.submit_btn.unbind(seq)

        self._fade_out_step(0)

    def _clear_error(self):
        if not self._submitted:
            self.welcome_label.config(text="", fg=self.bg)

    def _fade_out_step(self, i, steps=20):
        t = i / steps
        fade = lambda c: self._lerp_color(c, self.bg, t)

        self.name_entry.config(
            fg=fade(self.text_primary),
            disabledforeground=fade(self.text_primary),
            insertbackground=fade(self.accent_color),
        )
        self.entry_container.config(highlightbackground=fade("#333333"))
        self.identify_label.config(fg=fade(self.text_secondary))
        self.submit_btn.config(bg=fade(self.accent_color), fg=fade(self.bg))

        if i < steps:
            self.after(18, lambda: self._fade_out_step(i + 1, steps))
        else:
            self._collapse_input()

    def _collapse_input(self):
        self.input_frame.pack_forget()
        self.welcome_label.config(text=self._pick_welcome_message(self._pending_name))
        self._fade_in_step(0)

    def _fade_in_step(self, i, steps=24):
        t = i / steps
        self.welcome_label.config(fg=self._lerp_color(self.bg, self.accent_color, t))
        self.welcome_font.config(size=int(18 + 7 * t))

        if i < steps:
            self.after(20, lambda: self._fade_in_step(i + 1, steps))
        else:
            self._animating = False
            self.shuffle_lbl.pack(pady=(8, 0))
            self.nav_buttons_frame.pack(pady=(24, 0))