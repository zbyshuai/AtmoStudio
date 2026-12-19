# -*- coding: utf-8 -*-
"""Main application window: 5-step freely-navigable guided wizard with Icon 1 and Dark Console."""

from __future__ import annotations

import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk
from typing import Optional

from PIL import Image, ImageTk

from atmostudio import APP_NAME, APP_VERSION
from atmostudio.app_config import ASSETS_DIR, DEFAULT_REPOS, RUNTIME_LOG_DIR, ensure_runtime_dirs, load_settings, save_settings
from atmostudio.github_client import (
    ReleaseInfo,
    download_asset,
    fetch_all_releases_concurrent,
    load_releases_cache,
    save_releases_cache,
)
from atmostudio.gui.step1_prepare import Step1Prepare
from atmostudio.gui.step2_plugins import Step2Plugins
from atmostudio.gui.step3_style import Step3Style
from atmostudio.gui.step4_build import Step4Build
from atmostudio.gui.step5_update import Step5Update
from atmostudio.gui.tab_credits import CreditsTab
from atmostudio.gui.tab_settings import SettingsTab
from atmostudio.gui.theme import (
    FONT_FAMILY,
    FONT_MONO,
    PALETTE,
    center_window,
    configure_ttk_styles,
)
from atmostudio.packager import build_pure_pack, update_tf_from_pack_zip


