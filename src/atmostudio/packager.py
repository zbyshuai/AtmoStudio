# -*- coding: utf-8 -*-
"""Custom/pure pack builder and safe TF card updater."""

from __future__ import annotations

import json
import shutil
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

from atmostudio.app_config import (
    MANIFEST_FILENAME,
    RUNTIME_BACKUP_DIR,
    RUNTIME_CUSTOM_BOOT_DIR,
    RUNTIME_CUSTOM_CONFIG_DIR,
    RUNTIME_CUSTOM_CONTENTS_DIR,
    RUNTIME_CUSTOM_PAYLOADS_DIR,
    RUNTIME_CUSTOM_SWITCH_DIR,
    load_preset_text,
)
from atmostudio.custom_assets import (
    list_custom_config_items,
    list_custom_contents_items,
    list_custom_payload_items,
    list_custom_switch_items,
    render_hekate_ipl_ini,
)

LogFn = Callable[[str], None]

SYS_PATCH_TITLE_ID = "420000000000000B"


@dataclass
class UpdateProtectionOptions:
    """Granular protection rules when updating an existing TF card."""

    protect_contents: bool = True
    protect_hosts: bool = True
    protect_config: bool = True
    protect_hekate_ipl: bool = True
    skip_switch_dir: bool = False


def is_protected_path(
    rel_posix: str,
    options: Optional[UpdateProtectionOptions] = None,
    allow_sys_patch_id: bool = False,
) -> bool:
    """Return True if a relative path should be skipped during TF card update."""
    opts = options or UpdateProtectionOptions()
    norm = rel_posix.lstrip("/")

    if opts.protect_hekate_ipl and norm == "bootloader/hekate_ipl.ini":
        return True
    if opts.protect_config and (norm.startswith("atmosphere/config/") or norm.startswith("config/")):
        return True
    if opts.protect_hosts and norm.startswith("atmosphere/hosts/"):
        return True
    if opts.protect_contents and norm.startswith("atmosphere/contents/"):
        if allow_sys_patch_id and norm.startswith(f"atmosphere/contents/{SYS_PATCH_TITLE_ID}/"):
            return False
        return True
    if opts.skip_switch_dir and norm.startswith("switch/"):
        return True
    return False


def _extract_zip_safe(
    zip_path: Path,
    dest_root: Path,
    respect_protected: bool = False,
    protection: Optional[UpdateProtectionOptions] = None,
    allow_sys_patch_id: bool = False,
    log: Optional[LogFn] = None,
) -> list[str]:
    """Extract a zip archive into dest_root, optionally skipping protected user paths."""
    extracted: list[str] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = info.filename.replace("\\", "/").lstrip("/")
            if not rel or ".." in Path(rel).parts:
                continue
            if respect_protected and is_protected_path(rel, options=protection, allow_sys_patch_id=allow_sys_patch_id):
                if log:
                    log(f"  [保护跳过] {rel}")
                continue
            target = dest_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            extracted.append(rel)
    return extracted


