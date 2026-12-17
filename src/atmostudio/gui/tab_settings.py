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

        # Card 2: Optional GitHub Token (Beginner-friendly)
        tok_card = Card(
            self,
            title="GitHub 专属通道令牌 (Token · 选填)",
            subtitle="不填也能正常使用（限流时软件会自动切换通道）；重度用户可填",
        )
        tok_card.pack(fill=tk.X, pady=(0, 12))

        tk.Label(
            tok_card.body,
            text="说明：若使用公共 Clash 节点经常遇到 GitHub 限制，可填入个人 Token（仅存在本地），请求上限将从 60 次/小时提升至 5,000 次/小时。",
            font=(FONT_FAMILY, 8),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_muted"],
            justify=tk.LEFT,
            wraplength=680,
        ).pack(anchor=tk.W, pady=(0, 8))

        tok_row = tk.Frame(tok_card.body, bg=PALETTE["card_bg"])
        tok_row.pack(fill=tk.X)
        tk.Label(
            tok_row,
            text="GitHub Token",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_secondary"],
        ).pack(side=tk.LEFT, padx=(0, 10))

        self.var_token = tk.StringVar(value=self.app.settings.get("github_token", ""))
        self._token_hidden = True
        self.entry_token = ttk.Entry(tok_row, textvariable=self.var_token, show="*", style="Modern.TEntry")
        self.entry_token.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        self.btn_tok_vis = FlatButton(tok_row, text="显示", command=self._toggle_token_vis, padx=10, pady=4)
        self.btn_tok_vis.pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(
            tok_row,
            text="如何申请？",
            command=lambda: webbrowser.open("https://github.com/settings/tokens/new?description=AtmoStudio"),
            padx=10,
            pady=4,
        ).pack(side=tk.LEFT)

        # Card 3: Actions & Runtime tools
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

        self._on_mode_change()

    def _toggle_token_vis(self) -> None:
        self._token_hidden = not self._token_hidden
        self.entry_token.configure(show="*" if self._token_hidden else "")
        self.btn_tok_vis.configure(text="显示" if self._token_hidden else "隐藏")

    def _fill_proxy(self, addr: str) -> None:
        self.var_proxy_mode.set("manual")
        self.var_proxy.set(addr)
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
