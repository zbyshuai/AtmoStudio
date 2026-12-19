# -*- coding: utf-8 -*-
"""Switch TF card (microSD) structure and CFW version detector."""

from __future__ import annotations

import ctypes
import json
import re
import string
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from atmostudio.app_config import MANIFEST_FILENAME


@dataclass
class ComponentStatus:
    """Detected status of a single CFW component on the TF card."""

    installed: bool = False
    version: str = "未安装"
    source: str = ""


@dataclass
class TFCardReport:
    """Full inspection report of a Switch TF card."""

    root: Path
    is_valid_switch_sd: bool = False
    atmosphere: ComponentStatus = field(default_factory=ComponentStatus)
    hekate: ComponentStatus = field(default_factory=ComponentStatus)
    sys_patch: ComponentStatus = field(default_factory=ComponentStatus)
    has_legacy_sigpatches: bool = False
    has_fusee: bool = False
    has_root_payload: bool = False
    has_hekate_ipl: bool = False
    has_atmo_config: bool = False
    has_system_settings: bool = False
    has_atmo_hosts: bool = False
    has_root_config: bool = False
    contents_count: int = 0
    boot2_modules: list[str] = field(default_factory=list)
    switch_nro_count: int = 0


def list_candidate_drives() -> list[str]:
    """List Windows removable drives or drives containing Switch CFW folders."""
    candidates: list[str] = []
    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    for i, letter in enumerate(string.ascii_uppercase):
        if not (bitmask & (1 << i)):
            continue
        drive = f"{letter}:\\"
        drive_type = ctypes.windll.kernel32.GetDriveTypeW(drive)
        p = Path(drive)
        has_switch_dirs = (p / "atmosphere").is_dir() or (p / "bootloader").is_dir() or (p / "Nintendo").is_dir()
        if drive_type == 2 or has_switch_dirs:
            candidates.append(drive)
    return candidates


def _scan_binary_version(file_path: Path, patterns: list[str]) -> Optional[str]:
    """Search a binary file for known ASCII version patterns."""
    if not file_path.is_file():
        return None
    try:
        data = file_path.read_bytes()
        text = data.decode("latin-1", errors="ignore")
        for pat in patterns:
            m = re.search(pat, text)
            if m:
                return m.group(1)
    except Exception:
        return None
    return None


def _read_manifest(root: Path) -> dict:
    """Read AtmoStudio (or legacy AtmoPure) manifest if present on the TF card."""
    for fname in (MANIFEST_FILENAME, ".atmopure_manifest.json"):
        manifest_path = root / fname
        if manifest_path.is_file():
            try:
                with manifest_path.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
    return {}


def _parse_package3_version(pkg3_path: Path) -> Optional[str]:
    """Parse Atmosphère version from FSS0 header in atmosphere/package3 (offsets 0x39..0x3B)."""
    if not pkg3_path.is_file():
        return None
    try:
        with pkg3_path.open("rb") as f:
            hdr = f.read(0x40)
        if len(hdr) >= 0x3C and hdr[0x20:0x24] == b"FSS0":
            rev, minor, major = hdr[0x39], hdr[0x3A], hdr[0x3B]
            if 0 < major < 20 and minor < 100 and rev < 100:
                return f"{major}.{minor}.{rev}"
    except Exception:
        pass
    return None


