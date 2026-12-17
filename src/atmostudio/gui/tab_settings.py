# -*- coding: utf-8 -*-
"""Tab 4: Clash Proxy and Runtime Cache Settings (Beginner-Friendly)."""

from __future__ import annotations

import os
import shutil
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from atmostudio import APP_NAME
from atmostudio.app_config import RUNTIME_CACHE_DIR, RUNTIME_DIR, ensure_runtime_dirs
from atmostudio.gui.theme import FONT_FAMILY, PALETTE, Card, FlatButton

if TYPE_CHECKING:
    from atmostudio.gui.main_window import AtmoStudioApp


class SettingsTab(tk.Frame):
    """UI workspace for beginner-friendly proxy & runtime cache settings."""

    def __init__(self, parent: tk.Widget, app: AtmoStudioApp) -> None:
        super().__init__(parent, bg=PALETTE["canvas_bg"])
        self.app = app
        self._build_ui()

    def _build_ui(self) -> None:
        # Card 1: Clash Proxy Settings
        net_card = Card(self, title="代理设置 (Clash)", subtitle="仅保存于 runtime/config，不会上传到 Git")
        net_card.pack(fill=tk.X, pady=(0, 12))

        self.var_proxy_mode = tk.StringVar(value=self.app.settings.get("proxy_mode", "system"))
        self.var_proxy = tk.StringVar(value=self.app.settings.get("http_proxy", ""))

        mode_row = tk.Frame(net_card.body, bg=PALETTE["card_bg"])
        mode_row.pack(fill=tk.X, pady=(0, 8))

        tk.Radiobutton(
            mode_row,
            text="自动跟随 Windows 系统代理（推荐：电脑开 Clash 系统代理即可直接用）",
            variable=self.var_proxy_mode,
            value="system",
            command=self._on_mode_change,
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_primary"],
            activebackground=PALETTE["card_bg"],
            font=(FONT_FAMILY, 9),
            cursor="hand2",
        ).pack(anchor=tk.W, pady=2)

        tk.Radiobutton(
            mode_row,
            text="手动指定本地代理地址（不方便开系统代理时使用）",
            variable=self.var_proxy_mode,
            value="manual",
            command=self._on_mode_change,
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_primary"],
            activebackground=PALETTE["card_bg"],
            font=(FONT_FAMILY, 9),
            cursor="hand2",
        ).pack(anchor=tk.W, pady=2)

        self.manual_row = tk.Frame(net_card.body, bg=PALETTE["card_bg"])
        self.manual_row.pack(fill=tk.X, pady=(4, 0))

        tk.Label(
            self.manual_row,
            text="代理地址",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_secondary"],
        ).pack(side=tk.LEFT, padx=(20, 10))

        self.entry_proxy = ttk.Entry(self.manual_row, textvariable=self.var_proxy, style="Modern.TEntry", width=34)
        self.entry_proxy.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        FlatButton(
            self.manual_row,
            text="Clash Verge (7897)",
            command=lambda: self._fill_proxy("http://127.0.0.1:7897"),
            padx=10,
            pady=4,
        ).pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(
            self.manual_row,
            text="Clash (7890)",
            command=lambda: self._fill_proxy("http://127.0.0.1:7890"),
            padx=10,
            pady=4,
        ).pack(side=tk.LEFT)

        # Card 2: Actions & Runtime tools
        act_card = Card(self, title="配置与缓存管理")
        act_card.pack(fill=tk.X)

        btn_row = tk.Frame(act_card.body, bg=PALETTE["card_bg"])
        btn_row.pack(fill=tk.X)
        FlatButton(btn_row, text="保存设置", command=self.app.on_save_settings, variant="primary", padx=18, pady=7).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        FlatButton(btn_row, text="清理下载缓存 (runtime/cache)", command=self._clear_cache, padx=14, pady=7).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        FlatButton(btn_row, text="打开 runtime 目录", command=self._open_runtime_dir, padx=14, pady=7).pack(side=tk.LEFT)

        # Card 3: Special Thanks & Open-Source Credits
        cred_card = Card(self, title="特别鸣谢与开源致谢 (Special Thanks)", subtitle="尊重原作者版权，感谢以下开源项目与社区贡献者")
        cred_card.pack(fill=tk.X, pady=(12, 0))

        credits_list = [
            ("Atmosphère (大气层核心)", "SciresM / Atmosphere-NX", "https://github.com/Atmosphere-NX/Atmosphere"),
            ("Hekate & Nyx (引导器)", "CTCaer", "https://github.com/CTCaer/hekate"),
            ("Hekate 简/繁中文汉化", "easyworld", "https://github.com/easyworld/hekate"),
            ("sys-patch (动态签名补丁)", "impeeza", "https://github.com/impeeza/sys-patch"),
        ]

        c_grid = tk.Frame(cred_card.body, bg=PALETTE["card_bg"])
        c_grid.pack(fill=tk.X, pady=(0, 8))
        c_grid.columnconfigure(1, weight=1)

        for idx, (proj, author, url) in enumerate(credits_list):
            tk.Label(
                c_grid,
                text=proj,
                font=(FONT_FAMILY, 9, "bold"),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_primary"],
            ).grid(row=idx, column=0, sticky=tk.W, padx=(0, 14), pady=3)
            tk.Label(
                c_grid,
                text=f"by {author}",
                font=(FONT_FAMILY, 9),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_secondary"],
            ).grid(row=idx, column=1, sticky=tk.W, padx=(0, 14), pady=3)
            link = tk.Label(
                c_grid,
                text=url,
                font=(FONT_FAMILY, 8, "underline"),
                bg=PALETTE["card_bg"],
                fg=PALETTE["accent_blue"],
                cursor="hand2",
            )
            link.grid(row=idx, column=2, sticky=tk.E, pady=3)
            link.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))

        tk.Label(
            cred_card.body,
            text="以及 Switch 社区自制软件与 Payload 作者：DBI、JKSV (J-D-K)、HekateToolbox (WerWolv)、"
            "ldn_mitm (spacemeowx2)、sys-botbase (olliz0r)、sys-agent、Lockpick_RCM (shchmue)、TegraExplorer 等。",
            font=(FONT_FAMILY, 8),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_muted"],
            justify=tk.LEFT,
            wraplength=680,
        ).pack(anchor=tk.W)

        self._on_mode_change()

    def _fill_proxy(self, addr: str) -> None:
        self.var_proxy_mode.set("manual")
        self.var_proxy.set(addr)
        # Card 3: Special Thanks & Open-Source Credits
        cred_card = Card(self, title="特别鸣谢与开源致谢 (Special Thanks)", subtitle="尊重原作者版权，感谢以下开源项目与社区贡献者")
        cred_card.pack(fill=tk.X, pady=(12, 0))

        credits_list = [
            ("Atmosphère (大气层核心)", "SciresM / Atmosphere-NX", "https://github.com/Atmosphere-NX/Atmosphere"),
            ("Hekate & Nyx (引导器)", "CTCaer", "https://github.com/CTCaer/hekate"),
            ("Hekate 简/繁中文汉化", "easyworld", "https://github.com/easyworld/hekate"),
            ("sys-patch (动态签名补丁)", "impeeza", "https://github.com/impeeza/sys-patch"),
        ]

        c_grid = tk.Frame(cred_card.body, bg=PALETTE["card_bg"])
        c_grid.pack(fill=tk.X, pady=(0, 8))
        c_grid.columnconfigure(1, weight=1)

        for idx, (proj, author, url) in enumerate(credits_list):
            tk.Label(
                c_grid,
                text=proj,
                font=(FONT_FAMILY, 9, "bold"),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_primary"],
            ).grid(row=idx, column=0, sticky=tk.W, padx=(0, 14), pady=3)
            tk.Label(
                c_grid,
                text=f"by {author}",
                font=(FONT_FAMILY, 9),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_secondary"],
            ).grid(row=idx, column=1, sticky=tk.W, padx=(0, 14), pady=3)
            link = tk.Label(
                c_grid,
                text=url,
                font=(FONT_FAMILY, 8, "underline"),
                bg=PALETTE["card_bg"],
                fg=PALETTE["accent_blue"],
                cursor="hand2",
            )
            link.grid(row=idx, column=2, sticky=tk.E, pady=3)
            link.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))

        tk.Label(
            cred_card.body,
            text="以及 Switch 社区自制软件与 Payload 作者：DBI、JKSV (J-D-K)、HekateToolbox (WerWolv)、"
            "ldn_mitm (spacemeowx2)、sys-botbase (olliz0r)、sys-agent、Lockpick_RCM (shchmue)、TegraExplorer 等。",
            font=(FONT_FAMILY, 8),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_muted"],
            justify=tk.LEFT,
            wraplength=680,
        ).pack(anchor=tk.W)

        self._on_mode_change()

    def _on_mode_change(self) -> None:
        state = tk.NORMAL if self.var_proxy_mode.get() == "manual" else tk.DISABLED
        self.entry_proxy.configure(state=state)

    def _clear_cache(self) -> None:
        if RUNTIME_CACHE_DIR.exists():
            shutil.rmtree(RUNTIME_CACHE_DIR, ignore_errors=True)
        ensure_runtime_dirs()
        self.app.log("已清理下载缓存目录 (runtime/cache)。")
        messagebox.showinfo(APP_NAME, "下载缓存已清理。")

    def _open_runtime_dir(self) -> None:
        ensure_runtime_dirs()
        os.startfile(str(RUNTIME_DIR))
