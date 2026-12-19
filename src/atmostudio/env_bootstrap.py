# -*- coding: utf-8 -*-
"""Runtime system-level Python & pip dependency bootstrapper for frozen Windows EXE builds.

Behavior:
- When a valid system Python 3.8+ (with tkinter) and all packages from requirements.txt
  are already present, returns silently without opening any console window.
- When system Python or required packages are missing, allocates a visible UTF-8 console
  window via Windows AllocConsole(), informs the user clearly, performs automatic
  installation (winget -> official Python 3.12 installer -> pip install), and then
  closes the temporary console so the GUI starts automatically.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import TextIO

from atmostudio.app_config import REQUIREMENTS_FILE, RUNTIME_CACHE_DIR, ensure_runtime_dirs
from atmostudio.check_deps import parse_requirement_names

PYTHON_INSTALLER_VERSION = "3.12.8"
PYTHON_INSTALLER_URL = f"https://www.python.org/ftp/python/{PYTHON_INSTALLER_VERSION}/python-{PYTHON_INSTALLER_VERSION}-amd64.exe"
PYTHON_INSTALLER_FILENAME = f"python-{PYTHON_INSTALLER_VERSION}-amd64.exe"

_PROBE_SCRIPT = (
    "import sys, tkinter; "
    "raise SystemExit(0 if sys.version_info >= ({major}, {minor}) else 1)"
)

_CHECK_PKGS_SCRIPT = (
    "import importlib.metadata, json, sys; "
    "pkgs = json.loads(sys.argv[1]); "
    "missing = []; "
    "\nfor p in pkgs:\n"
    "    try:\n"
    "        importlib.metadata.distribution(p)\n"
    "    except importlib.metadata.PackageNotFoundError:\n"
    "        missing.append(p)\n"
    "print(json.dumps(missing))"
)


def _creation_no_window_flag() -> int:
    if os.name == "nt":
        return int(getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
    return 0


def _is_windows_store_stub(path: Path) -> bool:
    return "windowsapps" in str(path).lower()


def _candidate_system_pythons() -> list[Path]:
    """Enumerate candidate system Python executables (excluding Windows Store stubs)."""
    candidates: list[Path] = []
    seen: set[str] = set()

    def add(p: Path | str | None) -> None:
        if not p:
            return
        path = Path(p)
        key = str(path).lower()
        if key in seen or _is_windows_store_stub(path):
            return
        seen.add(key)
        candidates.append(path)

    for cmd_name in ("python", "python3"):
        found = shutil.which(cmd_name)
        if found:
            add(found)

    py_launcher = shutil.which("py")
    if py_launcher and not _is_windows_store_stub(Path(py_launcher)):
        try:
            proc = subprocess.run(
                [py_launcher, "-3", "-c", "import sys; print(sys.executable)"],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=_creation_no_window_flag(),
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                add(proc.stdout.strip().splitlines()[-1].strip())
        except Exception:
            pass

    roots: list[Path] = []
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        roots.append(Path(local_app) / "Programs" / "Python")
    for env_key in ("ProgramFiles", "ProgramFiles(x86)"):
        val = os.environ.get(env_key)
        if val:
            roots.append(Path(val))

    for root in roots:
        if not root.is_dir():
            continue
        for sub in sorted(root.glob("Python3*"), key=lambda x: x.name, reverse=True):
            exe = sub / "python.exe"
            if exe.is_file():
                add(exe)

    return candidates


def _is_valid_python(python_exe: Path, min_version: tuple[int, int] = (3, 8)) -> bool:
    if not python_exe.is_file() or _is_windows_store_stub(python_exe):
        return False
    code = _PROBE_SCRIPT.format(major=min_version[0], minor=min_version[1])
    try:
        proc = subprocess.run(
            [str(python_exe), "-c", code],
            capture_output=True,
            timeout=15,
            creationflags=_creation_no_window_flag(),
            check=False,
        )
        return proc.returncode == 0
    except Exception:
        return False


def find_system_python(min_version: tuple[int, int] = (3, 8)) -> Path | None:
    """Return the first valid system-level python.exe (>= min_version with tkinter)."""
    for exe in _candidate_system_pythons():
        if _is_valid_python(exe, min_version=min_version):
            return exe
    return None


def find_missing_packages_for_python(python_exe: Path, req_file: Path = REQUIREMENTS_FILE) -> list[str]:
    """Check which packages listed in req_file are missing in the given system Python."""
    import json

    pkgs = parse_requirement_names(req_file)
    if not pkgs:
        return []
    try:
        proc = subprocess.run(
            [str(python_exe), "-c", _CHECK_PKGS_SCRIPT, json.dumps(pkgs)],
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=_creation_no_window_flag(),
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            data = json.loads(proc.stdout.strip().splitlines()[-1])
            if isinstance(data, list):
                return [str(x) for x in data]
    except Exception:
        pass
    return pkgs


class _TempConsole:
    """Manages an explicit Windows console window allocated via AllocConsole()."""

    def __init__(self, title: str = "AtmoStudio 环境初始化") -> None:
        self.title = title
        self._allocated = False
        self._streams: list[TextIO] = []
        self._orig_stdout = sys.stdout
        self._orig_stderr = sys.stderr
        self._orig_stdin = sys.stdin

    def open(self) -> None:
        if os.name != "nt":
            return
        if self._allocated:
            return
        kernel32 = ctypes.windll.kernel32
        if kernel32.GetConsoleWindow():
            return
        if kernel32.AllocConsole():
            self._allocated = True
            kernel32.SetConsoleOutputCP(65001)
            kernel32.SetConsoleCP(65001)
            kernel32.SetConsoleTitleW(self.title)
            out_f = open("CONOUT$", "w", encoding="utf-8", errors="replace", buffering=1)
            err_f = open("CONOUT$", "w", encoding="utf-8", errors="replace", buffering=1)
            in_f = open("CONIN$", "r", encoding="utf-8", errors="replace")
            self._streams = [out_f, err_f, in_f]
            sys.stdout = out_f
            sys.stderr = err_f
            sys.stdin = in_f

    def wait_enter(self, message: str = "\n请按回车键退出...") -> None:
        try:
            print(message, flush=True)
            if sys.stdin:
                sys.stdin.readline()
        except Exception:
            time.sleep(3)

    def close(self) -> None:
        if not self._allocated:
            return
        sys.stdout = self._orig_stdout
        sys.stderr = self._orig_stderr
        sys.stdin = self._orig_stdin
        for s in self._streams:
            try:
                s.close()
            except Exception:
                pass
        self._streams.clear()
        try:
            ctypes.windll.kernel32.FreeConsole()
        except Exception:
            pass
        self._allocated = False


def _download_file_with_progress(url: str, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "AtmoStudio-Bootstrap"})
    with urllib.request.urlopen(req, timeout=60) as resp, dst.open("wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        downloaded = 0
        last_pct = -1
        while True:
            chunk = resp.read(1024 * 64)
            if not chunk:
                break
            out.write(chunk)
            downloaded += len(chunk)
            if total > 0:
                pct = int(downloaded * 100 / total)
                if pct != last_pct and (pct % 5 == 0 or pct == 100):
                    last_pct = pct
                    mb_done = downloaded / (1024 * 1024)
                    mb_all = total / (1024 * 1024)
                    print(f"\r[AtmoStudio] 下载进度: {pct:3d}% ({mb_done:.1f} / {mb_all:.1f} MB)", end="", flush=True)
        print("", flush=True)


def install_system_python(cache_dir: Path | None = None) -> Path | None:
    """Install system-level Python 3.12 visibly in the active console and return its path."""
    target_cache = cache_dir or RUNTIME_CACHE_DIR
    target_cache.mkdir(parents=True, exist_ok=True)

    winget = shutil.which("winget")
    if winget:
        print("\n[AtmoStudio] 正在通过 winget 自动安装 Python 3.12（请耐心等待）...", flush=True)
        proc = subprocess.run(
            [
                winget,
                "install",
                "-e",
                "--id",
                "Python.Python.3.12",
                "--scope",
                "user",
                "--accept-package-agreements",
                "--accept-source-agreements",
            ],
            check=False,
        )
        py_exe = find_system_python()
        if py_exe:
            return py_exe
        print(f"[AtmoStudio] winget 未能完成安装 (code={proc.returncode})，切换为官方安装包下载...", flush=True)

    installer_path = target_cache / PYTHON_INSTALLER_FILENAME
    print(f"\n[AtmoStudio] 正在从官方源下载 Python {PYTHON_INSTALLER_VERSION} 安装包...", flush=True)
    print(f"[AtmoStudio] 地址: {PYTHON_INSTALLER_URL}", flush=True)
    try:
        _download_file_with_progress(PYTHON_INSTALLER_URL, installer_path)
    except Exception as exc:
        print(f"\n[错误] 下载 Python 安装包失败: {exc}", flush=True)
        return None

    print(f"\n[AtmoStudio] 正在运行 Python {PYTHON_INSTALLER_VERSION} 安装程序（请勿关闭窗口）...", flush=True)
    proc = subprocess.run(
        [
            str(installer_path),
            "/passive",
            "InstallAllUsers=0",
            "PrependPath=1",
            "Include_pip=1",
            "Include_tcltk=1",
            "Include_test=0",
        ],
        check=False,
    )
    if proc.returncode != 0:
        print(f"\n[错误] Python 安装失败或被取消 (code={proc.returncode})。", flush=True)
        return None

    return find_system_python()


def install_packages_for_python(python_exe: Path, req_file: Path = REQUIREMENTS_FILE) -> bool:
    """Install missing requirements into the given system Python with visible output."""
    if not req_file.is_file():
        return True
    print(f"\n[AtmoStudio] 正在使用 {python_exe} 安装所需依赖包...", flush=True)
    proc = subprocess.run(
        [str(python_exe), "-m", "pip", "install", "-r", str(req_file)],
        check=False,
    )
    return proc.returncode == 0


def ensure_runtime_python_env(req_file: Path = REQUIREMENTS_FILE) -> bool:
    """Ensure system-level Python and required packages exist.

    Returns True when the environment is ready and the GUI should start.
    Returns False if installation failed and the user was notified in the console.
    """
    ensure_runtime_dirs()

    py_exe = find_system_python()
    missing_pkgs = find_missing_packages_for_python(py_exe, req_file) if py_exe else parse_requirement_names(req_file)

    # Fast path: system Python and all packages already present -> stay silent, no console popup.
    if py_exe and not missing_pkgs:
        return True

    console = _TempConsole()
    console.open()
    try:
        print("=" * 60, flush=True)
        print("  AtmoStudio 首次运行环境初始化", flush=True)
        print("=" * 60, flush=True)

        if not py_exe:
            print("\n未检测到可用的系统级 Python 环境（3.8+ 且包含 tkinter）。", flush=True)
            print("即将自动为您下载并安装 Python 3.12 及所需依赖包；", flush=True)
            print("安装完成后会自动启动 AtmoStudio，期间请勿关闭此窗口。\n", flush=True)
            py_exe = install_system_python(RUNTIME_CACHE_DIR)
            if not py_exe:
                print("\n[失败] 未能自动安装系统 Python。", flush=True)
                print("请手动前往 https://www.python.org/downloads/ 下载安装 Python 3.12", flush=True)
                print('安装时请务必勾选 "Add python.exe to PATH"。', flush=True)
                console.wait_enter("\n请按回车键退出...")
                return False
            print(f"\n[完成] 已就绪系统 Python: {py_exe}", flush=True)
            missing_pkgs = find_missing_packages_for_python(py_exe, req_file)
        else:
            print(f"\n已检测到系统 Python: {py_exe}", flush=True)

        if missing_pkgs:
            print(f"\n检测到缺少以下依赖包: {', '.join(missing_pkgs)}", flush=True)
            print("正在自动为您安装，安装完成后将自动启动 AtmoStudio...\n", flush=True)
            if not install_packages_for_python(py_exe, req_file):
                print("\n[失败] 自动安装依赖包失败，请检查网络连接后重试。", flush=True)
                console.wait_enter("\n请按回车键退出...")
                return False
            print("\n[完成] 所需依赖包安装完成！", flush=True)

        print("\n环境准备完成，正在自动启动 AtmoStudio...", flush=True)
        time.sleep(1.5)
        return True
    finally:
        console.close()
