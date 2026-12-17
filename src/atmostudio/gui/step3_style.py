# -*- coding: utf-8 -*-
"""Wizard Step 3: Optional Custom Boot Menu Style (Icons, Text, Background, Bootlogo)."""

from __future__ import annotations

import os
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING, Optional

from PIL import Image, ImageTk

from atmostudio import APP_NAME
from atmostudio.app_config import RUNTIME_CUSTOM_BOOT_DIR, save_settings
from atmostudio.custom_assets import (
    convert_to_bootlogo,
    convert_to_hekate_background,
    convert_to_hekate_icon,
)
from atmostudio.gui.theme import FONT_FAMILY, PALETTE, Card, FlatButton, ModernCheckbutton

if TYPE_CHECKING:
    from atmostudio.gui.main_window import AtmoStudioApp


class Step3Style(tk.Frame):
    """Step 3: Optional custom Hekate icons, entry text, background, and bootlogo."""

    def __init__(self, parent: tk.Widget, app: AtmoStudioApp) -> None:
        super().__init__(parent, bg=PALETTE["canvas_bg"])
        self.app = app
        boot_cfg = self.app.settings.get("custom_boot", {})
        self.var_mix_boot = tk.BooleanVar(value=bool(boot_cfg.get("enabled", False)))
        self._thumb_refs: dict[str, Optional[ImageTk.PhotoImage]] = {}
        self._loading = True
        self._build_ui()
        self._refresh_previews()
        self._bind_auto_save()
        self._loading = False

    def _build_ui(self) -> None:
        boot_cfg = self.app.settings.get("custom_boot", {})

        # Top tip + master toggle
        tip = tk.Frame(self, bg=PALETTE["badge_bg"], padx=12, pady=8)
        tip.pack(fill=tk.X, pady=(0, 10))
        ModernCheckbutton(
            tip,
            text="打包时应用以下自定义启动风格与文案（不勾选则使用官方原版默认风格）",
            variable=self.var_mix_boot,
            bg=PALETTE["badge_bg"],
        ).pack(side=tk.LEFT)

        # Scrollable body
        wrap = tk.Frame(self, bg=PALETTE["canvas_bg"])
        wrap.pack(fill=tk.BOTH, expand=True)

        self._canvas = tk.Canvas(wrap, bg=PALETTE["canvas_bg"], highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(wrap, orient=tk.VERTICAL, command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.inner = tk.Frame(self._canvas, bg=PALETTE["canvas_bg"])
        self._win_id = self._canvas.create_window((0, 0), window=self.inner, anchor=tk.NW)
        self.inner.bind("<Configure>", lambda _e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>", lambda e: self._canvas.itemconfigure(self._win_id, width=e.width))
        self._canvas.bind_all("<MouseWheel>", self._on_mousewheel, add="+")

        # Card A: Boot Menu Descriptions
        txt_card = Card(self.inner, title="1. 启动菜单入口文案 (hekate_ipl.ini)", subtitle="自定义 Switch 开机选择菜单的文字")
        txt_card.pack(fill=tk.X, pady=(0, 10))

        grid = tk.Frame(txt_card.body, bg=PALETTE["card_bg"])
        grid.pack(fill=tk.X)
        grid.columnconfigure(1, weight=1)

        self.var_fusee_name = tk.StringVar(value=boot_cfg.get("entry_fusee_name", "Atmosphere CFW (fusee)"))
        self.var_emummc_name = tk.StringVar(value=boot_cfg.get("entry_emummc_name", "Atmosphere CFW (emuMMC FSS0)"))
        self.var_stock_name = tk.StringVar(value=boot_cfg.get("entry_stock_name", "Stock SysNAND"))
        self.var_bootwait = tk.StringVar(value=str(boot_cfg.get("bootwait", 3)))
        self.var_use_nosigchk = tk.BooleanVar(value=bool(boot_cfg.get("use_nosigchk", False)))

        fields = [
            ("真实破解系统入口文案", self.var_fusee_name),
            ("虚拟系统入口文案", self.var_emummc_name),
            ("正版系统入口文案", self.var_stock_name),
            ("等待秒数 (bootwait)", self.var_bootwait),
        ]
        for idx, (label, var) in enumerate(fields):
            tk.Label(
                grid,
                text=label,
                font=(FONT_FAMILY, 9),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_secondary"],
            ).grid(row=idx, column=0, sticky=tk.W, padx=(0, 12), pady=4)
            ttk.Entry(grid, textvariable=var, style="Modern.TEntry").grid(row=idx, column=1, sticky=tk.EW, pady=4)

        ModernCheckbutton(
            txt_card.body,
            text="写入 kip1patch=nosigchk（仅旧版静态 sigpatches 需要；使用 sys-patch 请勿勾选，否则开机报 nosigchk 错误）",
            variable=self.var_use_nosigchk,
        ).pack(anchor=tk.W, pady=(6, 0))

        # Card B: Boot Images & Thumbnails
        img_card = Card(
            self.inner,
            title="2. 启动图标、菜单背景与开机画面",
            subtitle="只要选择了图片即自动生效，点击“清除”则恢复官方默认",
        )
        img_card.pack(fill=tk.X, pady=(0, 6))

        self._preview_labels: dict[str, tuple[tk.Label, tk.Label]] = {}

        self._add_image_row(
            img_card.body,
            key="background.bmp",
            title="菜单背景图 (1280×720)",
            pick_cmd=self._pick_bg,
            thumb_size=(72, 40),
        )
        self._add_image_row(
            img_card.body,
            key="bootlogo.bmp",
            title="开机画面 Logo (自动旋转 720×1280)",
            pick_cmd=self._pick_logo,
            thumb_size=(72, 40),
        )
        self._add_image_row(
            img_card.body,
            key="icon_cfw.bmp",
            title="真实破解系统图标 (192×192)",
            pick_cmd=lambda: self._pick_icon("icon_cfw.bmp"),
            thumb_size=(40, 40),
        )
        self._add_image_row(
            img_card.body,
            key="icon_emummc.bmp",
            title="虚拟系统图标 (192×192)",
            pick_cmd=lambda: self._pick_icon("icon_emummc.bmp"),
            thumb_size=(40, 40),
        )
        self._add_image_row(
            img_card.body,
            key="icon_stock.bmp",
            title="正版系统图标 (192×192)",
            pick_cmd=lambda: self._pick_icon("icon_stock.bmp"),
            thumb_size=(40, 40),
        )

        # Wizard Navigation Bar
        nav_bar = tk.Frame(self, bg=PALETTE["canvas_bg"])
        nav_bar.pack(fill=tk.X, pady=(10, 0))
        FlatButton(nav_bar, text="← 上一步：自定义插件", command=lambda: self.app.go_step("step2"), padx=16, pady=8).pack(side=tk.LEFT)
        FlatButton(
            nav_bar,
            text="跳过 / 下一步：打包整合包 →",
            command=self._save_and_next,
            variant="primary",
            padx=20,
            pady=8,
        ).pack(side=tk.RIGHT)

    def _add_image_row(
        self,
        parent: tk.Widget,
        key: str,
        title: str,
        pick_cmd,
        thumb_size: tuple[int, int],
    ) -> None:
        row = tk.Frame(parent, bg="#F8FAFC", padx=10, pady=6)
        row.pack(fill=tk.X, pady=3)

        thumb_lbl = tk.Label(row, bg="#E2E8F0", width=thumb_size[0] // 8, height=2)
        thumb_lbl.pack(side=tk.LEFT, padx=(0, 12))

        mid = tk.Frame(row, bg="#F8FAFC")
        mid.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(mid, text=title, font=(FONT_FAMILY, 9, "bold"), bg="#F8FAFC", fg=PALETTE["text_primary"]).pack(anchor=tk.W)

        state_lbl = tk.Label(mid, text="未选择图片", font=(FONT_FAMILY, 8), bg="#F8FAFC", fg=PALETTE["text_muted"])
        state_lbl.pack(anchor=tk.W, pady=(2, 0))

        FlatButton(row, text="清除", variant="danger", padx=8, pady=3, command=lambda k=key: self._clear_image(k)).pack(
            side=tk.RIGHT, padx=(6, 0)
        )
        FlatButton(row, text="选择图片...", command=pick_cmd, padx=10, pady=3).pack(side=tk.RIGHT)
        self._preview_labels[key] = (thumb_lbl, state_lbl)

    def _on_mousewheel(self, event: tk.Event) -> None:
        if self.winfo_ismapped():
            self._canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _pick_bg(self) -> None:
        f = filedialog.askopenfilename(title="选择启动菜单背景图", filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.bmp")])
        if not f:
            return
        try:
            convert_to_hekate_background(f)
            self.var_mix_boot.set(True)
            self._refresh_previews()
            self._persist_boot_config()
            self.app.log("已转换自定义菜单背景图 (1280×720 BMP)。")
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"图片转换失败:\n{exc}")

    def _pick_logo(self) -> None:
        f = filedialog.askopenfilename(title="选择开机画面图片", filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.bmp")])
        if not f:
            return
        try:
            convert_to_bootlogo(f)
            self.var_mix_boot.set(True)
            self._refresh_previews()
            self._persist_boot_config()
            self.app.log("已转换自定义开机画面 (720×1280 旋转 BMP)。")
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"图片转换失败:\n{exc}")

    def _pick_icon(self, filename: str) -> None:
        f = filedialog.askopenfilename(title="选择入口图标", filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.bmp")])
        if not f:
            return
        try:
            convert_to_hekate_icon(f, RUNTIME_CUSTOM_BOOT_DIR / filename)
            self.var_mix_boot.set(True)
            self._refresh_previews()
            self._persist_boot_config()
            self.app.log(f"已转换自定义图标: {filename} (192×192 BMP)。")
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"图片转换失败:\n{exc}")

    def _clear_image(self, filename: str) -> None:
        p = RUNTIME_CUSTOM_BOOT_DIR / filename
        p.unlink(missing_ok=True)
        self._refresh_previews()
        self._persist_boot_config()

    def _bind_auto_save(self) -> None:
        for var in (
            self.var_mix_boot,
            self.var_fusee_name,
            self.var_emummc_name,
            self.var_stock_name,
            self.var_bootwait,
            self.var_use_nosigchk,
        ):
            var.trace_add("write", lambda *_a: self._persist_boot_config())

    def _persist_boot_config(self) -> None:
        if getattr(self, "_loading", False):
            return
        self.app.settings["custom_boot"] = self.get_boot_config()
        save_settings(self.app.settings)
    def _refresh_previews(self) -> None:
        for key, (thumb_lbl, state_lbl) in self._preview_labels.items():
            p = RUNTIME_CUSTOM_BOOT_DIR / key
            if p.is_file():
                try:
                    with Image.open(p) as im:
                        if key == "bootlogo.bmp":
                            im = im.rotate(-90, expand=True)
                        size = (72, 40) if key in ("background.bmp", "bootlogo.bmp") else (40, 40)
                        thumb = im.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
                        photo = ImageTk.PhotoImage(thumb)
                    self._thumb_refs[key] = photo
                    thumb_lbl.configure(image=photo, text="", width=size[0], height=size[1])
                    state_lbl.configure(text=f"✓ {p}", fg=PALETTE["success_fg"], cursor="hand2")
                    state_lbl.bind("<Button-1>", lambda _e, path=p: self._reveal_file(path))
                except Exception:
                    state_lbl.configure(text="预览加载失败", fg=PALETTE["warn_fg"], cursor="")
                    state_lbl.unbind("<Button-1>")
            else:
                self._thumb_refs[key] = None
                thumb_lbl.configure(image="", text="无", width=6, height=2, fg=PALETTE["text_muted"])
                state_lbl.configure(text="未选择图片（使用官方默认）", fg=PALETTE["text_muted"], cursor="")
                state_lbl.unbind("<Button-1>")

    @staticmethod
    def _reveal_file(path: Path) -> None:
        try:
            subprocess.Popen(["explorer", "/select,", str(path)])
        except Exception:
            os.startfile(str(path.parent))

    def get_boot_config(self) -> dict:
        try:
            wait = max(0, int(self.var_bootwait.get().strip() or 3))
        except ValueError:
            wait = 3
        has_bg = (RUNTIME_CUSTOM_BOOT_DIR / "background.bmp").is_file()
        has_logo = (RUNTIME_CUSTOM_BOOT_DIR / "bootlogo.bmp").is_file()
        has_icons = any((RUNTIME_CUSTOM_BOOT_DIR / f).is_file() for f in ("icon_cfw.bmp", "icon_emummc.bmp", "icon_stock.bmp"))
        return {
            "enabled": bool(self.var_mix_boot.get()),
            "entry_fusee_name": self.var_fusee_name.get().strip() or "Atmosphere CFW (fusee)",
            "entry_emummc_name": self.var_emummc_name.get().strip() or "Atmosphere CFW (emuMMC FSS0)",
            "entry_stock_name": self.var_stock_name.get().strip() or "Stock SysNAND",
            "autoboot": 0,
            "bootwait": wait,
            "use_nosigchk": bool(self.var_use_nosigchk.get()),
            "use_custom_background": has_bg,
            "use_custom_bootlogo": has_logo,
            "use_custom_icons": has_icons,
        }

    def _save_and_next(self) -> None:
        self._persist_boot_config()
        self.app.go_step("step4")

    def get_summary_text(self) -> str:
        if not self.var_mix_boot.get():
            return "启动风格: 使用官方原版默认"
        parts = ["自定义文案"]
        if (RUNTIME_CUSTOM_BOOT_DIR / "background.bmp").is_file():
            parts.append("背景图")
        if (RUNTIME_CUSTOM_BOOT_DIR / "bootlogo.bmp").is_file():
            parts.append("开机画面")
        if any((RUNTIME_CUSTOM_BOOT_DIR / f).is_file() for f in ("icon_cfw.bmp", "icon_emummc.bmp", "icon_stock.bmp")):
            parts.append("入口图标")
        return "启动风格: " + " + ".join(parts)
