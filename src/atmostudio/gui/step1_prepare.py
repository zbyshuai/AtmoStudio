# -*- coding: utf-8 -*-
"""Wizard Step 1: Check GitHub Releases, Pre-download to Cache, and Inspect TF Card."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, ttk
from typing import TYPE_CHECKING, Optional

from atmostudio.app_config import DEFAULT_REPOS, HEKATE_VARIANTS, RUNTIME_CACHE_DIR, save_settings
from atmostudio.github_client import ReleaseInfo
from atmostudio.gui.theme import FONT_FAMILY, PALETTE, Card, FlatButton
from atmostudio.tf_detector import TFCardReport, inspect_tf_card, list_candidate_drives

if TYPE_CHECKING:
    from atmostudio.gui.main_window import AtmoStudioApp


class Step1Prepare(tk.Frame):
    """Step 1: Compare latest official releases vs local TF card, and cache core packages."""

    def __init__(self, parent: tk.Widget, app: AtmoStudioApp) -> None:
        super().__init__(parent, bg=PALETTE["canvas_bg"])
        self.app = app
        self.tf_report: Optional[TFCardReport] = None
        self._build_ui()

    def _build_ui(self) -> None:
        # Prominent Top Comparison Banner
        self.cmp_banner = tk.Frame(
            self,
            bg="#EFF6FF",
            highlightbackground="#93C5FD",
            highlightthickness=2,
            padx=16,
            pady=10,
        )
        self.cmp_banner.pack(fill=tk.X, pady=(0, 12))

        self.lbl_cmp_title = tk.Label(
            self.cmp_banner,
            text="ℹ 请检查 GitHub 最新版本并识别本地 TF 卡，以对比是否需要更新",
            font=(FONT_FAMILY, 11, "bold"),
            bg="#EFF6FF",
            fg="#1D4ED8",
            anchor=tk.W,
            justify=tk.LEFT,
        )
        self.lbl_cmp_title.pack(fill=tk.X)

        self.lbl_cmp_detail = tk.Label(
            self.cmp_banner,
            text="对比结果会在此处高亮显示，无需查看底部日志。",
            font=(FONT_FAMILY, 9),
            bg="#EFF6FF",
            fg="#1E40AF",
            anchor=tk.W,
            justify=tk.LEFT,
        )
        self.lbl_cmp_detail.pack(fill=tk.X, pady=(3, 0))

        # Card A: Latest Official Releases & Cache
        ver_card = Card(
            self,
            title="1. 官方最新大气层核心组件",
            subtitle="优先读取本地缓存，可一键提前拉取核心包到 runtime/cache",
        )
        ver_card.pack(fill=tk.X, pady=(0, 12))

        grid = tk.Frame(ver_card.body, bg=PALETTE["card_bg"])
        grid.pack(fill=tk.X, pady=(0, 10))
        grid.columnconfigure(0, weight=1)

        headers = ["组件名称", "最新版本", "发布日期", "本地缓存状态"]
        for col, h in enumerate(headers):
            tk.Label(
                grid,
                text=h,
                font=(FONT_FAMILY, 8, "bold"),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_muted"],
            ).grid(row=0, column=col, sticky=tk.W, padx=(0, 18), pady=(0, 6))

        self.ver_labels: dict[str, tuple[tk.Label, tk.Label, tk.Label]] = {}
        for idx, key in enumerate(["atmosphere", "hekate", "sys_patch"], start=1):
            meta = DEFAULT_REPOS[key]
            tk.Label(
                grid,
                text=meta["name"],
                font=(FONT_FAMILY, 9, "bold"),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_primary"],
            ).grid(row=idx, column=0, sticky=tk.W, padx=(0, 18), pady=4)

            ver_lbl = tk.Label(
                grid,
                text="未获取",
                font=(FONT_FAMILY, 8, "bold"),
                bg=PALETTE["badge_bg"],
                fg=PALETTE["badge_fg"],
                padx=8,
                pady=2,
            )
            ver_lbl.grid(row=idx, column=1, sticky=tk.W, padx=(0, 18), pady=4)

            date_lbl = tk.Label(
                grid,
                text="—",
                font=(FONT_FAMILY, 9),
                bg=PALETTE["card_bg"],
                fg=PALETTE["text_muted"],
            )
            date_lbl.grid(row=idx, column=2, sticky=tk.W, padx=(0, 18), pady=4)

            cache_lbl = tk.Label(
                grid,
                text="未下载",
                font=(FONT_FAMILY, 8),
                bg="#F1F5F9",
                fg=PALETTE["text_secondary"],
                padx=8,
                pady=2,
            )
            cache_lbl.grid(row=idx, column=3, sticky=tk.W, pady=4)

            self.ver_labels[key] = (ver_lbl, date_lbl, cache_lbl)

        btn_row = tk.Frame(ver_card.body, bg=PALETTE["card_bg"])
        btn_row.pack(fill=tk.X)
        self.btn_refresh = FlatButton(
            btn_row,
            text="↻ 检查 GitHub 最新版本",
            command=self.app.on_fetch_releases,
            variant="dark",
            padx=14,
            pady=6,
        )
        self.btn_refresh.pack(side=tk.LEFT, padx=(0, 10))
        self.btn_cache = FlatButton(
            btn_row,
            text="⬇ 一键拉取最新核心包到缓存",
            command=self.app.on_prefetch_to_cache,
            variant="primary",
            padx=16,
            pady=6,
        )
        self.btn_cache.pack(side=tk.LEFT)

        # Hekate Language / Source selector
        hek_sel = tk.Frame(btn_row, bg=PALETTE["card_bg"])
        hek_sel.pack(side=tk.RIGHT)
        tk.Label(
            hek_sel,
            text="Hekate 版本:",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_secondary"],
        ).pack(side=tk.LEFT, padx=(0, 6))
        self._hek_label_to_key = {v["label"]: k for k, v in HEKATE_VARIANTS.items()}
        cur_var = self.app.settings.get("hekate_variant", "sc")
        cur_label = HEKATE_VARIANTS.get(cur_var, HEKATE_VARIANTS["sc"])["label"]
        self.var_hek_label = tk.StringVar(value=cur_label)
        self.combo_hek = ttk.Combobox(
            hek_sel,
            textvariable=self.var_hek_label,
            values=list(self._hek_label_to_key.keys()),
            state="readonly",
            width=20,
            style="Modern.TCombobox",
        )
        self.combo_hek.pack(side=tk.LEFT)
        self.combo_hek.bind("<<ComboboxSelected>>", self._on_hekate_variant_changed)

        # Card B: Local TF Card Reference
        tf_card = Card(
            self,
            title="2. 查看我的 TF 卡当前版本（可选参考）",
            subtitle="插卡即可对比是否需要更新；此路径会自动带入第 5 步",
        )
        tf_card.pack(fill=tk.X, pady=(0, 12))

        tf_row = tk.Frame(tf_card.body, bg=PALETTE["card_bg"])
        tf_row.pack(fill=tk.X, pady=(0, 8))
        tk.Label(
            tf_row,
            text="TF 卡路径",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["card_bg"],
            fg=PALETTE["text_secondary"],
        ).pack(side=tk.LEFT, padx=(0, 10))

        self.var_tf_path = tk.StringVar()
        self.var_tf_path.trace_add("write", lambda *_a: self.app.set_shared_tf_path(self.var_tf_path.get().strip()))
        self.combo_tf = ttk.Combobox(tf_row, textvariable=self.var_tf_path, style="Modern.TCombobox")
        self.combo_tf.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        FlatButton(tf_row, text="扫描盘符", command=self.refresh_drive_list, padx=10, pady=5).pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(tf_row, text="浏览...", command=self._choose_tf_dir, padx=10, pady=5).pack(side=tk.LEFT, padx=(0, 6))
        FlatButton(tf_row, text="识别版本", command=self.inspect_current_tf, variant="dark", padx=12, pady=5).pack(side=tk.LEFT)

        self.banner_frame = tk.Frame(tf_card.body, bg="#F8FAFC", padx=12, pady=8)
        self.banner_frame.pack(fill=tk.X)
        self.lbl_summary = tk.Label(
            self.banner_frame,
            text="若当前未插卡也没关系，可直接点击右下角“下一步”先制作整合包。",
            font=(FONT_FAMILY, 8),
            bg="#F8FAFC",
            fg=PALETTE["text_secondary"],
            justify=tk.LEFT,
            anchor=tk.W,
        )
        self.lbl_summary.pack(fill=tk.X)

        # Wizard Navigation Bar
        nav_bar = tk.Frame(self, bg=PALETTE["canvas_bg"])
        nav_bar.pack(fill=tk.X, pady=(4, 0))
        FlatButton(
            nav_bar,
            text="下一步：自定义插件 →",
            command=lambda: self.app.go_step("step2"),
            variant="primary",
            padx=20,
            pady=8,
        ).pack(side=tk.RIGHT)

    def _on_hekate_variant_changed(self, _event: tk.Event) -> None:
        key = self._hek_label_to_key.get(self.var_hek_label.get(), "sc")
        self.app.settings["hekate_variant"] = key
        save_settings(self.app.settings)
        self.app.log(f"已切换 Hekate 来源: {self.var_hek_label.get()}，正在刷新版本...")
        self.app.on_fetch_releases()

    def get_hekate_variant(self) -> str:
        return self._hek_label_to_key.get(self.var_hek_label.get(), "sc")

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
                text=f"⚠ 路径 {report.root} 未检测到 atmosphere / bootloader / Nintendo 目录，请确认是否为 Switch TF 卡。",
                bg=PALETTE["warn_bg"],
                fg=PALETTE["warn_fg"],
            )
            self._refresh_comparison_banner()
            return

        sp_text = report.sys_patch.version
        if report.has_legacy_sigpatches and not report.sys_patch.installed:
            sp_text = "旧版 sigpatches"

        lines = [
            f"✓ 已识别 TF 卡 ({report.root})：Atmosphère {report.atmosphere.version}  |  Hekate {report.hekate.version}  |  sys-patch {sp_text}",
            f"• 个人内容：contents {report.contents_count} 项 | switch {report.switch_nro_count} 个 .nro | "
            f"hosts ({'有' if report.has_atmo_hosts else '无'}) | config ({'有' if report.has_atmo_config else '无'})",
        ]
        self.banner_frame.configure(bg=PALETTE["success_bg"])
        self.lbl_summary.configure(text="\n".join(lines), bg=PALETTE["success_bg"], fg=PALETTE["success_fg"])
        self.app.log(f"Step 1 TF 卡识别: AMS={report.atmosphere.version}, Hekate={report.hekate.version}, sys-patch={sp_text}")
        self._refresh_comparison_banner()

    def _is_component_cached(self, info: ReleaseInfo) -> bool:
        if not info.main_asset:
            return False
        target_dir = RUNTIME_CACHE_DIR / f"{info.key}_{info.tag_name}"
        main_p = target_dir / info.main_asset.name
        main_ok = main_p.is_file() and (info.main_asset.size <= 0 or main_p.stat().st_size == info.main_asset.size)
        if not main_ok:
            return False
        if info.extra_asset:
            extra_p = target_dir / info.extra_asset.name
            if not (extra_p.is_file() and (info.extra_asset.size <= 0 or extra_p.stat().st_size == info.extra_asset.size)):
                return False
        return True

    def update_release_display(self, releases: dict[str, ReleaseInfo]) -> None:
        for key, info in releases.items():
            if key in self.ver_labels:
                ver_lbl, date_lbl, cache_lbl = self.ver_labels[key]
                ver_lbl.configure(text=info.tag_name)
                date_lbl.configure(text=info.published_at or "—")
                if self._is_component_cached(info):
                    cache_lbl.configure(text="✓ 已缓存", bg=PALETTE["success_bg"], fg=PALETTE["success_fg"])
                else:
                    cache_lbl.configure(text="未下载", bg="#F1F5F9", fg=PALETTE["text_secondary"])
        self._refresh_comparison_banner()

    @staticmethod
    def _norm_ver(ver: str) -> str:
        return ver.strip().lstrip("vV")

    def _set_cmp_banner(self, bg: str, border: str, title_fg: str, detail_fg: str, title: str, detail: str) -> None:
        self.cmp_banner.configure(bg=bg, highlightbackground=border)
        self.lbl_cmp_title.configure(text=title, bg=bg, fg=title_fg)
        self.lbl_cmp_detail.configure(text=detail, bg=bg, fg=detail_fg)

    def _refresh_comparison_banner(self) -> None:
        rels = self.app.releases
        rep = self.tf_report
        has_rels = all(k in rels for k in ("atmosphere", "hekate", "sys_patch"))
        has_tf = rep is not None and rep.is_valid_switch_sd

        if not has_rels and not has_tf:
            self._set_cmp_banner(
                bg="#EFF6FF",
                border="#93C5FD",
                title_fg="#1D4ED8",
                detail_fg="#1E40AF",
                title="ℹ 请点击“检查 GitHub 最新版本”并识别本地 TF 卡",
                detail="版本对比结果会在此处高亮显示，方便决定是否需要更新。",
            )
            return

        if has_rels and not has_tf:
            self._set_cmp_banner(
                bg="#EFF6FF",
                border="#93C5FD",
                title_fg="#1D4ED8",
                detail_fg="#1E40AF",
                title="ℹ 已获取最新官方版本，请插入并识别 TF 卡以进行版本对比",
                detail=f"最新官方版本：AMS {rels['atmosphere'].tag_name}  |  Hekate {rels['hekate'].tag_name}  |  sys-patch {rels['sys_patch'].tag_name}",
            )
            return

        if has_tf and not has_rels:
            sp_cur = "旧版 sigpatches" if (rep.has_legacy_sigpatches and not rep.sys_patch.installed) else rep.sys_patch.version
            self._set_cmp_banner(
                bg="#EFF6FF",
                border="#93C5FD",
                title_fg="#1D4ED8",
                detail_fg="#1E40AF",
                title="ℹ 已识别 TF 卡当前版本，请点击“检查 GitHub 最新版本”进行对比",
                detail=f"TF 卡当前版本：AMS {rep.atmosphere.version}  |  Hekate {rep.hekate.version}  |  sys-patch {sp_cur}",
            )
            return

        # Both GitHub releases and valid TF card are available: compare them!
        sp_cur = "旧版 sigpatches" if (rep.has_legacy_sigpatches and not rep.sys_patch.installed) else rep.sys_patch.version
        pairs = [
            ("Atmosphère", rep.atmosphere.version, rels["atmosphere"].tag_name),
            ("Hekate", rep.hekate.version, rels["hekate"].tag_name),
            ("sys-patch", sp_cur, rels["sys_patch"].tag_name),
        ]

        diffs: list[str] = []
        detail_parts: list[str] = []
        for name, cur_v, latest_v in pairs:
            if self._norm_ver(cur_v) == self._norm_ver(latest_v):
                detail_parts.append(f"{name}: {cur_v} (✓最新)")
            else:
                diffs.append(f"{name} ({cur_v} → {latest_v})")
                detail_parts.append(f"{name}: {cur_v} → 最新 {latest_v}")

        if not diffs:
            self._set_cmp_banner(
                bg="#DCFCE7",
                border="#16A34A",
                title_fg="#14532D",
                detail_fg="#166534",
                title="✅ TF 卡版本与官方最新版完全一致，无需更新！",
                detail="  |  ".join(detail_parts),
            )
        else:
            self._set_cmp_banner(
                bg="#FFF7ED",
                border="#EA580C",
                title_fg="#9A3412",
                detail_fg="#C2410C",
                title=f"🚀 发现 {len(diffs)} 项可更新版本！建议拉取缓存并进入下一步",
                detail="  |  ".join(detail_parts),
            )

    def set_busy(self, busy: bool) -> None:
        state = tk.DISABLED if busy else tk.NORMAL
        self.btn_refresh.configure(state=state)
        self.btn_cache.configure(state=state)