def write_manifest(root: Path, versions: dict[str, str]) -> None:
    """Write or merge .atmostudio_manifest.json at the target root."""
    manifest_path = root / MANIFEST_FILENAME
    data: dict = {"versions": {}, "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    if manifest_path.is_file():
        try:
            with manifest_path.open("r", encoding="utf-8") as f:
                existing = json.load(f)
            if isinstance(existing, dict) and isinstance(existing.get("versions"), dict):
                data["versions"].update(existing["versions"])
        except Exception:
            pass
    data["versions"].update({k: v for k, v in versions.items() if v})
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _find_hekate_bin(root: Path) -> Optional[Path]:
    bins = sorted(root.glob("hekate_ctcaer_*.bin"))
    return bins[0] if bins else None


def _apply_custom_boot_assets(pack_dir: Path, custom_boot: dict[str, Any], log: Optional[LogFn] = None) -> None:
    """Copy custom BMP boot images and write custom hekate_ipl.ini into pack_dir."""
    res_dir = pack_dir / "bootloader" / "res"
    res_dir.mkdir(parents=True, exist_ok=True)

    if custom_boot.get("use_custom_background") and (RUNTIME_CUSTOM_BOOT_DIR / "background.bmp").is_file():
        shutil.copy2(RUNTIME_CUSTOM_BOOT_DIR / "background.bmp", res_dir / "background.bmp")
        if log:
            log("  已写入自定义启动背景 bootloader/res/background.bmp")

    if custom_boot.get("use_custom_icons"):
        if (RUNTIME_CUSTOM_BOOT_DIR / "icon_cfw.bmp").is_file():
            shutil.copy2(RUNTIME_CUSTOM_BOOT_DIR / "icon_cfw.bmp", res_dir / "icon_cfw_custom.bmp")
        if (RUNTIME_CUSTOM_BOOT_DIR / "icon_emummc.bmp").is_file():
            shutil.copy2(RUNTIME_CUSTOM_BOOT_DIR / "icon_emummc.bmp", res_dir / "icon_emummc_custom.bmp")
        if (RUNTIME_CUSTOM_BOOT_DIR / "icon_stock.bmp").is_file():
            shutil.copy2(RUNTIME_CUSTOM_BOOT_DIR / "icon_stock.bmp", res_dir / "icon_stock_custom.bmp")
        if log:
            log("  已写入自定义启动入口图标 (真实 / 虚拟 / 正版)")

    if custom_boot.get("use_custom_bootlogo") and (RUNTIME_CUSTOM_BOOT_DIR / "bootlogo.bmp").is_file():
        shutil.copy2(RUNTIME_CUSTOM_BOOT_DIR / "bootlogo.bmp", pack_dir / "bootloader" / "bootlogo.bmp")
        if log:
            log("  已写入自定义开机画面 bootloader/bootlogo.bmp")

    ipl_path = pack_dir / "bootloader" / "hekate_ipl.ini"
    ipl_path.parent.mkdir(parents=True, exist_ok=True)
    ipl_path.write_text(render_hekate_ipl_ini(custom_boot), encoding="utf-8")
    if log:
        log("  已生成个性化引导配置 bootloader/hekate_ipl.ini")


def build_pure_pack(
    output_base_dir: Path,
    versions: dict[str, str],
    atmosphere_zip: Path,
    fusee_bin: Optional[Path],
    hekate_zip: Path,
    sys_patch_zip: Optional[Path] = None,
    create_payload_bin: bool = True,
    create_hekate_ipl: bool = True,
    create_hosts_block: bool = True,
    hosts_emummc_only: bool = True,
    create_zip_archive: bool = True,
    include_custom_boot: bool = False,
    custom_boot_cfg: Optional[dict[str, Any]] = None,
    include_custom_switch: bool = False,
    custom_switch_dir: Path | None = None,
    include_custom_contents: bool = False,
    custom_contents_dir: Path | None = None,
    include_custom_payloads: bool = False,
    custom_payloads_dir: Path | None = None,
    include_custom_configs: bool = False,
    custom_configs_dir: Path | None = None,
    log: Optional[LogFn] = None,
) -> tuple[Path, Optional[Path]]:
    """Build a ready-to-use Switch CFW folder (and optional .zip) with optional customizations."""
    ams_ver = versions.get("atmosphere", "latest").replace("/", "_")
    hek_ver = versions.get("hekate", "latest").replace("/", "_")
    pack_name = f"AtmoStudio_AMS-{ams_ver}_Hekate-{hek_ver}"
    pack_dir = output_base_dir / pack_name

    if pack_dir.exists():
        shutil.rmtree(pack_dir)
    pack_dir.mkdir(parents=True, exist_ok=True)

    if log:
        log(f"正在解压 Atmosphère ({ams_ver})...")
    _extract_zip_safe(atmosphere_zip, pack_dir, respect_protected=False, log=log)

    if fusee_bin and fusee_bin.is_file():
        payloads_dir = pack_dir / "bootloader" / "payloads"
        payloads_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fusee_bin, payloads_dir / "fusee.bin")
        if log:
            log("已放入 bootloader/payloads/fusee.bin")

    if log:
        log(f"正在解压 Hekate ({hek_ver})...")
    _extract_zip_safe(hekate_zip, pack_dir, respect_protected=False, log=log)

    if create_payload_bin:
        hek_bin = _find_hekate_bin(pack_dir)
        if hek_bin:
            shutil.copy2(hek_bin, pack_dir / "payload.bin")
            if log:
                log(f"已生成根目录 payload.bin (来自 {hek_bin.name})")

    if include_custom_boot and custom_boot_cfg is not None:
        if log:
            log("正在应用自定义启动菜单图片与文案...")
        _apply_custom_boot_assets(pack_dir, custom_boot_cfg, log=log)
    elif create_hekate_ipl:
        ipl_path = pack_dir / "bootloader" / "hekate_ipl.ini"
        ipl_path.parent.mkdir(parents=True, exist_ok=True)
        ipl_path.write_text(load_preset_text("hekate_ipl.ini.tpl"), encoding="utf-8")
        if log:
            log("已生成基础引导配置 bootloader/hekate_ipl.ini")

    if create_hosts_block:
        hosts_filename = "emummc.txt" if hosts_emummc_only else "default.txt"
        hosts_path = pack_dir / "atmosphere" / "hosts" / hosts_filename
        hosts_path.parent.mkdir(parents=True, exist_ok=True)
        hosts_path.write_text(load_preset_text("hosts_emummc.txt"), encoding="utf-8")
        if log:
            if hosts_emummc_only:
                log("已添加仅屏蔽虚拟系统规则 atmosphere/hosts/emummc.txt（真实系统可正常联机）")
            else:
                log("已添加全局屏蔽规则 atmosphere/hosts/default.txt（真实/虚拟均屏蔽）")

    if sys_patch_zip and sys_patch_zip.is_file():
        if log:
            log(f"正在解压 sys-patch ({versions.get('sys_patch', 'latest')})...")
        _extract_zip_safe(sys_patch_zip, pack_dir, respect_protected=False, log=log)
    else:
        versions = {k: v for k, v in versions.items() if k != "sys_patch"}
        if log:
            log("已跳过 sys-patch 签名补丁（纯净无补丁包）")

    # Merge custom switch album plugins
    if include_custom_switch:
        sw_items = [it for it in list_custom_switch_items(custom_switch_dir or RUNTIME_CUSTOM_SWITCH_DIR) if it.enabled]
        if sw_items:
            sw_dest = pack_dir / "switch"
            sw_dest.mkdir(parents=True, exist_ok=True)
            for it in sw_items:
                dst = sw_dest / it.name
                if it.is_dir:
                    shutil.copytree(it.path, dst, dirs_exist_ok=True)
                else:
                    shutil.copy2(it.path, dst)
            if log:
                log(f"已混入 {len(sw_items)} 个自定义 switch 相册插件")

    # Merge custom atmosphere/contents plugins
    if include_custom_contents:
        ct_items = [it for it in list_custom_contents_items(custom_contents_dir or RUNTIME_CUSTOM_CONTENTS_DIR) if it.enabled]
        if ct_items:
            ct_dest = pack_dir / "atmosphere" / "contents"
            ct_dest.mkdir(parents=True, exist_ok=True)
            for it in ct_items:
                shutil.copytree(it.path, ct_dest / it.title_id, dirs_exist_ok=True)
            if log:
                log(f"已混入 {len(ct_items)} 个自定义 atmosphere/contents 插件")

    # Merge custom payloads
    if include_custom_payloads:
        pl_items = [it for it in list_custom_payload_items(custom_payloads_dir or RUNTIME_CUSTOM_PAYLOADS_DIR) if it.enabled]
        if pl_items:
            pl_dest = pack_dir / "bootloader" / "payloads"
            pl_dest.mkdir(parents=True, exist_ok=True)
            added_pl = 0
            for it in pl_items:
                if it.name.lower() == "fusee.bin" and fusee_bin and fusee_bin.is_file():
                    continue
                shutil.copy2(it.path, pl_dest / it.name)
                added_pl += 1
            if added_pl and log:
                log(f"已混入 {added_pl} 个自定义 Payload (.bin)")

    # Merge custom atmosphere/config preset files
    if include_custom_configs:
        cfg_items = [it for it in list_custom_config_items(custom_configs_dir or RUNTIME_CUSTOM_CONFIG_DIR) if it.enabled]
        if cfg_items:
            cfg_dest = pack_dir / "atmosphere" / "config"
            cfg_dest.mkdir(parents=True, exist_ok=True)
            for it in cfg_items:
                shutil.copy2(it.path, cfg_dest / it.name)
            if log:
                log(f"已混入 {len(cfg_items)} 个自定义 atmosphere/config 配置文件")

    write_manifest(pack_dir, versions)

    zip_out: Optional[Path] = None
    if create_zip_archive:
        zip_out = output_base_dir / f"{pack_name}.zip"
        if zip_out.exists():
            zip_out.unlink()
        if log:
            log(f"正在打包为 ZIP: {zip_out.name} ...")
        with zipfile.ZipFile(zip_out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for file_path in sorted(pack_dir.rglob("*")):
                if file_path.is_file():
                    zf.write(file_path, file_path.relative_to(pack_dir).as_posix())

    if log:
        log("整合包制作完成！")
    return pack_dir, zip_out


def backup_tf_user_data(
    tf_root: Path,
    backup_base_dir: Path | None = None,
    include_switch: bool = False,
    log: Optional[LogFn] = None,
) -> Path:
    """Backup user's critical folders (contents, hosts, config, hekate_ipl.ini, optional switch) before updating."""
    base = backup_base_dir or RUNTIME_BACKUP_DIR
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = base / f"backup_{stamp}"
    dest.mkdir(parents=True, exist_ok=True)

    targets = [
        ("atmosphere/contents", True),
        ("atmosphere/hosts", True),
        ("atmosphere/config", True),
        ("config", True),
        ("bootloader/hekate_ipl.ini", False),
    ]
    if include_switch:
        targets.append(("switch", True))
    for rel, is_dir in targets:
        src = tf_root / rel
        if is_dir and src.is_dir():
            if log:
                log(f"  正在备份 {rel} ...")
            shutil.copytree(src, dest / rel, dirs_exist_ok=True)
        elif not is_dir and src.is_file():
            dst_file = dest / rel
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst_file)
            if log:
                log(f"  正在备份 {rel} ...")

    return dest


