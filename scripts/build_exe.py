# -*- coding: utf-8 -*-
"""PyInstaller build orchestrator for AtmoStudio Windows EXE."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
INIT_FILE = SRC_DIR / "atmostudio" / "__init__.py"
ENTRYPOINT = SRC_DIR / "atmostudio" / "main.py"
ICON_FILE = PROJECT_ROOT / "assets" / "atmostudio.ico"
ASSETS_DIR = PROJECT_ROOT / "assets"
PRESETS_DIR = PROJECT_ROOT / "presets"
REQUIREMENTS_FILE = PROJECT_ROOT / "requirements.txt"
BUILD_DIR = PROJECT_ROOT / "build"
WORK_DIR = BUILD_DIR / "pyinstaller"
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_LOG_FILE = BUILD_DIR / "build.log"

_STAGE_RULES: list[tuple[str, int, str]] = [
    ("Initializing module dependency graph", 18, "正在分析模块依赖图..."),
    ("Analyzing main.py", 28, "正在解析入口与核心源码..."),
    ("Processing standard module hook", 42, "正在处理依赖钩子 (tkinter/PIL)..."),
    ("Performing binary vs. data reclassification", 50, "正在整理资源与二进制文件..."),
    ("Looking for dynamic libraries", 58, "正在收集动态链接库..."),
    ("Building PYZ", 68, "正在打包 Python 字节码 (PYZ)..."),
    ("Building PKG", 78, "正在压缩封装单文件归档 (PKG)..."),
    ("Copying bootloader EXE", 86, "正在生成 Windows EXE 外壳..."),
    ("Copying icon to EXE", 90, "正在写入图标与版本信息..."),
    ("Fixing EXE headers", 95, "正在修正 EXE 文件头..."),
    ("Build complete!", 98, "正在校验最终产物..."),
]


def _render_progress(percent: int, label: str, elapsed: float, bar_width: int = 28) -> None:
    pct = max(0, min(100, int(percent)))
    filled = int(bar_width * pct / 100)
    bar = "█" * filled + "░" * (bar_width - filled)
    line = f"\r[{bar}] {pct:3d}% | {elapsed:4.1f}s | {label:<30}"
    sys.stdout.write(line)
    sys.stdout.flush()


def _read_app_meta() -> tuple[str, str]:
    text = INIT_FILE.read_text(encoding="utf-8")
    name_m = re.search(r'^APP_NAME\s*=\s*"([^"]+)"', text, re.MULTILINE)
    ver_m = re.search(r'^APP_VERSION\s*=\s*"(\d+\.\d+\.\d+)"', text, re.MULTILINE)
    if not name_m or not ver_m:
        raise ValueError(f"Could not parse APP_NAME / APP_VERSION from {INIT_FILE}")
    return name_m.group(1), ver_m.group(1)


def _write_version_info(app_name: str, app_version: str, exe_filename: str, out_path: Path) -> Path:
    parts = [int(x) for x in app_version.split(".")]
    ver_tuple = (parts[0], parts[1], parts[2], 0)
    content = f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={ver_tuple},
    prodvers={ver_tuple},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '080404B0',
        [
          StringStruct('CompanyName', 'AtmoStudio'),
          StringStruct('FileDescription', '{app_name} - Switch Atmosphere Workbench'),
          StringStruct('FileVersion', '{app_version}'),
          StringStruct('InternalName', '{app_name}'),
          StringStruct('OriginalFilename', '{exe_filename}'),
          StringStruct('ProductName', '{app_name}'),
          StringStruct('ProductVersion', '{app_version}')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8", newline="\n")
    return out_path


def build_exe(mode: str = "onefile", clean: bool = True) -> Path:
    app_name, app_version = _read_app_meta()
    exe_stem = f"{app_name}_v{app_version}"
    exe_filename = f"{exe_stem}.exe"

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    version_file = _write_version_info(app_name, app_version, exe_filename, BUILD_DIR / "version_info.txt")

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        f"--{mode}",
        "--windowed",
        "--name",
        exe_stem,
        "--paths",
        str(SRC_DIR),
        "--distpath",
        str(DIST_DIR),
        "--workpath",
        str(WORK_DIR),
        "--specpath",
        str(BUILD_DIR),
        "--version-file",
        str(version_file),
        "--add-data",
        f"{ASSETS_DIR};assets",
        "--add-data",
        f"{PRESETS_DIR};presets",
        "--add-data",
        f"{REQUIREMENTS_FILE};.",
        "--hidden-import",
        "tkinter",
        "--hidden-import",
        "PIL.Image",
        "--hidden-import",
        "PIL.ImageTk",
        "--hidden-import",
        "PIL.ImageOps",
        "--exclude-module",
        "numpy",
        "--exclude-module",
        "scipy",
        "--exclude-module",
        "pandas",
        "--exclude-module",
        "matplotlib",
        "--exclude-module",
        "IPython",
        "--exclude-module",
        "jupyter",
        "--exclude-module",
        "PyQt5",
        "--exclude-module",
        "PyQt6",
        "--exclude-module",
        "PySide2",
        "--exclude-module",
        "PySide6",
        "--exclude-module",
        "cryptography",
        "--exclude-module",
        "bcrypt",
        "--exclude-module",
        "nacl",
        "--exclude-module",
        "lxml",
        "--exclude-module",
        "pytest",
        "--exclude-module",
        "PIL.ImageQt",
    ]
    if clean:
        cmd.append("--clean")
    if ICON_FILE.is_file():
        cmd.extend(["--icon", str(ICON_FILE)])
    cmd.append(str(ENTRYPOINT))

    start_ts = time.monotonic()
    cur_pct = 5
    cur_label = "正在准备构建环境..."
    print(f"[AtmoStudio Build] 正在构建 {exe_filename} (mode={mode})")
    print(f"[AtmoStudio Build] 详细日志: {BUILD_LOG_FILE}")
    _render_progress(cur_pct, cur_label, 0.0)

    tail_lines: list[str] = []
    with BUILD_LOG_FILE.open("w", encoding="utf-8", errors="replace") as log_f:
        proc = subprocess.Popen(
            cmd,
            cwd=str(PROJECT_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            log_f.write(raw_line)
            stripped = raw_line.strip()
            if stripped:
                tail_lines.append(stripped)
                if len(tail_lines) > 25:
                    tail_lines.pop(0)
            matched = False
            for marker, pct, label in _STAGE_RULES:
                if marker in raw_line and pct >= cur_pct:
                    cur_pct = pct
                    cur_label = label
                    matched = True
                    break
            if not matched and "Analyzing " in raw_line and "main.py" in raw_line and cur_pct < 28:
                cur_pct = 28
                cur_label = "正在解析入口与核心源码..."
            elif not matched and "Processing standard module hook" in raw_line and 42 <= cur_pct < 48:
                cur_pct += 1
            _render_progress(cur_pct, cur_label, time.monotonic() - start_ts)

        rc = proc.wait()

    if rc != 0:
        sys.stdout.write("\n")
        print(f"[AtmoStudio Build] FAILED (exit code={rc}). 最近日志：")
        for ln in tail_lines[-15:]:
            print(f"  {ln}")
        raise SystemExit(rc)

    output_exe = DIST_DIR / exe_filename if mode == "onefile" else DIST_DIR / exe_stem / exe_filename
    if not output_exe.is_file() or output_exe.stat().st_size == 0:
        sys.stdout.write("\n")
        raise RuntimeError(f"Expected EXE was not produced: {output_exe}")

    elapsed = time.monotonic() - start_ts
    _render_progress(100, "打包完成！", elapsed)
    sys.stdout.write("\n")
    size_mb = output_exe.stat().st_size / (1024 * 1024)
    print(f"[AtmoStudio Build] SUCCESS: {output_exe} ({size_mb:.2f} MB, 耗时 {elapsed:.1f}s)")
    return output_exe


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build AtmoStudio Windows EXE via PyInstaller.")
    parser.add_argument("--onedir", action="store_true", help="Build a portable folder instead of a single-file EXE.")
    parser.add_argument("--no-clean", action="store_true", help="Skip PyInstaller cache clean.")
    args = parser.parse_args(argv)

    mode = "onedir" if args.onedir else "onefile"
    build_exe(mode=mode, clean=not args.no_clean)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
