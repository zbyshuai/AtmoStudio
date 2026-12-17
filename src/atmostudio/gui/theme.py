# -*- coding: utf-8 -*-
"""Modern visual theme, high-contrast palette, DPI helper, and reusable UI widgets for AtmoStudio."""

from __future__ import annotations

import ctypes
import tkinter as tk
from tkinter import ttk

# High-contrast Switch-inspired Studio Palette
PALETTE = {
    "sidebar_bg": "#0F172A",       # Deep Slate 900
    "sidebar_hover": "#1E293B",    # Slate 800
    "sidebar_active": "#1D4ED8",   # Vibrant Royal/Switch Blue
    "sidebar_text": "#E2E8F0",     # Slate 200 (bright & crisp on dark)
    "sidebar_muted": "#94A3B8",    # Slate 400 (clear secondary text on dark)
    "canvas_bg": "#F1F5F9",        # Crisp Slate 100
    "card_bg": "#FFFFFF",          # Pure White
    "card_border": "#E2E8F0",      # Slate 200
    "text_primary": "#0F172A",     # Slate 900
    "text_secondary": "#334155",   # Slate 700 (strong contrast on white)
    "text_muted": "#64748B",       # Slate 500 (readable muted text on white)
    "accent_blue": "#0EA5E9",      # Switch Neon Blue
    "accent_blue_hover": "#0284C7",
    "accent_red": "#EF4444",       # Switch Coral Red
    "success_bg": "#ECFDF5",
    "success_fg": "#047857",
    "warn_bg": "#FFFBEB",
    "warn_fg": "#B45309",
    "badge_bg": "#EFF6FF",
    "badge_fg": "#1D4ED8",
    "console_bg": "#0B1120",
    "console_fg": "#E2E8F0",
    "input_bg": "#F8FAFC",
}

FONT_FAMILY = "Microsoft YaHei UI"
FONT_MONO = "Consolas"