@dataclass
class ZipUpdateSelection:
    """Whitelist selection when updating a TF card from a pack ZIP."""

    update_atmo_core: bool = True
    update_hekate_core: bool = True
    update_sys_patch: bool = True
    update_payloads: bool = True
    update_boot_style: bool = False
    update_switch_apps: bool = False
    update_other_contents: bool = False
    update_hosts: bool = False
    update_configs: bool = False
    strip_nosigchk: bool = False


def classify_zip_entry(rel_posix: str) -> str:
    """Classify a pack ZIP relative path into one of 9 update categories (or 'manifest'/'other')."""
    norm = rel_posix.lstrip("/")
    low = norm.lower()

    if low == MANIFEST_FILENAME.lower():
        return "manifest"
    if low.startswith(f"atmosphere/contents/{SYS_PATCH_TITLE_ID.lower()}/") or (
        low.startswith("switch/.overlays/") and "sys-patch" in low
    ):
        return "sys_patch"
    if low.startswith("atmosphere/contents/"):
        return "other_contents"
    if low.startswith("atmosphere/hosts/"):
        return "hosts"
    if low.startswith("atmosphere/config/") or low.startswith("config/"):
        return "configs"
    if low == "bootloader/payloads/fusee.bin" or low == "payload.bin":
        return "payloads"
    if low in {
        "bootloader/hekate_ipl.ini",
        "bootloader/bootlogo.bmp",
        "bootloader/res/background.bmp",
        "bootloader/res/icon_cfw_custom.bmp",
        "bootloader/res/icon_emummc_custom.bmp",
        "bootloader/res/icon_stock_custom.bmp",
    }:
        return "boot_style"
    if low.startswith("bootloader/") or (low.startswith("hekate_ctcaer_") and low.endswith(".bin") and "/" not in low):
        return "hekate_core"
    if low.startswith("switch/"):
        return "switch_apps"
    if low.startswith("atmosphere/") or low == "hbmenu.nro":
        return "atmo_core"
    return "other"