def inspect_tf_card(root_path: str | Path) -> TFCardReport:
    """Inspect a Switch TF card directory and detect installed CFW versions & user files."""
    root = Path(root_path)
    report = TFCardReport(root=root)
    if not root.exists() or not root.is_dir():
        return report

    atmo_dir = root / "atmosphere"
    boot_dir = root / "bootloader"
    switch_dir = root / "switch"
    nintendo_dir = root / "Nintendo"

    report.is_valid_switch_sd = any(d.is_dir() for d in (atmo_dir, boot_dir, switch_dir, nintendo_dir))
    manifest = _read_manifest(root)
    manifest_versions = manifest.get("versions", {}) if isinstance(manifest.get("versions"), dict) else {}

    # 1. Detect Atmosphère
    pkg3 = atmo_dir / "package3"
    if pkg3.is_file() or atmo_dir.is_dir():
        report.atmosphere.installed = pkg3.is_file()
        ver = _parse_package3_version(pkg3)
        if ver:
            report.atmosphere.version = ver
            report.atmosphere.source = "fss0"
        elif "atmosphere" in manifest_versions:
            report.atmosphere.version = str(manifest_versions["atmosphere"])
            report.atmosphere.source = "manifest"
        elif pkg3.is_file():
            ver = _scan_binary_version(
                pkg3,
                [
                    r"Atmosphere\s+v?(\d+\.\d+\.\d+)",
                    r"AMS[-_\s]?(\d+\.\d+\.\d+)",
                ],
            )
            if ver:
                report.atmosphere.version = ver
                report.atmosphere.source = "binary"
            else:
                report.atmosphere.version = "已安装 (未知版本号)"
                report.atmosphere.source = "presence"

    # 2. Detect Hekate
    hekate_bins = [
        boot_dir / "update.bin",
        root / "payload.bin",
        *(sorted(boot_dir.glob("payloads/hekate*.bin")) if boot_dir.is_dir() else []),
        *sorted(root.glob("hekate_ctcaer_*.bin")),
    ]
    if boot_dir.is_dir() or any(p.is_file() for p in hekate_bins):
        report.hekate.installed = (boot_dir / "sys" / "nyx.bin").is_file() or any(p.is_file() for p in hekate_bins)
        for p in hekate_bins:
            m = re.search(r"hekate_ctcaer_(\d+\.\d+\.\d+)", p.name, re.IGNORECASE)
            if m:
                report.hekate.version = f"v{m.group(1)}"
                report.hekate.source = "filename"
                break
        if report.hekate.version == "未安装" and report.hekate.installed:
            for p in hekate_bins:
                ver = _scan_binary_version(
                    p,
                    [
                        r"sys_lp0\.bso[\s\S]{0,20}?v(\d+\.\d+\.\d+)",
                        r"hekate\s+v(\d+\.\d+\.\d+)",
                        r"v(\d+\.\d+\.\d+)-Nyx",
                        r"\x00v(\d+\.\d+\.\d+)",
                    ],
                )
                if ver:
                    report.hekate.version = f"v{ver}"
                    report.hekate.source = "binary"
                    break
        if report.hekate.version == "未安装" and report.hekate.installed:
            if "hekate" in manifest_versions:
                report.hekate.version = str(manifest_versions["hekate"])
                report.hekate.source = "manifest"
            else:
                report.hekate.version = "已安装 (未知版本号)"
                report.hekate.source = "presence"

    # 3. Detect sys-patch & legacy sigpatches
    sys_patch_mod = atmo_dir / "contents" / "420000000000000B" / "exefs.nsp"
    sys_patch_ovls = list((switch_dir / ".overlays").glob("*sys-patch*.ovl")) if (switch_dir / ".overlays").is_dir() else []
    if sys_patch_mod.is_file() or sys_patch_ovls:
        report.sys_patch.installed = True
        ver = None
        for p in [*sys_patch_ovls, sys_patch_mod]:
            ver = _scan_binary_version(
                p,
                [
                    r"sys-patch\s+v?(\d+\.\d+\.\d+(?:\.\d+)?)",
                    r"\x00(\d+\.\d+\.\d+\.\d+)\x00",
                    r"\x00(\d+\.\d+\.\d+\.\d+)-[0-9a-f]{6,}",
                ],
            )
            if ver:
                break
        if ver:
            report.sys_patch.version = f"v{ver}"
            report.sys_patch.source = "binary"
        elif "sys_patch" in manifest_versions:
            report.sys_patch.version = str(manifest_versions["sys_patch"])
            report.sys_patch.source = "manifest"
        else:
            report.sys_patch.version = "已安装 (未知版本号)"
            report.sys_patch.source = "presence"

    report.has_legacy_sigpatches = (atmo_dir / "kip_patches").is_dir() or (boot_dir / "patches.ini").is_file()

    # 4. Detect payloads & user personal folders
    report.has_fusee = (boot_dir / "payloads" / "fusee.bin").is_file()
    report.has_root_payload = (root / "payload.bin").is_file()
    report.has_hekate_ipl = (boot_dir / "hekate_ipl.ini").is_file()
    report.has_atmo_config = (atmo_dir / "config").is_dir()
    report.has_system_settings = (atmo_dir / "config" / "system_settings.ini").is_file()
    hosts_dir = atmo_dir / "hosts"
    report.has_atmo_hosts = hosts_dir.is_dir() and any(hosts_dir.iterdir())
    report.has_root_config = (root / "config").is_dir()

    contents_dir = atmo_dir / "contents"
    if contents_dir.is_dir():
        subdirs = [d for d in contents_dir.iterdir() if d.is_dir()]
        report.contents_count = len(subdirs)
        for d in subdirs:
            if (d / "flags" / "boot2.flag").is_file():
                report.boot2_modules.append(d.name)

    if switch_dir.is_dir():
        report.switch_nro_count = len(list(switch_dir.rglob("*.nro")))

    return report


def _is_drive_accessible(drive: str) -> bool:
    """Return True if the Windows volume root (e.g. 'F:\\') is still mounted and accessible."""
    try:
        return Path(f"{drive}\\").exists()
    except OSError:
        return False


