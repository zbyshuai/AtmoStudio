# -*- coding: utf-8 -*-
"""Custom boot assets (BMP conversion + hekate_ipl.ini) and custom switch/contents managers."""

from __future__ import annotations

import json
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from atmostudio.app_config import (
    CUSTOM_META_FILE,
    RUNTIME_CUSTOM_BOOT_DIR,
    RUNTIME_CUSTOM_CONFIG_DIR,
    RUNTIME_CUSTOM_CONTENTS_DIR,
    RUNTIME_CUSTOM_PAYLOADS_DIR,
    RUNTIME_CUSTOM_SWITCH_DIR,
    ensure_runtime_dirs,
)


# ------------------------------------------------------------------
# Image conversion for Hekate Nyx & Bootlogo (32-bit BMP)
# ------------------------------------------------------------------
def _fit_cover_rgba(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Resize and center-crop an image to exact (target_w, target_h) in RGBA."""
    rgba = img.convert("RGBA")
    return ImageOps.fit(rgba, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def convert_to_hekate_background(src_path: str | Path, dst_path: Path | None = None) -> Path:
    """Convert any image to Hekate Nyx background.bmp (1280x720, 32-bit BMP)."""
    ensure_runtime_dirs()
    target = dst_path or (RUNTIME_CUSTOM_BOOT_DIR / "background.bmp")
    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_path) as img:
        out = _fit_cover_rgba(img, 1280, 720)
        out.save(target, format="BMP")
    return target


def convert_to_hekate_icon(src_path: str | Path, dst_path: Path) -> Path:
    """Convert any image to Hekate entry icon (192x192, 32-bit BMP)."""
    ensure_runtime_dirs()
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_path) as img:
        out = _fit_cover_rgba(img, 192, 192)
        out.save(dst_path, format="BMP")
    return dst_path


def convert_to_bootlogo(src_path: str | Path, dst_path: Path | None = None) -> Path:
    """Convert a 1280x720 landscape image to Switch bootlogo.bmp (720x1280 rotated +90 deg, 32-bit BMP)."""
    ensure_runtime_dirs()
    target = dst_path or (RUNTIME_CUSTOM_BOOT_DIR / "bootlogo.bmp")
    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_path) as img:
        landscape = _fit_cover_rgba(img, 1280, 720)
        portrait = landscape.rotate(90, expand=True)
        portrait.save(target, format="BMP")
    return target


def render_hekate_ipl_ini(custom_boot: dict[str, Any]) -> str:
    """Render bootloader/hekate_ipl.ini from custom_boot settings."""
    fusee_name = (custom_boot.get("entry_fusee_name") or "Atmosphere CFW (fusee)").strip()
    emummc_name = (custom_boot.get("entry_emummc_name") or "Atmosphere CFW (emuMMC FSS0)").strip()
    stock_name = (custom_boot.get("entry_stock_name") or "Stock SysNAND").strip()
    autoboot = int(custom_boot.get("autoboot", 0) or 0)
    bootwait = int(custom_boot.get("bootwait", 3) or 3)

    use_icons = bool(custom_boot.get("use_custom_icons", False))
    use_logo = bool(custom_boot.get("use_custom_bootlogo", False))
    use_nosigchk = bool(custom_boot.get("use_nosigchk", False))

    cfw_icon = "bootloader/res/icon_cfw_custom.bmp" if (use_icons and (RUNTIME_CUSTOM_BOOT_DIR / "icon_cfw.bmp").is_file()) else "bootloader/res/icon_payload.bmp"
    emummc_icon = (
        "bootloader/res/icon_emummc_custom.bmp"
        if (use_icons and (RUNTIME_CUSTOM_BOOT_DIR / "icon_emummc.bmp").is_file())
        else cfw_icon
    )
    stock_icon = "bootloader/res/icon_stock_custom.bmp" if (use_icons and (RUNTIME_CUSTOM_BOOT_DIR / "icon_stock.bmp").is_file()) else "bootloader/res/icon_switch.bmp"
    logo_line = "logopath=bootloader/bootlogo.bmp\n" if (use_logo and (RUNTIME_CUSTOM_BOOT_DIR / "bootlogo.bmp").is_file()) else ""
    nosigchk_line = "kip1patch=nosigchk\n" if use_nosigchk else ""

    return (
        f"[config]\n"
        f"autoboot={autoboot}\n"
        f"autoboot_list=0\n"
        f"bootwait={bootwait}\n"
        f"backlight=100\n"
        f"autohosoff=0\n"
        f"autonogc=1\n"
        f"updater2p=0\n"
        f"bootprotect=0\n\n"
        f"[{fusee_name}]\n"
        f"fss0=atmosphere/package3\n"
        f"{nosigchk_line}"
        f"emummc_force_disable=1\n"
        f"{logo_line}"
        f"icon={cfw_icon}\n\n"
        f"[{emummc_name}]\n"
        f"fss0=atmosphere/package3\n"
        f"{nosigchk_line}"
        f"emummcforce=1\n"
        f"{logo_line}"
        f"icon={emummc_icon}\n\n"
        f"[{stock_name}]\n"
        f"fss0=atmosphere/package3\n"
        f"stock=1\n"
        f"emummc_force_disable=1\n"
        f"icon={stock_icon}\n"
    )


# ------------------------------------------------------------------
# Custom metadata persistence (runtime/config/custom_meta.json)
# ------------------------------------------------------------------
def load_custom_meta() -> dict[str, dict[str, dict[str, Any]]]:
    """Load custom plugin metadata (enabled flags & aliases)."""
    ensure_runtime_dirs()
    base: dict[str, dict[str, dict[str, Any]]] = {"switch": {}, "contents": {}, "payloads": {}, "configs": {}}
    if CUSTOM_META_FILE.is_file():
        try:
            data = json.loads(CUSTOM_META_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for section in ("switch", "contents", "payloads", "configs"):
                    if isinstance(data.get(section), dict):
                        base[section] = data[section]
        except Exception:
            pass
    return base


def save_custom_meta(meta: dict[str, dict[str, dict[str, Any]]]) -> None:
    """Persist custom plugin metadata."""
    ensure_runtime_dirs()
    CUSTOM_META_FILE.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")


# ------------------------------------------------------------------
# Switch Album Plugins (runtime/custom/switch/)
# ------------------------------------------------------------------
@dataclass
class CustomSwitchItem:
    name: str
    is_dir: bool
    size_bytes: int
    enabled: bool
    path: Path


def _dir_size(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def list_custom_switch_items(base_dir: Path | None = None) -> list[CustomSwitchItem]:
    """List all custom switch album items (.nro files or folders)."""
    ensure_runtime_dirs()
    target_dir = base_dir or RUNTIME_CUSTOM_SWITCH_DIR
    meta = load_custom_meta()["switch"]
    items: list[CustomSwitchItem] = []
    if not target_dir.is_dir():
        return items

    for p in sorted(target_dir.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
        entry_meta = meta.get(p.name, {})
        enabled = bool(entry_meta.get("enabled", True))
        size = _dir_size(p) if p.is_dir() else p.stat().st_size
        items.append(CustomSwitchItem(name=p.name, is_dir=p.is_dir(), size_bytes=size, enabled=enabled, path=p))
    return items


def add_switch_nro_file(src_file: str | Path, base_dir: Path | None = None) -> Path:
    ensure_runtime_dirs()
    src = Path(src_file)
    target_dir = base_dir or RUNTIME_CUSTOM_SWITCH_DIR
    dst = target_dir / src.name
    shutil.copy2(src, dst)
    set_custom_switch_enabled(src.name, True)
    return dst


def add_switch_folder(src_folder: str | Path, base_dir: Path | None = None) -> Path:
    ensure_runtime_dirs()
    src = Path(src_folder)
    target_dir = base_dir or RUNTIME_CUSTOM_SWITCH_DIR
    dst = target_dir / src.name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    set_custom_switch_enabled(src.name, True)
    return dst


def set_custom_switch_enabled(name: str, enabled: bool) -> None:
    meta = load_custom_meta()
    meta["switch"].setdefault(name, {})["enabled"] = bool(enabled)
    save_custom_meta(meta)


def remove_custom_switch_item(name: str, base_dir: Path | None = None) -> None:
    target_dir = base_dir or RUNTIME_CUSTOM_SWITCH_DIR
    target = target_dir / name
    if target.is_dir():
        shutil.rmtree(target, ignore_errors=True)
    elif target.is_file():
        target.unlink(missing_ok=True)
    meta = load_custom_meta()
    meta["switch"].pop(name, None)
    save_custom_meta(meta)


# ------------------------------------------------------------------
# Atmosphere Contents Plugins (runtime/custom/contents/)
# ------------------------------------------------------------------
@dataclass
class CustomContentItem:
    title_id: str
    alias: str
    is_boot2: bool
    enabled: bool
    path: Path


def list_custom_contents_items(base_dir: Path | None = None) -> list[CustomContentItem]:
    """List all custom atmosphere/contents/<TitleID> folders."""
    ensure_runtime_dirs()
    target_dir = base_dir or RUNTIME_CUSTOM_CONTENTS_DIR
    meta = load_custom_meta()["contents"]
    items: list[CustomContentItem] = []
    if not target_dir.is_dir():
        return items

    for p in sorted(target_dir.iterdir(), key=lambda x: x.name.lower()):
        if not p.is_dir():
            continue
        entry_meta = meta.get(p.name, {})
        enabled = bool(entry_meta.get("enabled", True))
        alias = str(entry_meta.get("alias", ""))
        is_boot2 = (p / "flags" / "boot2.flag").is_file()
        items.append(
            CustomContentItem(
                title_id=p.name,
                alias=alias,
                is_boot2=is_boot2,
                enabled=enabled,
                path=p,
            )
        )
    return items


def add_contents_folder(src_folder: str | Path, base_dir: Path | None = None) -> Path:
    ensure_runtime_dirs()
    src = Path(src_folder)
    target_dir = base_dir or RUNTIME_CUSTOM_CONTENTS_DIR
    dst = target_dir / src.name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    set_custom_contents_meta(src.name, enabled=True)
    return dst


def import_contents_zip(
    zip_path: str | Path,
    contents_dir: Path | None = None,
    switch_dir: Path | None = None,
) -> tuple[list[str], list[str]]:
    """Import a plugin ZIP, extracting atmosphere/contents/<ID> and optional switch/ files."""
    ensure_runtime_dirs()
    c_dir = contents_dir or RUNTIME_CUSTOM_CONTENTS_DIR
    s_dir = switch_dir or RUNTIME_CUSTOM_SWITCH_DIR

    imported_contents: set[str] = set()
    imported_switch: set[str] = set()

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = info.filename.replace("\\", "/").lstrip("/")
            if not rel or ".." in Path(rel).parts:
                continue

            if rel.lower().startswith("atmosphere/contents/"):
                sub = rel[len("atmosphere/contents/"):]
                parts = sub.split("/", 1)
                if len(parts) == 2 and parts[0]:
                    tid = parts[0]
                    dst = c_dir / sub
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(info, "r") as src_f, dst.open("wb") as dst_f:
                        shutil.copyfileobj(src_f, dst_f)
                    imported_contents.add(tid)
            elif rel.lower().startswith("switch/"):
                sub = rel[len("switch/"):]
                if sub:
                    top_name = sub.split("/", 1)[0]
                    dst = s_dir / sub
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(info, "r") as src_f, dst.open("wb") as dst_f:
                        shutil.copyfileobj(src_f, dst_f)
                    imported_switch.add(top_name)

    for tid in imported_contents:
        set_custom_contents_meta(tid, enabled=True)
    for sw in imported_switch:
        set_custom_switch_enabled(sw, True)

    return sorted(imported_contents), sorted(imported_switch)


def set_custom_contents_meta(
    title_id: str,
    enabled: bool | None = None,
    alias: str | None = None,
) -> None:
    meta = load_custom_meta()
    entry = meta["contents"].setdefault(title_id, {})
    if enabled is not None:
        entry["enabled"] = bool(enabled)
    if alias is not None:
        entry["alias"] = alias.strip()
    save_custom_meta(meta)


def remove_custom_contents_item(title_id: str, base_dir: Path | None = None) -> None:
    target_dir = base_dir or RUNTIME_CUSTOM_CONTENTS_DIR
    target = target_dir / title_id
    if target.is_dir():
        shutil.rmtree(target, ignore_errors=True)
    meta = load_custom_meta()
    meta["contents"].pop(title_id, None)
    save_custom_meta(meta)


# ------------------------------------------------------------------
# Custom Payloads (runtime/custom/payloads/)
# ------------------------------------------------------------------
@dataclass
class CustomPayloadItem:
    name: str
    size_bytes: int
    enabled: bool
    path: Path


def list_custom_payload_items(base_dir: Path | None = None) -> list[CustomPayloadItem]:
    """List all custom payload .bin files."""
    ensure_runtime_dirs()
    target_dir = base_dir or RUNTIME_CUSTOM_PAYLOADS_DIR
    meta = load_custom_meta()["payloads"]
    items: list[CustomPayloadItem] = []
    if not target_dir.is_dir():
        return items

    for p in sorted(target_dir.glob("*.bin"), key=lambda x: x.name.lower()):
        if not p.is_file():
            continue
        entry_meta = meta.get(p.name, {})
        enabled = bool(entry_meta.get("enabled", True))
        items.append(CustomPayloadItem(name=p.name, size_bytes=p.stat().st_size, enabled=enabled, path=p))
    return items


def add_payload_file(src_file: str | Path, base_dir: Path | None = None) -> Path:
    ensure_runtime_dirs()
    src = Path(src_file)
    target_dir = base_dir or RUNTIME_CUSTOM_PAYLOADS_DIR
    dst = target_dir / src.name
    shutil.copy2(src, dst)
    set_custom_payload_enabled(src.name, True)
    return dst


def set_custom_payload_enabled(name: str, enabled: bool) -> None:
    meta = load_custom_meta()
    meta["payloads"].setdefault(name, {})["enabled"] = bool(enabled)
    save_custom_meta(meta)


def remove_custom_payload_item(name: str, base_dir: Path | None = None) -> None:
    target_dir = base_dir or RUNTIME_CUSTOM_PAYLOADS_DIR
    target = target_dir / name
    if target.is_file():
        target.unlink(missing_ok=True)
    meta = load_custom_meta()
    meta["payloads"].pop(name, None)
    save_custom_meta(meta)


# ------------------------------------------------------------------
# Custom Atmosphere Configs (runtime/custom/config/)
# ------------------------------------------------------------------
@dataclass
class CustomConfigItem:
    name: str
    alias: str
    size_bytes: int
    enabled: bool
    path: Path


def _sanitize_config_name(name: str) -> str:
    clean = name.strip().replace("\\", "/")
    if not clean or "/" in clean or clean in {".", ".."}:
        raise ValueError("配置文件名不合法（仅支持文件名，如 system_settings.ini）")
    return clean


def list_custom_config_items(base_dir: Path | None = None) -> list[CustomConfigItem]:
    """List all custom atmosphere/config preset files."""
    ensure_runtime_dirs()
    target_dir = base_dir or RUNTIME_CUSTOM_CONFIG_DIR
    meta = load_custom_meta()["configs"]
    items: list[CustomConfigItem] = []
    if not target_dir.is_dir():
        return items

    for p in sorted(target_dir.iterdir(), key=lambda x: x.name.lower()):
        if not p.is_file():
            continue
        entry_meta = meta.get(p.name, {})
        enabled = bool(entry_meta.get("enabled", True))
        alias = str(entry_meta.get("alias", ""))
        items.append(
            CustomConfigItem(
                name=p.name,
                alias=alias,
                size_bytes=p.stat().st_size,
                enabled=enabled,
                path=p,
            )
        )
    return items


def add_config_file(
    src_file: str | Path,
    base_dir: Path | None = None,
    alias: str | None = None,
) -> Path:
    ensure_runtime_dirs()
    src = Path(src_file)
    safe_name = _sanitize_config_name(src.name)
    target_dir = base_dir or RUNTIME_CUSTOM_CONFIG_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    dst = target_dir / safe_name
    shutil.copy2(src, dst)
    set_custom_config_meta(safe_name, enabled=True, alias=alias)
    return dst


def save_custom_config_content(
    name: str,
    content: str,
    base_dir: Path | None = None,
    alias: str | None = None,
    enabled: bool = True,
) -> Path:
    """Create or update a preset config file using UTF-8 without BOM."""
    ensure_runtime_dirs()
    safe_name = _sanitize_config_name(name)
    target_dir = base_dir or RUNTIME_CUSTOM_CONFIG_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    dst = target_dir / safe_name
    normalized = content.replace("\r\n", "\n")
    if normalized and not normalized.endswith("\n"):
        normalized += "\n"
    dst.write_text(normalized, encoding="utf-8", newline="\n")
    set_custom_config_meta(safe_name, enabled=enabled, alias=alias)
    return dst


def set_custom_config_meta(
    name: str,
    enabled: bool | None = None,
    alias: str | None = None,
) -> None:
    meta = load_custom_meta()
    entry = meta["configs"].setdefault(name, {})
    if enabled is not None:
        entry["enabled"] = bool(enabled)
    if alias is not None:
        entry["alias"] = alias.strip()
    save_custom_meta(meta)


def remove_custom_config_item(name: str, base_dir: Path | None = None) -> None:
    target_dir = base_dir or RUNTIME_CUSTOM_CONFIG_DIR
    target = target_dir / name
    if target.is_file():
        target.unlink(missing_ok=True)
    meta = load_custom_meta()
    meta["configs"].pop(name, None)
    save_custom_meta(meta)