class AtmoStudioApp:
    """Main Tkinter 5-step wizard application for AtmoStudio."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(f"{APP_NAME} v{APP_VERSION} - Switch 大气层引导式整合与更新工作台")
        self.root.minsize(960, 740)
        self.root.configure(bg=PALETTE["canvas_bg"])
        center_window(self.root, 1040, 800)

        ensure_runtime_dirs()
        configure_ttk_styles(self.root)

        self.settings = load_settings()
        self.releases: dict[str, ReleaseInfo] = {}
        self.shared_state: dict[str, str] = {"tf_path": "", "last_pack_zip": ""}
        self.visited_steps: set[str] = {"step1"}
        self.is_busy = False

        self._brand_photo: Optional[ImageTk.PhotoImage] = None
        self._window_icon_photo: Optional[ImageTk.PhotoImage] = None
        self._log_file = RUNTIME_LOG_DIR / f"atmostudio_{datetime.now().strftime('%Y%m%d')}.log"

        self._nav_buttons: dict[str, tuple[tk.Frame, tk.Frame, tk.Label, tk.Label]] = {}
        self._pages: dict[str, tk.Frame] = {}
        self._page_titles: dict[str, tuple[str, str]] = {
            "step1": ("第 1 步：版本检查与缓存准备", "对比官方最新版与本地 TF 卡版本，可一键提前缓存核心包"),
            "step2": ("第 2 步：自定义插件（可选）", "自由添加初始 switch 相册插件与 atmosphere/contents 插件"),
            "step3": ("第 3 步：自定义风格（可选）", "自定义启动菜单图标、文案、背景图与开机画面"),
            "step4": ("第 4 步：打包整合包", "确认配置汇总并生成整合包，完成后可选择退出或更新 TF 卡"),
            "step5": ("第 5 步：TF 卡安全更新", "选择整合包 ZIP 并精准勾选更新内容，彻底保护个人配置"),
            "credits": ("特别鸣谢与开源致谢", "向所有上游开源固件、引导器与自制软件作者致敬"),
            "settings": ("代理与缓存设置", "配置 Clash 代理、清理下载缓存或打开 runtime 目录"),
        }

        self._build_ui()
        self._apply_window_icon()
        self.go_step("step1")
        self._load_cached_releases_on_startup()
        self.step1.refresh_drive_list()

    def _apply_window_icon(self) -> None:
        ico_path = ASSETS_DIR / "atmostudio.ico"
        png_path = ASSETS_DIR / "atmostudio.png"
        try:
            if png_path.is_file():
                full_img = Image.open(png_path)
                self._window_icon_photo = ImageTk.PhotoImage(full_img)
                self.root.iconphoto(True, self._window_icon_photo)
                brand_img = full_img.resize((32, 32), Image.Resampling.LANCZOS)
                self._brand_photo = ImageTk.PhotoImage(brand_img)
                self._brand_icon_lbl.configure(image=self._brand_photo)
            if ico_path.is_file():
                self.root.iconbitmap(str(ico_path))
                self._set_win32_taskbar_icon(ico_path)
        except Exception:
            pass

    def _set_win32_taskbar_icon(self, ico_path: Path) -> None:
        try:
            import ctypes

            self.root.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            hicon_big = ctypes.windll.user32.LoadImageW(None, str(ico_path), 1, 256, 256, 0x0010)
            hicon_small = ctypes.windll.user32.LoadImageW(None, str(ico_path), 1, 32, 32, 0x0010)
            if hicon_big:
                ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, hicon_big)
            if hicon_small:
                ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, hicon_small)
        except Exception:
            pass

    def _build_ui(self) -> None:
        shell = tk.Frame(self.root, bg=PALETTE["canvas_bg"])
        shell.pack(fill=tk.BOTH, expand=True)

        # ---- Left Wizard Stepper Sidebar ----
        sidebar = tk.Frame(shell, bg=PALETTE["sidebar_bg"], width=230)
        sidebar.pack(side=tk.LEFT, fill=tk.Y)
        sidebar.pack_propagate(False)

        stripe = tk.Frame(sidebar, height=4, bg=PALETTE["sidebar_bg"])
        stripe.pack(fill=tk.X)
        tk.Frame(stripe, bg=PALETTE["accent_blue"], height=4).pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tk.Frame(stripe, bg=PALETTE["accent_red"], height=4).pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        brand = tk.Frame(sidebar, bg=PALETTE["sidebar_bg"], padx=18, pady=18)
        brand.pack(fill=tk.X)
        brand_row = tk.Frame(brand, bg=PALETTE["sidebar_bg"])
        brand_row.pack(fill=tk.X)
        self._brand_icon_lbl = tk.Label(brand_row, bg=PALETTE["sidebar_bg"])
        self._brand_icon_lbl.pack(side=tk.LEFT, padx=(0, 10))
        title_col = tk.Frame(brand_row, bg=PALETTE["sidebar_bg"])
        title_col.pack(side=tk.LEFT)
        tk.Label(title_col, text=APP_NAME, font=(FONT_FAMILY, 14, "bold"), bg=PALETTE["sidebar_bg"], fg="#FFFFFF").pack(anchor=tk.W)
        tk.Label(title_col, text="引导式整合工作台", font=(FONT_FAMILY, 8), bg=PALETTE["sidebar_bg"], fg=PALETTE["accent_blue"]).pack(anchor=tk.W)

        tk.Label(
            sidebar,
            text="制作与更新向导（点击可随时跳转）",
            font=(FONT_FAMILY, 8),
            bg=PALETTE["sidebar_bg"],
            fg=PALETTE["sidebar_muted"],
            padx=18,
            pady=4,
        ).pack(anchor=tk.W)

        nav_container = tk.Frame(sidebar, bg=PALETTE["sidebar_bg"], pady=4)
        nav_container.pack(fill=tk.X)

        step_defs = [
            ("step1", "01", "版本检查与准备"),
            ("step2", "02", "自定义插件"),
            ("step3", "03", "自定义风格"),
            ("step4", "04", "打包整合包"),
            ("step5", "05", "TF 卡安全更新"),
        ]
        for key, num, title in step_defs:
            row = tk.Frame(nav_container, bg=PALETTE["sidebar_bg"], cursor="hand2")
            row.pack(fill=tk.X, pady=2)
            indicator = tk.Frame(row, bg=PALETTE["sidebar_bg"], width=4)
            indicator.pack(side=tk.LEFT, fill=tk.Y)
            badge = tk.Label(
                row,
                text=num,
                font=(FONT_FAMILY, 8, "bold"),
                bg="#1E293B",
                fg=PALETTE["sidebar_text"],
                width=3,
                pady=3,
            )
            badge.pack(side=tk.LEFT, padx=(12, 8), pady=9)
            lbl = tk.Label(
                row,
                text=title,
                font=(FONT_FAMILY, 10),
                bg=PALETTE["sidebar_bg"],
                fg=PALETTE["sidebar_text"],
                anchor=tk.W,
                pady=9,
            )
            lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

            for widget in (row, indicator, badge, lbl):
                widget.bind("<Button-1>", lambda _e, k=key: self.go_step(k))
                widget.bind("<Enter>", lambda _e, k=key: self._on_nav_hover(k, True))
                widget.bind("<Leave>", lambda _e, k=key: self._on_nav_hover(k, False))
            self._nav_buttons[key] = (row, indicator, badge, lbl)

        # Bottom credits & settings links + version footer
        footer = tk.Frame(sidebar, bg=PALETTE["sidebar_bg"], padx=14, pady=14)
        footer.pack(side=tk.BOTTOM, fill=tk.X)

        cred_row = tk.Frame(footer, bg="#1E293B", cursor="hand2", padx=10, pady=8)
        cred_row.pack(fill=tk.X, pady=(0, 6))
        cred_lbl = tk.Label(
            cred_row,
            text="❤  特别鸣谢",
            font=(FONT_FAMILY, 9),
            bg="#1E293B",
            fg="#FDA4AF",
            cursor="hand2",
        )
        cred_lbl.pack(anchor=tk.W)
        for w in (cred_row, cred_lbl):
            w.bind("<Button-1>", lambda _e: self.go_step("credits"))

        set_row = tk.Frame(footer, bg="#1E293B", cursor="hand2", padx=10, pady=8)
        set_row.pack(fill=tk.X, pady=(0, 12))
        set_lbl = tk.Label(
            set_row,
            text="⚙  代理与缓存设置",
            font=(FONT_FAMILY, 9),
            bg="#1E293B",
            fg=PALETTE["sidebar_text"],
            cursor="hand2",
        )
        set_lbl.pack(anchor=tk.W)
        for w in (set_row, set_lbl):
            w.bind("<Button-1>", lambda _e: self.go_step("settings"))

        tk.Label(footer, text=f"Version {APP_VERSION}", font=(FONT_FAMILY, 8, "bold"), bg=PALETTE["sidebar_bg"], fg=PALETTE["sidebar_text"]).pack(anchor=tk.W, padx=4)
        tk.Label(footer, text="Runtime Isolated Mode", font=(FONT_FAMILY, 8), bg=PALETTE["sidebar_bg"], fg=PALETTE["sidebar_muted"]).pack(anchor=tk.W, padx=4, pady=(2, 0))

        # ---- Right Main Area ----
        right = tk.Frame(shell, bg=PALETTE["canvas_bg"])
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        topbar = tk.Frame(
            right,
            bg=PALETTE["card_bg"],
            highlightbackground=PALETTE["card_border"],
            highlightthickness=1,
            padx=20,
            pady=12,
        )
        topbar.pack(fill=tk.X)

        self.lbl_page_title = tk.Label(topbar, text="", font=(FONT_FAMILY, 12, "bold"), bg=PALETTE["card_bg"], fg=PALETTE["text_primary"])
        self.lbl_page_title.pack(anchor=tk.W)
        self.lbl_page_sub = tk.Label(topbar, text="", font=(FONT_FAMILY, 8), bg=PALETTE["card_bg"], fg=PALETTE["text_muted"])
        self.lbl_page_sub.pack(anchor=tk.W)

        self.content_area = tk.Frame(right, bg=PALETTE["canvas_bg"], padx=18, pady=12)
        self.content_area.pack(fill=tk.BOTH, expand=True)

        self.step1 = Step1Prepare(self.content_area, self)
        self.step2 = Step2Plugins(self.content_area, self)
        self.step3 = Step3Style(self.content_area, self)
        self.step4 = Step4Build(self.content_area, self)
        self.step5 = Step5Update(self.content_area, self)
        self.tab_credits = CreditsTab(self.content_area, self)
        self.tab_settings = SettingsTab(self.content_area, self)

        self._pages = {
            "step1": self.step1,
            "step2": self.step2,
            "step3": self.step3,
            "step4": self.step4,
            "step5": self.step5,
            "credits": self.tab_credits,
            "settings": self.tab_settings,
        }

        # Bottom Console Drawer
        console_wrap = tk.Frame(right, bg=PALETTE["canvas_bg"])
        console_wrap.pack(fill=tk.X, padx=18, pady=(0, 12))

        console_card = tk.Frame(console_wrap, bg=PALETTE["console_bg"], highlightbackground="#1E293B", highlightthickness=1)
        console_card.pack(fill=tk.X)

        prog_bar_row = tk.Frame(console_card, bg="#111827", padx=12, pady=5)
        prog_bar_row.pack(fill=tk.X)
        self.status_var = tk.StringVar(value="就绪 - 请从第 1 步开始检查版本或直接进入下一步")
        tk.Label(prog_bar_row, textvariable=self.status_var, font=(FONT_FAMILY, 8), bg="#111827", fg="#E2E8F0").pack(side=tk.LEFT)
        self.progress = ttk.Progressbar(prog_bar_row, mode="determinate", length=220, style="Modern.Horizontal.TProgressbar")
        self.progress.pack(side=tk.RIGHT)

        self.log_text = scrolledtext.ScrolledText(
            console_card,
            height=5,
            state=tk.DISABLED,
            font=(FONT_MONO, 9),
            bg=PALETTE["console_bg"],
            fg=PALETTE["console_fg"],
            insertbackground="#FFFFFF",
            relief=tk.FLAT,
            bd=0,
            padx=10,
            pady=5,
        )
        self.log_text.pack(fill=tk.X)

    # ------------------------------------------------------------------
    # Wizard Navigation & State
    # ------------------------------------------------------------------
    def set_shared_tf_path(self, path: str) -> None:
        self.shared_state["tf_path"] = path

    def go_step(self, key: str) -> None:
        self._active_page = key
        if key.startswith("step"):
            self.visited_steps.add(key)

        for page in self._pages.values():
            page.pack_forget()
        self._pages[key].pack(fill=tk.BOTH, expand=True)

        if key == "step1" and self.releases:
            self.step1.update_release_display(self.releases)
        elif key == "step4":
            self.step4.refresh_summary()
        elif key == "step5":
            self.step5.on_enter_step()

        title, sub = self._page_titles[key]
        self.lbl_page_title.configure(text=title)
        self.lbl_page_sub.configure(text=sub)

        step_nums = {"step1": "01", "step2": "02", "step3": "03", "step4": "04", "step5": "05"}
        for k, (row, indicator, badge, lbl) in self._nav_buttons.items():
            if k == key:
                row.configure(bg=PALETTE["sidebar_hover"])
                indicator.configure(bg=PALETTE["accent_blue"])
                badge.configure(bg=PALETTE["accent_blue"], fg="#FFFFFF", text=step_nums[k])
                lbl.configure(bg=PALETTE["sidebar_hover"], fg="#FFFFFF", font=(FONT_FAMILY, 10, "bold"))
            else:
                row.configure(bg=PALETTE["sidebar_bg"])
                indicator.configure(bg=PALETTE["sidebar_bg"])
                is_visited = k in self.visited_steps
                badge.configure(
                    bg="#1E293B",
                    fg=PALETTE["accent_blue"] if is_visited else PALETTE["sidebar_muted"],
                    text="✓" if is_visited else step_nums[k],
                )
                lbl.configure(bg=PALETTE["sidebar_bg"], fg=PALETTE["sidebar_text"], font=(FONT_FAMILY, 10))

    def _on_nav_hover(self, key: str, entering: bool) -> None:
        if getattr(self, "_active_page", "") == key:
            return
        row, indicator, _badge, lbl = self._nav_buttons[key]
        bg = PALETTE["sidebar_hover"] if entering else PALETTE["sidebar_bg"]
        row.configure(bg=bg)
        indicator.configure(bg=bg)
        lbl.configure(bg=bg)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _load_cached_releases_on_startup(self) -> None:
        cached, updated_at = load_releases_cache()
        if cached:
            self.releases = cached
            self.step1.update_release_display(cached)
            self.set_status(f"已加载本地版本缓存（上次检查: {updated_at}）")
            self.log(f"已加载本地 Release 缓存（上次检查: {updated_at}）。")

    def log(self, msg: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{stamp}] {msg}"
        try:
            with self._log_file.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

        def _append() -> None:
            self.log_text.configure(state=tk.NORMAL)
            self.log_text.insert(tk.END, line + "\n")
            self.log_text.see(tk.END)
            self.log_text.configure(state=tk.DISABLED)

        self.root.after(0, _append)

    def set_status(self, text: str, progress_pct: Optional[float] = None) -> None:
        def _upd() -> None:
            self.status_var.set(text)
            if progress_pct is not None:
                self.progress["value"] = max(0.0, min(100.0, progress_pct))

        self.root.after(0, _upd)

    def _set_busy(self, busy: bool) -> None:
        self.is_busy = busy
        self.root.after(0, lambda: self.step1.set_busy(busy))
        self.root.after(0, lambda: self.step4.set_busy(busy))
        self.root.after(0, lambda: self.step5.set_busy(busy))

    def _sync_settings_from_ui(self) -> None:
        self.settings["proxy_mode"] = self.tab_settings.var_proxy_mode.get()
        self.settings["http_proxy"] = self.tab_settings.var_proxy.get().strip()
        self.settings["github_token"] = self.tab_settings.var_token.get().strip()
        self.settings["hekate_variant"] = self.step1.get_hekate_variant()
        self.settings["output_dir"] = self.step4.var_output_dir.get().strip()
        self.settings["custom_boot"] = self.step3.get_boot_config()

    def _get_effective_proxy(self) -> str:
        if self.settings.get("proxy_mode", "system") == "manual":
            return self.settings.get("http_proxy", "").strip()
        return ""

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def on_save_settings(self) -> None:
        self._sync_settings_from_ui()
        save_settings(self.settings)
        self.log("设置已保存至 runtime/config/settings.json。")
        messagebox.showinfo(APP_NAME, "设置已保存！")

    def on_fetch_releases(self) -> None:
        if self.is_busy:
            return
        self._sync_settings_from_ui()
        self._set_busy(True)
        self.set_status("正在并发检查 GitHub 最新版本（ETag 校验）...", 15)
        self.log("开始并发检查 GitHub Releases (3 路并发)...")

        def worker() -> None:
            try:
                proxy = self._get_effective_proxy()
                token = self.settings.get("github_token", "")
                results = fetch_all_releases_concurrent(
                    keys=["atmosphere", "hekate", "sys_patch"],
                    http_proxy=proxy,
                    cached_releases=self.releases,
                    hekate_variant=self.settings.get("hekate_variant", "sc"),
                    github_token=token,
                )
                used_web = False
                for key, info in results.items():
                    if info.via_web_fallback:
                        used_web = True
                        state_note = "已自动切换免限流通道"
                    elif info.from_cache:
                        state_note = "命中缓存(无更新)"
                    else:
                        state_note = "已更新"
                    self.log(f"  {info.display_name}: {info.tag_name} [{state_note}]")

                self.releases = results
                save_releases_cache(results)
                self.root.after(0, lambda: self.step1.update_release_display(results))
                status_msg = "版本检查完成（已自动绕过 API 限流）" if used_web else "版本检查完成（已缓存至 runtime/cache）"
                self.set_status(status_msg, 100)
                self.log("版本检查完成并已更新本地缓存。")
            except Exception as exc:
                self.log(f"[错误] 获取版本失败: {exc}")
                if len(self.releases) == 3:
                    self.set_status("网络暂时受限，已保留本地缓存版本（可直接继续打包）", 100)
                    self.log("提示：网络请求失败，但本地已有完整版本缓存，可继续下一步打包。")
                else:
                    self.set_status("无法连接 GitHub，请确认 Clash 代理已开启（或前往「代理与缓存设置」检查）", 0)
            finally:
                self._set_busy(False)

        threading.Thread(target=worker, daemon=True).start()

    def _download_all_concurrent(self, rels: dict[str, ReleaseInfo], proxy: str) -> dict[str, tuple[Path, Optional[Path]]]:
        """Download atmosphere (+fusee), hekate, and sys_patch concurrently with aggregated progress."""
        total_bytes = 0
        for key in ("atmosphere", "hekate", "sys_patch"):
            info = rels[key]
            if not info.main_asset:
                raise RuntimeError(f"{info.display_name} ({info.tag_name}) 未找到匹配的压缩包资源")
            total_bytes += info.main_asset.size or 0
            if info.extra_asset:
                total_bytes += info.extra_asset.size or 0

        progress_lock = threading.Lock()
        bytes_map: dict[str, int] = {}

        def _make_cb(label: str):
            def _cb(done: int, _total: int) -> None:
                with progress_lock:
                    bytes_map[label] = done
                    if total_bytes > 0:
                        overall = sum(bytes_map.values())
                        pct = min(99.0, overall * 100.0 / total_bytes)
                        self.set_status(f"并发高速下载核心包中... ({pct:.0f}%)", pct)
            return _cb

        def _dl_one(key: str) -> tuple[Path, Optional[Path]]:
            info = rels[key]
            self.log(f"开始下载 {info.main_asset.name} ...")
            main_p = download_asset(
                info.main_asset,
                tag_name=f"{info.key}_{info.tag_name}",
                http_proxy=proxy,
                progress_cb=_make_cb(f"{key}_main"),
            )
            extra_p: Optional[Path] = None
            if info.extra_asset:
                extra_p = download_asset(
                    info.extra_asset,
                    tag_name=f"{info.key}_{info.tag_name}",
                    http_proxy=proxy,
                    progress_cb=_make_cb(f"{key}_extra"),
                )
            return main_p, extra_p

        out: dict[str, tuple[Path, Optional[Path]]] = {}
        with ThreadPoolExecutor(max_workers=3) as pool:
            futs = {pool.submit(_dl_one, k): k for k in ("atmosphere", "hekate", "sys_patch")}
            for fut in as_completed(futs):
                k = futs[fut]
                out[k] = fut.result()
        return out

    def on_prefetch_to_cache(self) -> None:
        if self.is_busy:
            return
        self._sync_settings_from_ui()
        self._set_busy(True)
        self.set_status("正在并发拉取最新核心包到缓存...", 5)

        def worker() -> None:
            try:
                proxy = self._get_effective_proxy()
                rels = self._ensure_releases_sync()
                self._download_all_concurrent(rels, proxy)
                self.root.after(0, lambda: self.step1.update_release_display(rels))
                self.set_status("核心包已全部缓存至 runtime/cache！", 100)
                self.log("所有核心包已并发缓存完成，可放心进入下一步。")
            except Exception as exc:
                self.log(f"[错误] 拉取缓存失败: {exc}")
                self.set_status("拉取失败", 0)
                self.root.after(0, lambda e=exc: messagebox.showerror(APP_NAME, f"拉取缓存失败:\n{e}"))
            finally:
                self._set_busy(False)

        threading.Thread(target=worker, daemon=True).start()

    def _ensure_releases_sync(self) -> dict[str, ReleaseInfo]:
        if len(self.releases) == 3:
            return self.releases
        proxy = self._get_effective_proxy()
        token = self.settings.get("github_token", "")
        self.log("正在并发查询 3 个核心仓库最新版本...")
        results = fetch_all_releases_concurrent(
            keys=["atmosphere", "hekate", "sys_patch"],
            http_proxy=proxy,
            cached_releases=self.releases,
            hekate_variant=self.settings.get("hekate_variant", "sc"),
            github_token=token,
        )
        self.releases = results
        save_releases_cache(results)
        self.root.after(0, lambda: self.step1.update_release_display(results))
        return results

    def on_build_pure_pack(self) -> None:
        if self.is_busy:
            return
        self._sync_settings_from_ui()
        save_settings(self.settings)
        self._set_busy(True)
        self.set_status("开始打包整合包...", 5)

        def worker() -> None:
            try:
                proxy = self._get_effective_proxy()
                rels = self._ensure_releases_sync()

                downloaded = self._download_all_concurrent(rels, proxy)
                ams_zip, fusee_bin = downloaded["atmosphere"]
                hek_zip, _ = downloaded["hekate"]
                sp_zip = downloaded["sys_patch"][0] if self.step4.var_include_syspatch.get() else None

                self.set_status("正在解压并组装整合包...", 85)
                versions = {k: v.tag_name for k, v in rels.items()}
                pack_dir, zip_out = build_pure_pack(
                    output_base_dir=Path(self.step4.var_output_dir.get()),
                    versions=versions,
                    atmosphere_zip=ams_zip,
                    fusee_bin=fusee_bin,
                    hekate_zip=hek_zip,
                    sys_patch_zip=sp_zip,
                    create_payload_bin=self.step4.var_gen_payload.get(),
                    create_hekate_ipl=self.step4.var_gen_ipl.get(),
                    create_hosts_block=self.step4.var_gen_hosts.get(),
                    hosts_emummc_only=self.step4.var_hosts_emummc_only.get(),
                    create_zip_archive=self.step4.var_gen_zip.get(),
                    include_custom_boot=self.step3.var_mix_boot.get(),
                    custom_boot_cfg=self.settings.get("custom_boot"),
                    include_custom_switch=True,
                    include_custom_contents=True,
                    include_custom_payloads=True,
                    include_custom_configs=True,
                    log=self.log,
                )
                if zip_out:
                    self.shared_state["last_pack_zip"] = str(zip_out)
                self.root.after(0, lambda: self.step1.update_release_display(rels))
                self.root.after(0, lambda: self.step4.show_build_result(pack_dir, zip_out))
                self.set_status("整合包打包完成！可在下方选择退出或更新 TF 卡", 100)
            except Exception as exc:
                self.log(f"[错误] 打包失败: {exc}")
                self.set_status("打包失败", 0)
                self.root.after(0, lambda e=exc: messagebox.showerror(APP_NAME, f"打包失败:\n{e}"))
            finally:
                self._set_busy(False)

        threading.Thread(target=worker, daemon=True).start()

    def on_update_tf_from_zip(self) -> None:
        if self.is_busy:
            return
        zip_str = self.step5.var_zip_path.get().strip()
        if not zip_str or not Path(zip_str).is_file():
            messagebox.showwarning(APP_NAME, "请先选择一个有效的整合包 .zip 文件！")
            return
        pack_zip = Path(zip_str)

        tf_str = self.step5.var_tf_path.get().strip()
        if not tf_str or not Path(tf_str).is_dir():
            messagebox.showwarning(APP_NAME, "请先选择有效的 TF 卡根目录！")
            return
        tf_root = Path(tf_str)

        selection = self.step5.get_selection()
        if not any(
            [
                selection.update_atmo_core,
                selection.update_hekate_core,
                selection.update_sys_patch,
                selection.update_payloads,
                selection.update_boot_style,
                selection.update_switch_apps,
                selection.update_other_contents,
                selection.update_hosts,
                selection.update_configs,
            ]
        ):
            messagebox.showwarning(APP_NAME, "请至少勾选一项要更新的内容！")
            return

        if not messagebox.askyesno(
            APP_NAME,
            f"确认使用以下整合包更新 TF 卡？\n\n整合包: {pack_zip.name}\n目标 TF 卡: {tf_root}\n\n"
            "未勾选的目录（如原有配置、hosts、插件等）将严格保持原样。",
        ):
            return

        self._set_busy(True)
        self.set_status("正在安全更新 TF 卡（请勿拔卡）...", 25)

        def worker() -> None:
            try:
                backup_path, updated_n, skipped_n = update_tf_from_pack_zip(
                    tf_root=tf_root,
                    pack_zip=pack_zip,
                    selection=selection,
                    do_backup=self.step5.var_backup_before.get(),
                    log=self.log,
                )
                self.set_status(f"TF 卡更新完成！（写入 {updated_n} 项，保护跳过 {skipped_n} 项）", 100)
                self.root.after(0, self.step5.inspect_current_tf)
                msg = f"TF 卡更新完成！\n已写入 {updated_n} 个文件，安全跳过 {skipped_n} 个未勾选文件。"
                if backup_path:
                    msg += f"\n\n个人配置备份位置:\n{backup_path}"
                self.root.after(0, lambda: messagebox.showinfo(APP_NAME, msg))
            except Exception as exc:
                self.log(f"[错误] TF 卡更新失败: {exc}")
                self.set_status("更新失败", 0)
                self.root.after(0, lambda e=exc: messagebox.showerror(APP_NAME, f"更新失败:\n{e}"))
            finally:
                self._set_busy(False)

        threading.Thread(target=worker, daemon=True).start()
