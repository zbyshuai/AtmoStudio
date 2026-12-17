# -*- coding: utf-8 -*-
"""Wizard Step 5: ZIP-based Granular Whitelist TF Card Updater."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING, Optional

from atmostudio import APP_NAME
from atmostudio.app_config import RUNTIME_OUTPUT_DIR
from atmostudio.gui.theme import FONT_FAMILY, PALETTE, Card, FlatButton, ModernCheckbutton
from atmostudio.packager import ZipUpdateSelection
from atmostudio.tf_detector import TFCardReport, eject_tf_drive, inspect_tf_card, list_candidate_drives

if TYPE_CHECKING:
    from atmostudio.gui.main_window import AtmoStudioApp


class Step5Update(tk.Frame):
    """Step 5: Pick a pack ZIP (defaults to the newly built pack) and selectively update TF card."""

    def __init__(self, parent: tk.Widget, app: AtmoStudioApp) -> None:
        super().__init__(parent, bg=PALETTE["canvas_bg"])
        self.app = app
        self.tf_report: Optional[TFCardReport] = None
        self._build_ui()

    def _build_ui(self) -> None:
        # Card A: Pack ZIP & Target TF Card
        src_card = Card(self, title="1. 选择整合包 (.zip) 与目标 TF 卡", subtitle="默认自动选中刚制作的整合包")
        src_card.pack(fill=tk.X, pady=(0, 10))

        # Pack ZIP row
        zip_row = tk.Frame(src_card.body, bg=PALETTE["card_bg"])
        zip_row.pack(fill=tk.X, pady=(0, 8))
        tk.Label(
            zip_row,
            text="整合包 ZIP",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_secondary"],
            width=10,
            anchor=tk.W,
        ).pack(side=tk.LEFT)
        self.var_zip_path = tk.StringVar()
        ttk.Entry(zip_row, textvariable=self.var_zip_path, style="Modern.TEntry").pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8)
        )
        FlatButton(zip_row, text="选最新成品", command=self.auto_select_pack_zip, padx=10, pady=5).pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(zip_row, text="浏览 ZIP...", command=self._choose_zip, padx=10, pady=5).pack(side=tk.LEFT)

        # TF Card row
        tf_row = tk.Frame(src_card.body, bg=PALETTE["card_bg"])
        tf_row.pack(fill=tk.X, pady=(0, 8))
        tk.Label(
            tf_row,
            text="目标 TF 卡",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_secondary"],
            width=10,
            anchor=tk.W,
        ).pack(side=tk.LEFT)
        self.var_tf_path = tk.StringVar()
        self.combo_tf = ttk.Combobox(tf_row, textvariable=self.var_tf_path, style="Modern.TCombobox")
        self.combo_tf.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        FlatButton(tf_row, text="扫描盘符", command=self.refresh_drive_list, padx=10, pady=5).pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(tf_row, text="浏览...", command=self._choose_tf_dir, padx=10, pady=5).pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(tf_row, text="识别版本", command=self.inspect_current_tf, variant="dark", padx=12, pady=5).pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(tf_row, text="⏏ 安全弹出", command=self.on_eject_tf, padx=10, pady=5).pack(side=tk.LEFT)

        self.banner_frame = tk.Frame(src_card.body, bg="#F8FAFC", padx=12, pady=7)
        self.banner_frame.pack(fill=tk.X)
        self.lbl_summary = tk.Label(
            self.banner_frame,
            text="请选择目标 TF 卡路径。",
            font=(FONT_FAMILY, 8),
            bg="#F8FAFC",
            fg=PALETTE["text_secondary"],
            justify=tk.LEFT,
            anchor=tk.W,
        )
        self.lbl_summary.pack(fill=tk.X)

        # Card B: Whitelist Selection (only checked categories are written)
        sel_card = Card(
            self,
            title="2. 精准勾选要更新的内容（白名单模式）",
            subtitle="未勾选的目录绝不覆盖，彻底保护原有配置与插件",
        )
        sel_card.pack(fill=tk.X, pady=(0, 10))

        cols_frame = tk.Frame(sel_card.body, bg=PALETTE["card_bg"])
        cols_frame.pack(fill=tk.X)
        cols_frame.columnconfigure(0, weight=1)
        cols_frame.columnconfigure(1, weight=1)

        left_col = tk.Frame(cols_frame, bg=PALETTE["card_bg"])
        left_col.grid(row=0, column=0, sticky=tk.NW, padx=(0, 14))
        right_col = tk.Frame(cols_frame, bg=PALETTE["card_bg"])
        right_col.grid(row=0, column=1, sticky=tk.NW)

        tk.Label(left_col, text="核心系统更新（默认推荐勾选）", font=(FONT_FAMILY, 8, "bold"), bg=PALETTE["card_bg"], fg=PALETTE["accent_blue"]).pack(anchor=tk.W, pady=(0, 4))
        tk.Label(right_col, text="个人目录与定制项（默认不覆盖）", font=(FONT_FAMILY, 8, "bold"), bg=PALETTE["card_bg"], fg=PALETTE["text_muted"]).pack(anchor=tk.W, pady=(0, 4))

        self.var_atmo_core = tk.BooleanVar(value=True)
        self.var_hekate_core = tk.BooleanVar(value=True)
        self.var_sys_patch = tk.BooleanVar(value=True)
        self.var_payloads = tk.BooleanVar(value=True)
        self.var_dev_no_sign = tk.BooleanVar(value=False)

        self.var_boot_style = tk.BooleanVar(value=False)
        self.var_switch_apps = tk.BooleanVar(value=False)
        self.var_other_contents = tk.BooleanVar(value=False)
        self.var_hosts = tk.BooleanVar(value=False)
        self.var_configs = tk.BooleanVar(value=False)

        ModernCheckbutton(left_col, text="大气层核心系统 (不含 contents/hosts/config)", variable=self.var_atmo_core).pack(anchor=tk.W, pady=3)
        ModernCheckbutton(left_col, text="Hekate 引导器核心 (不含 hekate_ipl.ini)", variable=self.var_hekate_core).pack(anchor=tk.W, pady=3)
        ModernCheckbutton(left_col, text="sys-patch 签名补丁", variable=self.var_sys_patch, command=self._on_sys_patch_toggle).pack(anchor=tk.W, pady=3)
        ModernCheckbutton(left_col, text="引导文件 (fusee.bin 与 payload.bin)", variable=self.var_payloads).pack(anchor=tk.W, pady=3)
        ModernCheckbutton(
            left_col,
            text="纯开发者模式：不使用签名补丁 (移除 nosigchk 防报错)",
            variable=self.var_dev_no_sign,
            command=self._on_dev_no_sign_toggle,
        ).pack(anchor=tk.W, pady=3)

        ModernCheckbutton(right_col, text="启动菜单配置与风格 (hekate_ipl.ini / 图片)", variable=self.var_boot_style).pack(anchor=tk.W, pady=3)
        ModernCheckbutton(right_col, text="switch/ 相册自制软件 (清空后重写，保留 .keys)", variable=self.var_switch_apps).pack(anchor=tk.W, pady=3)
        ModernCheckbutton(right_col, text="atmosphere/contents/ 其它插件 (清空后重写)", variable=self.var_other_contents).pack(anchor=tk.W, pady=3)
        ModernCheckbutton(right_col, text="atmosphere/hosts/ 网络屏蔽配置 (清空后重写)", variable=self.var_hosts).pack(anchor=tk.W, pady=3)
        ModernCheckbutton(right_col, text="atmosphere/config/ 与 config/ (清空后重写)", variable=self.var_configs).pack(anchor=tk.W, pady=3)

        # Card C: Backup & Execute
        act_card = Card(self)
        act_card.pack(fill=tk.X, pady=(0, 8))

        act_row = tk.Frame(act_card.body, bg=PALETTE["card_bg"])
        act_row.pack(fill=tk.X)
        self.var_backup_before = tk.BooleanVar(value=True)
        ModernCheckbutton(
            act_row,
            text="更新前自动备份 TF 卡个人配置 (contents / hosts / config / hekate_ipl.ini)",
            variable=self.var_backup_before,
        ).pack(side=tk.LEFT)
        self.btn_update = FlatButton(
            act_row,
            text="✦ 开始安全更新 TF 卡",
            command=self.app.on_update_tf_from_zip,
            variant="primary",
            padx=20,
            pady=8,
        )
        self.btn_update.pack(side=tk.RIGHT)

        # Wizard Navigation Bar
        nav_bar = tk.Frame(self, bg=PALETTE["canvas_bg"])
        nav_bar.pack(fill=tk.X)
        FlatButton(nav_bar, text="← 上一步：打包整合包", command=lambda: self.app.go_step("step4"), padx=16, pady=8).pack(side=tk.LEFT)
        FlatButton(nav_bar, text="完成并退出程序", command=self.app.root.destroy, padx=16, pady=8).pack(side=tk.RIGHT)

    def on_enter_step(self) -> None:
        """Sync TF card path from Step 1 and default ZIP from Step 4 / runtime/output."""
        shared_tf = self.app.shared_state.get("tf_path", "")
        if shared_tf and not self.var_tf_path.get().strip():
            self.var_tf_path.set(shared_tf)
            self.inspect_current_tf()
        elif not self.var_tf_path.get().strip():
            self.refresh_drive_list()

        if not self.var_zip_path.get().strip() or self.app.shared_state.get("last_pack_zip"):
            self.auto_select_pack_zip()

    def auto_select_pack_zip(self) -> None:
        last_zip = self.app.shared_state.get("last_pack_zip")
        if last_zip and Path(last_zip).is_file():
            self.var_zip_path.set(str(last_zip))
            return
        out_dir = Path(self.app.settings.get("output_dir") or RUNTIME_OUTPUT_DIR)
        if out_dir.is_dir():
            zips = sorted(out_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
            if zips:
                self.var_zip_path.set(str(zips[0]))

    def _choose_zip(self) -> None:
        f = filedialog.askopenfilename(
            title="选择整合包 ZIP",
            initialdir=self.app.settings.get("output_dir") or str(RUNTIME_OUTPUT_DIR),
            filetypes=[("ZIP Archive", "*.zip")],
        )
        if f:
            self.var_zip_path.set(f)

    def refresh_drive_list(self) -> None:
        drives = list_candidate_drives()
        self.combo_tf["values"] = drives
        if drives and not self.var_tf_path.get():
            self.var_tf_path.set(drives[0])
            self.inspect_current_tf()

    def _choose_tf_dir(self) -> None:
        d = filedialog.askdirectory(title="选择 Switch TF 卡根目录")
        if d:
            self.var_tf_path.set(d)
            self.inspect_current_tf()

    def inspect_current_tf(self) -> None:
        tf_path = self.var_tf_path.get().strip()
        if not tf_path:
            return
        report = inspect_tf_card(tf_path)
        self.tf_report = report

        if not report.is_valid_switch_sd:
            self.banner_frame.configure(bg=PALETTE["warn_bg"])
            self.lbl_summary.configure(
                text=f"⚠ 路径 {report.root} 未检测到 atmosphere / bootloader / Nintendo 目录，请确认是否为正确的 TF 卡。",
                bg=PALETTE["warn_bg"],
                fg=PALETTE["warn_fg"],
            )
            return

        sp_text = report.sys_patch.version
        if report.has_legacy_sigpatches and not report.sys_patch.installed:
            sp_text = "旧版 sigpatches"
        cfg_desc = "含 system_settings.ini" if report.has_system_settings else ("有" if report.has_atmo_config else "无")
        lines = [
            f"✓ 目标 TF 卡 ({report.root})：AMS {report.atmosphere.version} | Hekate {report.hekate.version} | sys-patch {sp_text}",
            f"• 已检测到个人内容：contents {report.contents_count} 项 | switch {report.switch_nro_count} 个 .nro | "
            f"hosts ({'有' if report.has_atmo_hosts else '无'}) | config ({cfg_desc})",
        ]
        self.banner_frame.configure(bg=PALETTE["success_bg"])
        self.lbl_summary.configure(text="\n".join(lines), bg=PALETTE["success_bg"], fg=PALETTE["success_fg"])

    def on_eject_tf(self) -> None:
        tf_path = self.var_tf_path.get().strip()
        if not tf_path:
            messagebox.showwarning(APP_NAME, "请先选择要弹出的 TF 卡盘符！")
            return
        ok, msg = eject_tf_drive(tf_path)
        self.app.log(msg)
        if ok:
            self.banner_frame.configure(bg=PALETTE["badge_bg"])
            self.lbl_summary.configure(text=f"⏏ {msg}", bg=PALETTE["badge_bg"], fg=PALETTE["badge_fg"])
            self.app.set_status(msg, 100)
        else:
            messagebox.showwarning(APP_NAME, msg)

    def _on_dev_no_sign_toggle(self) -> None:
        if self.var_dev_no_sign.get():
            self.var_sys_patch.set(False)

    def _on_sys_patch_toggle(self) -> None:
        if self.var_sys_patch.get():
            self.var_dev_no_sign.set(False)

    def get_selection(self) -> ZipUpdateSelection:
        dev_no_sign = self.var_dev_no_sign.get()
        return ZipUpdateSelection(
            update_atmo_core=self.var_atmo_core.get(),
            update_hekate_core=self.var_hekate_core.get(),
            update_sys_patch=False if dev_no_sign else self.var_sys_patch.get(),
            update_payloads=self.var_payloads.get(),
            update_boot_style=self.var_boot_style.get(),
            update_switch_apps=self.var_switch_apps.get(),
            update_other_contents=self.var_other_contents.get(),
            update_hosts=self.var_hosts.get(),
            update_configs=self.var_configs.get(),
            strip_nosigchk=dev_no_sign,
        )

    def set_busy(self, busy: bool) -> None:
        self.btn_update.configure(state=tk.DISABLED if busy else tk.NORMAL)
