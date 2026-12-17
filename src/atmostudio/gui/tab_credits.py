# -*- coding: utf-8 -*-
"""Dedicated Credits & Special Thanks page."""

from __future__ import annotations

import tkinter as tk
import webbrowser
from typing import TYPE_CHECKING

from atmostudio import APP_NAME, APP_VERSION
from atmostudio.gui.theme import FONT_FAMILY, PALETTE, Card

if TYPE_CHECKING:
    from atmostudio.gui.main_window import AtmoStudioApp


class CreditsTab(tk.Frame):
    """Dedicated workspace honoring upstream open-source authors and community contributors."""

    def __init__(self, parent: tk.Widget, app: AtmoStudioApp) -> None:
        super().__init__(parent, bg=PALETTE["canvas_bg"])
        self.app = app
        self._build_ui()

    def _build_ui(self) -> None:
        # Card 1: Core Upstream Projects
        core_card = Card(
            self,
            title="核心开源项目致谢 (Core Projects)",
            subtitle="尊重原作者版权与开源协议，点击链接可访问官方仓库",
        )
        core_card.pack(fill=tk.X, pady=(0, 12))

        credits_list = [
            ("Atmosphère (大气层核心)", "SciresM / Atmosphere-NX", "GPLv2", "https://github.com/Atmosphere-NX/Atmosphere"),
            ("Hekate & Nyx (引导器)", "CTCaer", "GPLv2", "https://github.com/CTCaer/hekate"),
            ("Hekate 简/繁中文汉化", "easyworld", "GPLv2", "https://github.com/easyworld/hekate"),
            ("sys-patch (动态签名补丁)", "impeeza", "GPLv3", "https://github.com/impeeza/sys-patch"),
        ]

        grid = tk.Frame(core_card.body, bg=PALETTE["card_bg"])
        grid.pack(fill=tk.X)
        grid.columnconfigure(1, weight=1)

        for idx, (proj, author, lic, url) in enumerate(credits_list):
            tk.Label(
                grid,
                text=proj,
                font=(FONT_FAMILY, 9, "bold"),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_primary"],
            ).grid(row=idx, column=0, sticky=tk.W, padx=(0, 14), pady=5)

            tk.Label(
                grid,
                text=f"by {author}",
                font=(FONT_FAMILY, 9),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_secondary"],
            ).grid(row=idx, column=1, sticky=tk.W, padx=(0, 12), pady=5)

            tk.Label(
                grid,
                text=lic,
                font=(FONT_FAMILY, 8),
                bg=PALETTE["badge_bg"],
                fg=PALETTE["badge_fg"],
                padx=7,
                pady=1,
            ).grid(row=idx, column=2, sticky=tk.W, padx=(0, 14), pady=5)

            link = tk.Label(
                grid,
                text=url,
                font=(FONT_FAMILY, 8, "underline"),
                bg=PALETTE["card_bg"],
                fg=PALETTE["accent_blue"],
                cursor="hand2",
            )
            link.grid(row=idx, column=3, sticky=tk.E, pady=5)
            link.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))

        # Card 2: Copyright Notice
        about_card = Card(self, title=f"关于 {APP_NAME} v{APP_VERSION}")
        about_card.pack(fill=tk.X)
        tk.Label(
            about_card.body,
            text=f"{APP_NAME} 仅提供官方开源组件的下载编排、个性化打包与 TF 卡白名单安全更新功能，不修改、不内置任何商业版权内容；"
            "所有第三方系统组件、插件与自制软件的版权均归其各自原作者所有。",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_muted"],
            justify=tk.LEFT,
            wraplength=700,
        ).pack(anchor=tk.W)
