# -*- coding: utf-8 -*-
"""Automatic dependency checker and installer for requirements files."""

from __future__ import annotations

import argparse
import importlib.metadata
import re
import subprocess
import sys
from pathlib import Path

from atmostudio.app_config import REQUIREMENTS_FILE as DEFAULT_REQUIREMENTS_FILE

_PKG_NAME_RE = re.compile(r"^\s*([A-Za-z0-9_.\-]+)")


def parse_requirement_names(req_file: Path) -> list[str]:
    """Parse top-level package names from requirements.txt, ignoring comments and blanks."""
    if not req_file.is_file():
        return []
    names: list[str] = []
    for raw_line in req_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        m = _PKG_NAME_RE.match(line)
        if m:
            names.append(m.group(1))
    return names


def find_missing_packages(req_file: Path = DEFAULT_REQUIREMENTS_FILE) -> list[str]:
    """Return a list of packages declared in req_file that are not installed in the current Python."""
    missing: list[str] = []
    for pkg in parse_requirement_names(req_file):
        try:
            importlib.metadata.distribution(pkg)
        except importlib.metadata.PackageNotFoundError:
            missing.append(pkg)
    return missing


def ensure_dependencies(req_file: Path = DEFAULT_REQUIREMENTS_FILE) -> int:
    """Check req_file and install missing packages via pip if needed."""
    if getattr(sys, "frozen", False):
        return 0

    missing = find_missing_packages(req_file)
    if not missing:
        return 0

    print(f"[AtmoStudio] Missing dependencies detected: {', '.join(missing)}")
    print(f"[AtmoStudio] Installing from {req_file.name} ...")
    cmd = [sys.executable, "-m", "pip", "install", "-r", str(req_file)]
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        print("[Error] Failed to install dependencies via pip.")
        return result.returncode

    print("[AtmoStudio] Dependencies installed successfully.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check and install Python dependencies.")
    parser.add_argument(
        "--requirements",
        action="append",
        dest="requirements",
        help="Path to a requirements file (can be passed multiple times).",
    )
    args = parser.parse_args(argv)
    req_files = [Path(p) for p in args.requirements] if args.requirements else [DEFAULT_REQUIREMENTS_FILE]
    for req_file in req_files:
        rc = ensure_dependencies(req_file)
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