def _eject_via_win32(drive: str, retries: int = 5, retry_delay: float = 0.3) -> tuple[bool, str]:
    """Flush, lock, dismount, and eject a Windows volume via native kernel32 DeviceIoControl."""
    import ctypes
    import time
    from ctypes import wintypes

    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    FILE_SHARE_READ = 0x00000001
    FILE_SHARE_WRITE = 0x00000002
    OPEN_EXISTING = 3
    INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value

    FSCTL_LOCK_VOLUME = 0x00090018
    FSCTL_DISMOUNT_VOLUME = 0x00090020
    IOCTL_STORAGE_MEDIA_REMOVAL = 0x002D4804
    IOCTL_STORAGE_EJECT_MEDIA = 0x002D4808

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.FlushFileBuffers.argtypes = [wintypes.HANDLE]
    kernel32.FlushFileBuffers.restype = wintypes.BOOL
    kernel32.DeviceIoControl.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
    ]
    kernel32.DeviceIoControl.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    volume_path = f"\\\\.\\{drive}"
    handle = kernel32.CreateFileW(
        volume_path,
        GENERIC_READ | GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        None,
        OPEN_EXISTING,
        0,
        None,
    )
    if handle == INVALID_HANDLE_VALUE:
        err = ctypes.get_last_error()
        return False, f"无法打开卷 {drive}\\ (WinError {err})"

    bytes_returned = wintypes.DWORD(0)
    try:
        # 1. Flush pending writes
        kernel32.FlushFileBuffers(handle)

        # 2. Lock volume with retry (Explorer / antivirus may hold transient handles)
        locked = False
        last_err = 0
        for _ in range(max(1, retries)):
            if kernel32.DeviceIoControl(handle, FSCTL_LOCK_VOLUME, None, 0, None, 0, ctypes.byref(bytes_returned), None):
                locked = True
                break
            last_err = ctypes.get_last_error()
            time.sleep(retry_delay)

        if not locked:
            return False, f"卷 {drive}\\ 正被其他程序占用，锁定失败 (WinError {last_err})"

        # 3. Dismount filesystem
        if not kernel32.DeviceIoControl(handle, FSCTL_DISMOUNT_VOLUME, None, 0, None, 0, ctypes.byref(bytes_returned), None):
            err = ctypes.get_last_error()
            return False, f"卸载 {drive}\\ 文件系统失败 (WinError {err})"

        # 4. Allow media removal & eject (PREVENT_MEDIA_REMOVAL = 0)
        prevent = (ctypes.c_byte * 1)(0)
        kernel32.DeviceIoControl(handle, IOCTL_STORAGE_MEDIA_REMOVAL, prevent, 1, None, 0, ctypes.byref(bytes_returned), None)
        ejected = bool(
            kernel32.DeviceIoControl(handle, IOCTL_STORAGE_EJECT_MEDIA, None, 0, None, 0, ctypes.byref(bytes_returned), None)
        )
        if not ejected:
            err = ctypes.get_last_error()
            return False, f"弹出介质失败 (WinError {err})"
        return True, ""
    finally:
        kernel32.CloseHandle(handle)


def _eject_via_shell(drive: str) -> None:
    ps_cmd = (
        f"$sh = New-Object -ComObject Shell.Application; "
        f"$item = $sh.Namespace(17).ParseName('{drive}'); "
        f"if ($null -ne $item) {{ $item.InvokeVerb('Eject') }}"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
        capture_output=True,
        text=True,
        timeout=15,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        check=False,
    )


def eject_tf_drive(path_str: str) -> tuple[bool, str]:
    """Safely flush, lock, dismount, and eject a Windows removable drive, verifying the result."""
    import time

    p = Path(path_str.strip())
    drive = p.drive.upper()  # e.g. "F:"
    if not drive or len(drive) != 2 or drive[1] != ":" or not drive[0].isalpha():
        return False, f"无效的盘符路径: {path_str}"

    if not _is_drive_accessible(drive):
        return False, f"未检测到可访问的盘符 {drive}\\"

    try:
        win32_ok, win32_err = _eject_via_win32(drive)
        if win32_ok:
            for _ in range(6):
                if not _is_drive_accessible(drive):
                    return True, f"已安全卸载并弹出 {drive}\\，现在可以放心拔出 TF 卡。"
                time.sleep(0.2)
            return True, f"已刷新缓存、卸载文件系统并发送弹出指令 ({drive}\\)，可安全拔出 TF 卡。"

        # Fallback: Shell.Application Eject verb (handles some USB card readers), then verify.
        _eject_via_shell(drive)
        for _ in range(10):
            if not _is_drive_accessible(drive):
                return True, f"已安全弹出 {drive}\\，现在可以放心拔出 TF 卡。"
            time.sleep(0.25)

        return False, f"未能弹出 {drive}\\：{win32_err}。请关闭正在访问该盘符的窗口或程序后再试。"
    except Exception as exc:
        return False, f"安全弹出失败: {exc}"
