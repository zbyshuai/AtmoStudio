# -*- coding: utf-8 -*-
"""Path management, preset loading, and runtime settings persistence for AtmoStudio."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from atmostudio import APP_NAME, APP_VERSION


def resolve_base_dirs(
    frozen: bool | None = None,
    meipass: str | Path | None = None,
    executable: str | Path | None = None,
    module_file: str | Path | None = None,
) -> tuple[Path, Path]:
    """Return (bundle_root, project_root) for both source and PyInstaller frozen modes."""
    is_frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    if is_frozen:
        mp = meipass if meipass is not None else getattr(sys, "_MEIPASS", None)
        exe = executable if executable is not None else sys.executable
        proj_root = Path(exe).resolve().parent
        bundle_root = Path(mp).resolve() if mp else proj_root
        return bundle_root, proj_root

    mod = Path(module_file if module_file is not None else __file__).resolve()
    repo_root = mod.parents[2]
    return repo_root, repo_root


# BUNDLE_ROOT holds read-only packaged assets/presets/requirements.txt.
# PROJECT_ROOT holds writable runtime/ next to the .exe (or repo root in source mode).
BUNDLE_ROOT, PROJECT_ROOT = resolve_base_dirs()
PRESETS_DIR = BUNDLE_ROOT / "presets"
ASSETS_DIR = BUNDLE_ROOT / "assets"
REQUIREMENTS_FILE = BUNDLE_ROOT / "requirements.txt"

# All runtime artifacts & user local configs live strictly under runtime/ (gitignored)
RUNTIME_DIR = PROJECT_ROOT / "runtime"
RUNTIME_CONFIG_DIR = RUNTIME_DIR / "config"
RUNTIME_CUSTOM_DIR = RUNTIME_DIR / "custom"
RUNTIME_CUSTOM_BOOT_DIR = RUNTIME_CUSTOM_DIR / "boot"
RUNTIME_CUSTOM_SWITCH_DIR = RUNTIME_CUSTOM_DIR / "switch"
RUNTIME_CUSTOM_CONTENTS_DIR = RUNTIME_CUSTOM_DIR / "contents"
RUNTIME_CUSTOM_PAYLOADS_DIR = RUNTIME_CUSTOM_DIR / "payloads"
RUNTIME_CUSTOM_CONFIG_DIR = RUNTIME_CUSTOM_DIR / "config"
RUNTIME_CACHE_DIR = RUNTIME_DIR / "cache"
RUNTIME_OUTPUT_DIR = RUNTIME_DIR / "output"
RUNTIME_BACKUP_DIR = RUNTIME_DIR / "backups"
RUNTIME_LOG_DIR = RUNTIME_DIR / "logs"

SETTINGS_FILE = RUNTIME_CONFIG_DIR / "settings.json"
CUSTOM_META_FILE = RUNTIME_CONFIG_DIR / "custom_meta.json"
RELEASES_CACHE_FILE = RUNTIME_CACHE_DIR / "releases_cache.json"
MANIFEST_FILENAME = ".atmostudio_manifest.json"


def ensure_runtime_dirs() -> None:
    """Create all required runtime subdirectories if they do not exist."""
    for d in (
        RUNTIME_DIR,
        RUNTIME_CONFIG_DIR,
        RUNTIME_CUSTOM_DIR,
        RUNTIME_CUSTOM_BOOT_DIR,
        RUNTIME_CUSTOM_SWITCH_DIR,
        RUNTIME_CUSTOM_CONTENTS_DIR,
        RUNTIME_CUSTOM_PAYLOADS_DIR,
        RUNTIME_CUSTOM_CONFIG_DIR,
        RUNTIME_CACHE_DIR,
        RUNTIME_OUTPUT_DIR,
        RUNTIME_BACKUP_DIR,
        RUNTIME_LOG_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)


def load_default_sources() -> dict[str, dict[str, str]]:
    """Load default GitHub source definitions from presets/sources.default.json."""
    src_file = PRESETS_DIR / "sources.default.json"
    with src_file.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_preset_text(filename: str) -> str:
    """Read a text template file from presets/."""
    path = PRESETS_DIR / filename
    return path.read_text(encoding="utf-8")


DEFAULT_REPOS: dict[str, dict[str, str]] = load_default_sources()

HEKATE_VARIANTS: dict[str, dict[str, str]] = {
    "sc": {
        "label": "简体中文 (easyworld)",
        "repo": "easyworld/hekate",
        "asset_pattern": r"^hekate_ctcaer_.*_Nyx_.*_sc\.zip$",
    },
    "tc": {
        "label": "繁体中文 (easyworld)",
        "repo": "easyworld/hekate",
        "asset_pattern": r"^hekate_ctcaer_.*_Nyx_.*_tc\.zip$",
    },
    "en": {
        "label": "英文原版 (CTCaer)",
        "repo": "CTCaer/hekate",
        "asset_pattern": r"^hekate_ctcaer_.*_Nyx_.*\.zip$",
    },
}


def get_hekate_source(variant: str = "sc") -> dict[str, str]:
    """Return repo and asset_pattern for the selected Hekate language variant."""
    return HEKATE_VARIANTS.get(variant, HEKATE_VARIANTS["sc"])


def build_default_settings() -> dict[str, Any]:
    """Return a fresh copy of default user settings."""
    return {
        "proxy_mode": "system",  # "system" (follows Clash system proxy) or "manual"
        "http_proxy": "",
        "github_token": "",
        "hekate_variant": "sc",  # "sc" | "tc" | "en"
        "output_dir": str(RUNTIME_OUTPUT_DIR),
        "backup_dir": str(RUNTIME_BACKUP_DIR),
        "custom_boot": {
            "enabled": False,
            "entry_fusee_name": "Atmosphere CFW (fusee)",
            "entry_emummc_name": "Atmosphere CFW (emuMMC FSS0)",
            "entry_stock_name": "Stock SysNAND",
            "autoboot": 0,
            "bootwait": 3,
            "use_nosigchk": False,
            "use_custom_background": False,
            "use_custom_bootlogo": False,
            "use_custom_icons": False,
        },
    }


def load_settings() -> dict[str, Any]:
    """Load user settings from runtime/config/settings.json, merged with defaults."""
    ensure_runtime_dirs()
    settings = build_default_settings()
    if SETTINGS_FILE.exists():
        try:
            with SETTINGS_FILE.open("r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                for key, value in saved.items():
                    if key == "custom_boot" and isinstance(value, dict):
                        settings[key].update(value)
                    elif key in settings:
                        settings[key] = value
        except Exception:
            pass
    return settings


def save_settings(settings: dict[str, Any]) -> None:
    """Persist user settings to runtime/config/settings.json."""
    ensure_runtime_dirs()
    with SETTINGS_FILE.open("w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