def enable_windows_dpi_awareness() -> None:
    """Enable crisp High-DPI rendering on Windows 10/11."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def center_window(win: tk.Tk, width: int, height: int) -> None:
    """Resize and center a Tkinter window on the primary screen."""
    win.update_idletasks()
    screen_w = win.winfo_screenwidth()
    screen_h = win.winfo_screenheight()
    x = max(0, (screen_w - width) // 2)
    y = max(0, (screen_h - height) // 2 - 20)
    win.geometry(f"{width}x{height}+{x}+{y}")


def configure_ttk_styles(root: tk.Tk) -> None:
    """Configure clean ttk styles harmonized with PALETTE."""
    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure(".", font=(FONT_FAMILY, 9), background=PALETTE["card_bg"], foreground=PALETTE["text_primary"])
    style.configure("Canvas.TFrame", background=PALETTE["canvas_bg"])
    style.configure("Card.TFrame", background=PALETTE["card_bg"])

    style.configure(
        "Modern.TEntry",
        fieldbackground=PALETTE["input_bg"],
        bordercolor=PALETTE["card_border"],
        lightcolor=PALETTE["accent_blue"],
        darkcolor=PALETTE["card_border"],
        padding=(8, 5),
    )
    style.configure(
        "Modern.TCombobox",
        fieldbackground=PALETTE["input_bg"],
        background=PALETTE["card_bg"],
        bordercolor=PALETTE["card_border"],
        arrowcolor=PALETTE["text_secondary"],
        padding=(8, 5),
    )
    style.configure(
        "Modern.Horizontal.TProgressbar",
        troughcolor="#E2E8F0",
        background=PALETTE["accent_blue"],
        bordercolor="#E2E8F0",
        lightcolor=PALETTE["accent_blue"],
        darkcolor=PALETTE["accent_blue"],
        thickness=6,
    )


class Card(tk.Frame):
    """Elevated white card container with a crisp 1px border and optional header title."""

    def __init__(self, parent: tk.Widget, title: str = "", subtitle: str = "", padx: int = 16, pady: int = 14) -> None:
        super().__init__(
            parent,
            bg=PALETTE["card_bg"],
            highlightbackground=PALETTE["card_border"],
            highlightthickness=1,
            bd=0,
        )
        self.body = tk.Frame(self, bg=PALETTE["card_bg"])
        self.body.pack(fill=tk.BOTH, expand=True, padx=padx, pady=pady)

        if title:
            hdr = tk.Frame(self.body, bg=PALETTE["card_bg"])
            hdr.pack(fill=tk.X, pady=(0, 10))
            tk.Label(
                hdr,
                text=title,
                font=(FONT_FAMILY, 10, "bold"),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_primary"],
            ).pack(side=tk.LEFT)
            if subtitle:
                tk.Label(
                    hdr,
                    text=subtitle,
                    font=(FONT_FAMILY, 8),
                    bg=PALETTE["card_bg"],
                    fg=PALETTE["text_muted"],
                ).pack(side=tk.RIGHT)


class FlatButton(tk.Button):
    """Clean modern flat button with hover state."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        command=None,
        variant: str = "secondary",
        padx: int = 14,
        pady: int = 6,
    ) -> None:
        if variant == "primary":
            bg = PALETTE["accent_blue"]
            hover_bg = PALETTE["accent_blue_hover"]
            fg = "#FFFFFF"
            font = (FONT_FAMILY, 9, "bold")
            border = PALETTE["accent_blue"]
        elif variant == "dark":
            bg = "#1E293B"
            hover_bg = "#334155"
            fg = "#FFFFFF"
            font = (FONT_FAMILY, 9)
            border = "#334155"
        elif variant == "danger":
            bg = "#FEF2F2"
            hover_bg = "#FEE2E2"
            fg = "#B91C1C"
            font = (FONT_FAMILY, 8)
            border = "#FECACA"
        else:
            bg = "#F8FAFC"
            hover_bg = "#E2E8F0"
            fg = PALETTE["text_primary"]
            font = (FONT_FAMILY, 9)
            border = PALETTE["card_border"]

        self._default_bg = bg
        self._hover_bg = hover_bg

        super().__init__(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover_bg,
            activeforeground=fg,
            disabledforeground="#94A3B8",
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=border,
            cursor="hand2",
            font=font,
            padx=padx,
            pady=pady,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_enter(self, _event: tk.Event) -> None:
        if str(self["state"]) != tk.DISABLED:
            self.configure(bg=self._hover_bg)

    def _on_leave(self, _event: tk.Event) -> None:
        self.configure(bg=self._default_bg)


class ModernCheckbutton(tk.Frame):
    """Custom modern checkbox drawing a crisp '✓' checkmark instead of clam's '×'."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str = "",
        variable: tk.BooleanVar | None = None,
        command=None,
        bg: str | None = None,
    ) -> None:
        bg_color = bg or PALETTE["card_bg"]
        super().__init__(parent, bg=bg_color, cursor="hand2")
        self.var = variable or tk.BooleanVar(value=False)
        self._command = command
        self._bg = bg_color

        self.canvas = tk.Canvas(
            self,
            width=18,
            height=18,
            bg=bg_color,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.canvas.pack(side=tk.LEFT, pady=1)

        self.label: tk.Label | None = None
        if text:
            self.label = tk.Label(
                self,
                text=text,
                font=(FONT_FAMILY, 9),
                bg=bg_color,
                fg=PALETTE["text_primary"],
                cursor="hand2",
            )
            self.label.pack(side=tk.LEFT, padx=(7, 0))

        self._trace_id = self.var.trace_add("write", lambda *_args: self._redraw())
        self.bind("<Destroy>", self._on_destroy)
        for widget in (self, self.canvas, *([self.label] if self.label else [])):
            widget.bind("<Button-1>", self._toggle)

        self._redraw()

    def _on_destroy(self, _event: tk.Event) -> None:
        try:
            self.var.trace_remove("write", self._trace_id)
        except Exception:
            pass

    def _toggle(self, _event: tk.Event) -> None:
        self.var.set(not self.var.get())
        if self._command:
            self._command()

    def _redraw(self) -> None:
        self.canvas.delete("all")
        checked = bool(self.var.get())
        if checked:
            self.canvas.create_rectangle(
                1, 1, 16, 16,
                fill=PALETTE["accent_blue"],
                outline=PALETTE["accent_blue"],
                width=1.5,
            )
            # Crisp white checkmark (✓)
            self.canvas.create_line(
                4.5, 9.0, 7.5, 12.2, 13.5, 5.2,
                fill="#FFFFFF",
                width=2.0,
                capstyle=tk.ROUND,
                joinstyle=tk.ROUND,
            )
        else:
            self.canvas.create_rectangle(
                1, 1, 16, 16,
                fill="#FFFFFF",
                outline="#CBD5E1",
                width=1.5,
            )
