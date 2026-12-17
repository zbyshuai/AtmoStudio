# -*- coding: utf-8 -*-
"""Wizard Step 4: Summary, Output Path, Build Pack, and Post-Build Exit/Update Choice."""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import TYPE_CHECKING, Optional

from atmostudio.app_config import save_settings
from atmostudio.gui.theme import FONT_FAMILY, PALETTE, Card, FlatButton, ModernCheckbutton

if TYPE_CHECKING:
    from atmostudio.gui.main_window import AtmoStudioApp


class Step4Build(tk.Frame):
    """Step 4: Review customization summary, choose output path, build pack, and choose next action."""

    def __init__(self, parent: tk.Widget, app: AtmoStudioApp) -> None:
        super().__init__(parent, bg=PALETTE["canvas_bg"])
        self.app = app
        self._build_ui()

    def _build_ui(self) -> None:
        # Card A: Summary & Basic Options
        sum_card = Card(self, title="1. 本次打包配置汇总", subtitle="确认无误后点击下方开始打包")
        sum_card.pack(fill=tk.X, pady=(0, 12))

        self.lbl_summary = tk.Label(
            sum_card.body,
            text="",
            font=(FONT_FAMILY, 9),
            bg="#F8FAFC",
            fg=PALETTE["text_primary"],
            justify=tk.LEFT,
            anchor=tk.W,
            padx=12,
            pady=8,
        )
        self.lbl_summary.pack(fill=tk.X, pady=(0, 10))

        self.var_gen_payload = tk.BooleanVar(value=True)
        self.var_gen_ipl = tk.BooleanVar(value=True)
        self.var_gen_hosts = tk.BooleanVar(value=True)
        self.var_hosts_emummc_only = tk.BooleanVar(value=True)
        self.var_include_syspatch = tk.BooleanVar(value=True)
        self.var_gen_zip = tk.BooleanVar(value=True)

        ModernCheckbutton(sum_card.body, text="生成根目录 payload.bin（适配硬破芯片 / 自动注入）", variable=self.var_gen_payload).pack(
            anchor=tk.W, pady=2
        )
        ModernCheckbutton(sum_card.body, text="生成引导配置 bootloader/hekate_ipl.ini", variable=self.var_gen_ipl).pack(
            anchor=tk.W, pady=2
        )
        hosts_row = tk.Frame(sum_card.body, bg=PALETTE["card_bg"])
        hosts_row.pack(fill=tk.X, pady=2)
        ModernCheckbutton(
            hosts_row,
            text="添加任天堂屏蔽规则",
            variable=self.var_gen_hosts,
        ).pack(side=tk.LEFT)
        ModernCheckbutton(
            hosts_row,
            text="仅屏蔽虚拟系统 emummc.txt（勾选=真实破解系统可正常联机；不勾=全局屏蔽 default.txt）",
            variable=self.var_hosts_emummc_only,
        ).pack(side=tk.LEFT, padx=(16, 0))
        ModernCheckbutton(sum_card.body, text="包含 sys-patch 签名补丁（取消勾选则生成无签名补丁的纯净包）", variable=self.var_include_syspatch).pack(
            anchor=tk.W, pady=2
        )
        ModernCheckbutton(sum_card.body, text="同时打包为 .zip 压缩包（第 5 步更新器可直接选用）", variable=self.var_gen_zip).pack(
            anchor=tk.W, pady=2
        )

        # Card B: Output Dir & Build Button
        out_card = Card(self, title="2. 选择输出路径并打包", subtitle="默认为项目本地 runtime/output 目录")
        out_card.pack(fill=tk.X, pady=(0, 12))

        out_row = tk.Frame(out_card.body, bg=PALETTE["card_bg"])
        out_row.pack(fill=tk.X, pady=(0, 12))
        tk.Label(
            out_row,
            text="输出目录",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_secondary"],
        ).pack(side=tk.LEFT, padx=(0, 10))
        self.var_output_dir = tk.StringVar(value=self.app.settings["output_dir"])
        ttk.Entry(out_row, textvariable=self.var_output_dir, style="Modern.TEntry").pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8)
        )
        FlatButton(out_row, text="浏览...", command=self._choose_output_dir, padx=12, pady=5).pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(out_row, text="打开目录", command=self._open_output_dir, padx=12, pady=5).pack(side=tk.LEFT)

        act_row = tk.Frame(out_card.body, bg=PALETTE["card_bg"])
        act_row.pack(fill=tk.X)
        self.btn_build = FlatButton(
            act_row,
            text="✦ 开始打包整合包",
            command=self.app.on_build_pure_pack,
            variant="primary",
            padx=22,
            pady=8,
        )
        self.btn_build.pack(side=tk.LEFT)

        # Card C: Post-Build Dual Exit Card (hidden until build succeeds)
        self.done_card = Card(self, title="✓ 整合包已生成 — 请选择下一步操作")
        self.lbl_done_path = tk.Label(
            self.done_card.body,
            text="",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["success_bg"],
            fg=PALETTE["success_fg"],
            justify=tk.LEFT,
            anchor=tk.W,
            padx=12,
            pady=8,
        )
        self.lbl_done_path.pack(fill=tk.X, pady=(0, 10))

        done_btns = tk.Frame(self.done_card.body, bg=PALETTE["card_bg"])
        done_btns.pack(fill=tk.X)
        FlatButton(done_btns, text="直接退出程序", command=self.app.root.destroy, padx=16, pady=7).pack(side=tk.LEFT)
        FlatButton(
            done_btns,
            text="✦ 用此整合包更新 TF 卡 →",
            command=lambda: self.app.go_step("step5"),
            variant="primary",
            padx=20,
            pady=7,
        ).pack(side=tk.RIGHT)

        # Wizard Navigation Bar
        nav_bar = tk.Frame(self, bg=PALETTE["canvas_bg"])
        nav_bar.pack(fill=tk.X, pady=(4, 0))
        FlatButton(nav_bar, text="← 上一步：自定义风格", command=lambda: self.app.go_step("step3"), padx=16, pady=8).pack(side=tk.LEFT)
        FlatButton(
            nav_bar,
            text="跳过打包，直接去更新 TF 卡 →",
            command=lambda: self.app.go_step("step5"),
            padx=16,
            pady=8,
        ).pack(side=tk.RIGHT)

    def _choose_output_dir(self) -> None:
        d = filedialog.askdirectory(initialdir=self.var_output_dir.get())
        if d:
            self.var_output_dir.set(d)
            self.app.settings["output_dir"] = d
            save_settings(self.app.settings)

    def _open_output_dir(self) -> None:
        p = Path(self.var_output_dir.get())
        p.mkdir(parents=True, exist_ok=True)
        os.startfile(str(p))

    def refresh_summary(self) -> None:
        rels = self.app.releases
        if rels:
            ver_str = " | ".join(
                [
                    f"AMS {rels['atmosphere'].tag_name}" if "atmosphere" in rels else "AMS ?",
                    f"Hekate {rels['hekate'].tag_name}" if "hekate" in rels else "Hekate ?",
                    f"sys-patch {rels['sys_patch'].tag_name}" if "sys_patch" in rels else "sys-patch ?",
                ]
            )
        else:
            ver_str = "尚未获取版本号（点击打包时将自动拉取最新版）"

        plug_str = self.app.step2.get_summary_text()
        style_str = self.app.step3.get_summary_text()
        self.lbl_summary.configure(text=f"• 核心版本：{ver_str}\n• {plug_str}\n• {style_str}")

    def show_build_result(self, pack_dir: Path, zip_out: Optional[Path]) -> None:
        text = f"目录位置：{pack_dir}"
        if zip_out:
            text += f"\n压缩包位置：{zip_out}"
        self.lbl_done_path.configure(text=text)
        self.done_card.pack(fill=tk.X, pady=(0, 10))

    def set_busy(self, busy: bool) -> None:
        self.btn_build.configure(state=tk.DISABLED if busy else tk.NORMAL)
