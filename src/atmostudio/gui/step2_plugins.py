# -*- coding: utf-8 -*-
"""Wizard Step 2: Optional Custom Switch Album (.nro) and atmosphere/contents Plugins."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import TYPE_CHECKING

from atmostudio import APP_NAME
from atmostudio.app_config import RUNTIME_CUSTOM_CONTENTS_DIR, RUNTIME_CUSTOM_SWITCH_DIR
from atmostudio.custom_assets import (
    add_contents_folder,
    add_payload_file,
    add_switch_folder,
    add_switch_nro_file,
    import_contents_zip,
    list_custom_contents_items,
    list_custom_payload_items,
    list_custom_switch_items,
    remove_custom_contents_item,
    remove_custom_payload_item,
    remove_custom_switch_item,
    set_custom_contents_meta,
    set_custom_payload_enabled,
    set_custom_switch_enabled,
)
from atmostudio.gui.theme import FONT_FAMILY, PALETTE, Card, FlatButton, ModernCheckbutton

if TYPE_CHECKING:
    from atmostudio.gui.main_window import AtmoStudioApp


class Step2Plugins(tk.Frame):
    """Step 2: Optional custom switch/ album NROs and atmosphere/contents/ plugins."""

    def __init__(self, parent: tk.Widget, app: AtmoStudioApp) -> None:
        super().__init__(parent, bg=PALETTE["canvas_bg"])
        self.app = app
        self._build_ui()
        self.refresh_lists()

    def _build_ui(self) -> None:
        # Tip banner
        tip = tk.Frame(self, bg=PALETTE["badge_bg"], padx=12, pady=8)
        tip.pack(fill=tk.X, pady=(0, 10))
        tk.Label(
            tip,
            text="💡 本步为可选项，所有添加的插件与勾选状态都会长期保存在本地配置中，下次打开自动恢复。",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["badge_bg"],
            fg=PALETTE["badge_fg"],
        ).pack(anchor=tk.W)

        # Scrollable cards area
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

        # Card A: Custom switch/ Album Plugins
        sw_card = Card(self.inner, title="1. 自定义初始 switch 相册插件 (.nro)", subtitle="存放于 runtime/custom/switch")
        sw_card.pack(fill=tk.X, pady=(0, 10))

        sw_top = tk.Frame(sw_card.body, bg=PALETTE["card_bg"])
        sw_top.pack(fill=tk.X, pady=(0, 8))
        tk.Label(
            sw_top,
            text="只要列表中有添加且勾选，打包时即自动混入",
            font=(FONT_FAMILY, 8),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_muted"],
        ).pack(side=tk.LEFT)

        sw_btns = tk.Frame(sw_top, bg=PALETTE["card_bg"])
        sw_btns.pack(side=tk.RIGHT)
        FlatButton(sw_btns, text="+ 添加 .nro", command=self._add_switch_nro, variant="dark", padx=10, pady=3).pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(sw_btns, text="+ 添加目录", command=self._add_switch_dir, padx=10, pady=3).pack(side=tk.LEFT)

        self.sw_list_frame = tk.Frame(sw_card.body, bg=PALETTE["card_bg"])
        self.sw_list_frame.pack(fill=tk.X)

        # Card B: Custom atmosphere/contents/ Plugins
        ct_card = Card(self.inner, title="2. 自定义初始 atmosphere/contents 插件", subtitle="支持 TitleID 目录或插件 ZIP")
        ct_card.pack(fill=tk.X, pady=(0, 6))

        ct_top = tk.Frame(ct_card.body, bg=PALETTE["card_bg"])
        ct_top.pack(fill=tk.X, pady=(0, 8))
        tk.Label(
            ct_top,
            text="只要列表中有添加且勾选，打包时即自动混入",
            font=(FONT_FAMILY, 8),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_muted"],
        ).pack(side=tk.LEFT)

        ct_btns = tk.Frame(ct_top, bg=PALETTE["card_bg"])
        ct_btns.pack(side=tk.RIGHT)
        FlatButton(ct_btns, text="+ 导入插件 ZIP", command=self._import_contents_zip, variant="dark", padx=10, pady=3).pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(ct_btns, text="+ 添加 TitleID 目录", command=self._add_contents_dir, padx=10, pady=3).pack(side=tk.LEFT)

        self.ct_list_frame = tk.Frame(ct_card.body, bg=PALETTE["card_bg"])
        self.ct_list_frame.pack(fill=tk.X)

        # Card C: Custom Payloads (.bin)
        pl_card = Card(self.inner, title="3. 自定义初始 Payload (.bin)", subtitle="打包到 bootloader/payloads/，如 Lockpick_RCM / TegraExplorer")
        pl_card.pack(fill=tk.X, pady=(0, 6))

        pl_top = tk.Frame(pl_card.body, bg=PALETTE["card_bg"])
        pl_top.pack(fill=tk.X, pady=(0, 8))
        tk.Label(
            pl_top,
            text="只要列表中有添加且勾选，打包时即自动混入（fusee.bin 由官方自动更新）",
            font=(FONT_FAMILY, 8),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_muted"],
        ).pack(side=tk.LEFT)

        pl_btns = tk.Frame(pl_top, bg=PALETTE["card_bg"])
        pl_btns.pack(side=tk.RIGHT)
        FlatButton(pl_btns, text="+ 添加 .bin", command=self._add_payload_bins, variant="dark", padx=10, pady=3).pack(side=tk.LEFT)

        self.pl_list_frame = tk.Frame(pl_card.body, bg=PALETTE["card_bg"])
        self.pl_list_frame.pack(fill=tk.X)

        # Wizard Navigation Bar
        nav_bar = tk.Frame(self, bg=PALETTE["canvas_bg"])
        nav_bar.pack(fill=tk.X, pady=(10, 0))
        FlatButton(nav_bar, text="← 上一步：版本检查", command=lambda: self.app.go_step("step1"), padx=16, pady=8).pack(side=tk.LEFT)
        FlatButton(
            nav_bar,
            text="跳过 / 下一步：自定义风格 →",
            command=lambda: self.app.go_step("step3"),
            variant="primary",
            padx=20,
            pady=8,
        ).pack(side=tk.RIGHT)

    def _on_mousewheel(self, event: tk.Event) -> None:
        if self.winfo_ismapped():
            self._canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _add_switch_nro(self) -> None:
        files = filedialog.askopenfilenames(title="选择 .nro 插件文件", filetypes=[("Switch Homebrew", "*.nro"), ("All", "*.*")])
        if files:
            for f in files:
                add_switch_nro_file(f)
                self.app.log(f"已添加 switch 插件: {Path(f).name}")
            self.refresh_switch_list()

    def _add_switch_dir(self) -> None:
        d = filedialog.askdirectory(title="选择 switch 插件文件夹")
        if d:
            add_switch_folder(d)
            self.app.log(f"已添加 switch 目录: {Path(d).name}")
            self.refresh_switch_list()

    def _add_contents_dir(self) -> None:
        d = filedialog.askdirectory(title="选择 atmosphere/contents 下的 TitleID 文件夹")
        if d:
            add_contents_folder(d)
            self.app.log(f"已添加 contents 插件目录: {Path(d).name}")
            self.refresh_contents_list()

    def _import_contents_zip(self) -> None:
        z = filedialog.askopenfilename(title="选择插件压缩包 (.zip)", filetypes=[("ZIP Archive", "*.zip")])
        if not z:
            return
        try:
            c_ids, s_items = import_contents_zip(z)
            if not c_ids and not s_items:
                messagebox.showwarning(APP_NAME, "该压缩包中未检测到 atmosphere/contents/ 或 switch/ 目录。")
                return
            self.app.log(f"从 ZIP 导入 contents: {c_ids} | switch: {s_items}")
            self.refresh_lists()
            messagebox.showinfo(APP_NAME, f"导入成功！\ncontents 插件: {len(c_ids)} 个\nswitch 关联文件: {len(s_items)} 项")
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"导入失败:\n{exc}")

    def _add_payload_bins(self) -> None:
        files = filedialog.askopenfilenames(title="选择 Payload (.bin) 文件", filetypes=[("Payload Binary", "*.bin"), ("All", "*.*")])
        if files:
            for f in files:
                add_payload_file(f)
                self.app.log(f"已添加 Payload: {Path(f).name}")
            self.refresh_payload_list()

    def refresh_lists(self) -> None:
        self.refresh_switch_list()
        self.refresh_contents_list()
        self.refresh_payload_list()

    def refresh_switch_list(self) -> None:
        for w in self.sw_list_frame.winfo_children():
            w.destroy()

        items = list_custom_switch_items()
        if not items:
            tk.Label(
                self.sw_list_frame,
                text="暂无自定义相册插件，点击右上角按钮添加（若不需要可跳过）。",
                font=(FONT_FAMILY, 8),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_muted"],
            ).pack(anchor=tk.W, pady=4)
            return

        for it in items:
            row = tk.Frame(self.sw_list_frame, bg="#F8FAFC", padx=8, pady=5)
            row.pack(fill=tk.X, pady=2)
            var = tk.BooleanVar(value=it.enabled)
            ModernCheckbutton(
                row,
                text=it.name,
                variable=var,
                bg="#F8FAFC",
                command=lambda n=it.name, v=var: set_custom_switch_enabled(n, v.get()),
            ).pack(side=tk.LEFT)

            kind_txt = "目录" if it.is_dir else "NRO"
            size_txt = f"{it.size_bytes / 1024:.0f} KB" if it.size_bytes < 1024 * 1024 else f"{it.size_bytes / 1024 / 1024:.1f} MB"
            tk.Label(row, text=f"[{kind_txt} · {size_txt}]", font=(FONT_FAMILY, 8), bg="#F8FAFC", fg=PALETTE["text_muted"]).pack(
                side=tk.LEFT, padx=8
            )
            FlatButton(
                row,
                text="移除",
                variant="danger",
                padx=8,
                pady=2,
                command=lambda n=it.name: (remove_custom_switch_item(n), self.refresh_switch_list()),
            ).pack(side=tk.RIGHT)

    def refresh_contents_list(self) -> None:
        for w in self.ct_list_frame.winfo_children():
            w.destroy()

        items = list_custom_contents_items()
        if not items:
            tk.Label(
                self.ct_list_frame,
                text="暂无自定义 contents 插件，点击右上角按钮导入（若不需要可跳过）。",
                font=(FONT_FAMILY, 8),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_muted"],
            ).pack(anchor=tk.W, pady=4)
            return

        for it in items:
            row = tk.Frame(self.ct_list_frame, bg="#F8FAFC", padx=8, pady=5)
            row.pack(fill=tk.X, pady=2)
            var = tk.BooleanVar(value=it.enabled)
            label_text = f"{it.title_id}  ({it.alias})" if it.alias else it.title_id
            ModernCheckbutton(
                row,
                text=label_text,
                variable=var,
                bg="#F8FAFC",
                command=lambda tid=it.title_id, v=var: set_custom_contents_meta(tid, enabled=v.get()),
            ).pack(side=tk.LEFT)

            badge_text = "系统后台模块 (boot2)" if it.is_boot2 else "Mod / 金手指"
            badge_bg = PALETTE["warn_bg"] if it.is_boot2 else PALETTE["badge_bg"]
            badge_fg = PALETTE["warn_fg"] if it.is_boot2 else PALETTE["badge_fg"]
            tk.Label(row, text=badge_text, font=(FONT_FAMILY, 8), bg=badge_bg, fg=badge_fg, padx=6, pady=1).pack(
                side=tk.LEFT, padx=8
            )
            FlatButton(
                row,
                text="移除",
                variant="danger",
                padx=8,
                pady=2,
                command=lambda tid=it.title_id: (remove_custom_contents_item(tid), self.refresh_contents_list()),
            ).pack(side=tk.RIGHT, padx=(4, 0))
            FlatButton(
                row,
                text="备注名",
                padx=8,
                pady=2,
                command=lambda tid=it.title_id, cur=it.alias: self._rename_content_alias(tid, cur),
            ).pack(side=tk.RIGHT)

    def _rename_content_alias(self, title_id: str, current_alias: str) -> None:
        alias = simpledialog.askstring(APP_NAME, f"为 {title_id} 设置备注名:", initialvalue=current_alias)
        if alias is not None:
            set_custom_contents_meta(title_id, alias=alias)
            self.refresh_contents_list()

    def refresh_payload_list(self) -> None:
        for w in self.pl_list_frame.winfo_children():
            w.destroy()

        items = list_custom_payload_items()
        if not items:
            tk.Label(
                self.pl_list_frame,
                text="暂无自定义 Payload，点击右上角“+ 添加 .bin”即可批量添加。",
                font=(FONT_FAMILY, 8),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_muted"],
            ).pack(anchor=tk.W, pady=4)
            return

        for it in items:
            row = tk.Frame(self.pl_list_frame, bg="#F8FAFC", padx=8, pady=5)
            row.pack(fill=tk.X, pady=2)
            var = tk.BooleanVar(value=it.enabled)
            ModernCheckbutton(
                row,
                text=it.name,
                variable=var,
                bg="#F8FAFC",
                command=lambda n=it.name, v=var: set_custom_payload_enabled(n, v.get()),
            ).pack(side=tk.LEFT)

            size_txt = f"{it.size_bytes / 1024:.0f} KB"
            tk.Label(row, text=f"[BIN · {size_txt}]", font=(FONT_FAMILY, 8), bg="#F8FAFC", fg=PALETTE["text_muted"]).pack(
                side=tk.LEFT, padx=8
            )
            FlatButton(
                row,
                text="移除",
                variant="danger",
                padx=8,
                pady=2,
                command=lambda n=it.name: (remove_custom_payload_item(n), self.refresh_payload_list()),
            ).pack(side=tk.RIGHT)

    def get_summary_text(self) -> str:
        sw_count = sum(1 for it in list_custom_switch_items() if it.enabled)
        ct_count = sum(1 for it in list_custom_contents_items() if it.enabled)
        pl_count = sum(1 for it in list_custom_payload_items() if it.enabled)
        return (
            f"switch 相册插件: {sw_count} 个 | "
            f"contents 插件: {ct_count} 个 | "
            f"Payload: {pl_count} 个"
        )