def _clean_dir_before_overwrite(
    target_dir: Path,
    preserve_rel_prefixes: tuple[str, ...] = (),
    preserve_extensions: tuple[str, ...] = (),
    log: Optional[LogFn] = None,
    label: str = "",
) -> None:
    """Delete files/subdirs inside target_dir except preserved prefixes or extensions."""
    if not target_dir.is_dir():
        return
    removed = 0
    for p in sorted(target_dir.rglob("*"), key=lambda x: len(x.parts), reverse=True):
        rel = p.relative_to(target_dir).as_posix().lower()
        if any(rel == pref or rel.startswith(pref + "/") for pref in preserve_rel_prefixes):
            continue
        if p.is_file():
            if preserve_extensions and p.suffix.lower() in preserve_extensions:
                continue
            p.unlink(missing_ok=True)
            removed += 1
        elif p.is_dir():
            try:
                if not any(p.iterdir()):
                    p.rmdir()
            except OSError:
                pass
    if log and removed:
        log(f"  [覆盖清理] 已清空旧 {label} 中 {removed} 个文件")


def update_tf_from_pack_zip(
    tf_root: Path,
    pack_zip: Path,
    selection: Optional[ZipUpdateSelection] = None,
    do_backup: bool = True,
    backup_base_dir: Path | None = None,
    log: Optional[LogFn] = None,
) -> tuple[Optional[Path], int, int]:
    """Update a TF card from a pack ZIP using strict whitelist selection."""
    sel = selection or ZipUpdateSelection()
    backup_path: Optional[Path] = None
    if do_backup:
        if log:
            log("正在备份 TF 卡个人配置、hosts 与插件...")
        backup_path = backup_tf_user_data(
            tf_root,
            backup_base_dir=backup_base_dir,
            include_switch=sel.update_switch_apps,
            log=log,
        )
        if log:
            log(f"备份已保存至: {backup_path}")

    # Clean switch/ or atmosphere/contents/ before overwriting so removed plugins don't linger
    if sel.update_switch_apps:
        preserve_sw = (".overlays/sys-patch-overlay.ovl",) if not sel.update_sys_patch else ()
        _clean_dir_before_overwrite(
            tf_root / "switch",
            preserve_rel_prefixes=preserve_sw,
            preserve_extensions=(".keys",),
            log=log,
            label="switch/",
        )

    if sel.update_other_contents:
        preserve_ct = (SYS_PATCH_TITLE_ID.lower(),) if not sel.update_sys_patch else ()
        _clean_dir_before_overwrite(
            tf_root / "atmosphere" / "contents",
            preserve_rel_prefixes=preserve_ct,
            log=log,
            label="atmosphere/contents/",
        )

    if sel.update_hosts:
        _clean_dir_before_overwrite(
            tf_root / "atmosphere" / "hosts",
            log=log,
            label="atmosphere/hosts/",
        )

    if sel.update_configs:
        _clean_dir_before_overwrite(
            tf_root / "atmosphere" / "config",
            log=log,
            label="atmosphere/config/",
        )
        _clean_dir_before_overwrite(
            tf_root / "config",
            log=log,
            label="config/",
        )

    allowed_map = {
        "atmo_core": sel.update_atmo_core,
        "hekate_core": sel.update_hekate_core,
        "sys_patch": sel.update_sys_patch,
        "payloads": sel.update_payloads,
        "boot_style": sel.update_boot_style,
        "switch_apps": sel.update_switch_apps,
        "other_contents": sel.update_other_contents,
        "hosts": sel.update_hosts,
        "configs": sel.update_configs,
        "other": sel.update_atmo_core,
    }

    updated_count = 0
    skipped_count = 0
    manifest_versions: dict[str, str] = {}
    written_boot_files: set[str] = set()

    with zipfile.ZipFile(pack_zip, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = info.filename.replace("\\", "/").lstrip("/")
            if not rel or ".." in Path(rel).parts:
                continue

            cat = classify_zip_entry(rel)
            if cat == "manifest":
                try:
                    manifest_data = json.loads(zf.read(info).decode("utf-8"))
                    if isinstance(manifest_data, dict) and isinstance(manifest_data.get("versions"), dict):
                        manifest_versions.update({str(k): str(v) for k, v in manifest_data["versions"].items()})
                except Exception:
                    pass
                continue

            if not allowed_map.get(cat, False):
                skipped_count += 1
                continue

            target = tf_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            updated_count += 1
            if cat == "boot_style":
                written_boot_files.add(rel.lower())

    # Remove stale custom boot images if user cleared them and opted to update boot_style
    if sel.update_boot_style:
        optional_boot_files = (
            "bootloader/res/background.bmp",
            "bootloader/bootlogo.bmp",
            "bootloader/res/icon_cfw_custom.bmp",
            "bootloader/res/icon_emummc_custom.bmp",
            "bootloader/res/icon_stock_custom.bmp",
        )
        for rel_boot in optional_boot_files:
            if rel_boot not in written_boot_files:
                stale = tf_root / rel_boot
                if stale.is_file():
                    stale.unlink()
                    if log:
                        log(f"  [清理旧风格] 已移除 {rel_boot}")

    if sel.strip_nosigchk:
        ipl_file = tf_root / "bootloader" / "hekate_ipl.ini"
        if ipl_file.is_file():
            orig_lines = ipl_file.read_text(encoding="utf-8", errors="ignore").splitlines(keepends=True)
            filtered = [ln for ln in orig_lines if ln.strip().lower() != "kip1patch=nosigchk"]
            if len(filtered) != len(orig_lines):
                ipl_file.write_text("".join(filtered), encoding="utf-8")
                if log:
                    log("  [纯开发者模式] 已移除 bootloader/hekate_ipl.ini 中的 kip1patch=nosigchk")

    if manifest_versions:
        recorded: dict[str, str] = {}
        if sel.update_atmo_core and "atmosphere" in manifest_versions:
            recorded["atmosphere"] = manifest_versions["atmosphere"]
        if sel.update_hekate_core and "hekate" in manifest_versions:
            recorded["hekate"] = manifest_versions["hekate"]
        if sel.update_sys_patch and "sys_patch" in manifest_versions:
            recorded["sys_patch"] = manifest_versions["sys_patch"]
        if recorded:
            write_manifest(tf_root, recorded)

    if log:
        log(f"TF 卡更新完成：已写入 {updated_count} 个文件，安全跳过 {skipped_count} 个未勾选/受保护文件。")
    return backup_path, updated_count, skipped_count


def update_tf_card(
    tf_root: Path,
    versions_to_record: dict[str, str],
    atmosphere_zip: Optional[Path] = None,
    fusee_bin: Optional[Path] = None,
    hekate_zip: Optional[Path] = None,
    sys_patch_zip: Optional[Path] = None,
    update_payload_bin: bool = False,
    do_backup: bool = True,
    backup_base_dir: Path | None = None,
    protection: Optional[UpdateProtectionOptions] = None,
    log: Optional[LogFn] = None,
) -> Optional[Path]:
    """Safely update selected CFW components on an existing TF card with granular protection."""
    opts = protection or UpdateProtectionOptions()
    backup_path: Optional[Path] = None
    if do_backup:
        if log:
            log("正在备份个人配置、hosts 与插件...")
        backup_path = backup_tf_user_data(tf_root, backup_base_dir=backup_base_dir, log=log)
        if log:
            log(f"备份已保存至: {backup_path}")

    recorded: dict[str, str] = {}

    if atmosphere_zip and atmosphere_zip.is_file():
        if log:
            log("正在安全合并更新 Atmosphère (按保护规则跳过个人配置)...")
        _extract_zip_safe(atmosphere_zip, tf_root, respect_protected=True, protection=opts, log=log)
        if "atmosphere" in versions_to_record:
            recorded["atmosphere"] = versions_to_record["atmosphere"]

    if fusee_bin and fusee_bin.is_file():
        payloads_dir = tf_root / "bootloader" / "payloads"
        payloads_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fusee_bin, payloads_dir / "fusee.bin")
        if log:
            log("已更新 bootloader/payloads/fusee.bin")

    if hekate_zip and hekate_zip.is_file():
        if log:
            log("正在安全合并更新 Hekate...")
        extracted = _extract_zip_safe(hekate_zip, tf_root, respect_protected=True, protection=opts, log=log)
        if "hekate" in versions_to_record:
            recorded["hekate"] = versions_to_record["hekate"]

        if update_payload_bin:
            hek_bins = [
                tf_root / p
                for p in extracted
                if Path(p).parent == Path(".") and Path(p).name.startswith("hekate_ctcaer_") and p.endswith(".bin")
            ]
            if hek_bins and hek_bins[0].is_file():
                shutil.copy2(hek_bins[0], tf_root / "payload.bin")
                if log:
                    log(f"已更新根目录 payload.bin (来自 {hek_bins[0].name})")

    if sys_patch_zip and sys_patch_zip.is_file():
        if log:
            log("正在更新 sys-patch 签名补丁...")
        _extract_zip_safe(
            sys_patch_zip,
            tf_root,
            respect_protected=True,
            protection=opts,
            allow_sys_patch_id=True,
            log=log,
        )
        if "sys_patch" in versions_to_record:
            recorded["sys_patch"] = versions_to_record["sys_patch"]

    if recorded:
        write_manifest(tf_root, recorded)

    if log:
        log("TF 卡安全更新完成！")
    return backup_path
