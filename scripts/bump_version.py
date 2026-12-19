# -*- coding: utf-8 -*-
"""Semantic version bumper and CHANGELOG updater for AtmoStudio."""

from __future__ import annotations

import argparse
import re
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INIT_FILE = PROJECT_ROOT / "src" / "atmostudio" / "__init__.py"
CHANGELOG_FILE = PROJECT_ROOT / "CHANGELOG.md"

_VERSION_RE = re.compile(r'^(APP_VERSION\s*=\s*")(\d+)\.(\d+)\.(\d+)(")\s*$', re.MULTILINE)


def read_version(init_file: Path = INIT_FILE) -> tuple[int, int, int]:
    text = init_file.read_text(encoding="utf-8")
    m = _VERSION_RE.search(text)
    if not m:
        raise ValueError(f"Could not find APP_VERSION in {init_file}")
    return int(m.group(2)), int(m.group(3)), int(m.group(4))


def format_version(ver: tuple[int, int, int]) -> str:
    return f"{ver[0]}.{ver[1]}.{ver[2]}"


def compute_next_version(current: tuple[int, int, int], part: str) -> tuple[int, int, int]:
    major, minor, patch = current
    if part == "major":
        return (major + 1, 0, 0)
    if part == "minor":
        return (major, minor + 1, 0)
    if part == "patch":
        return (major, minor, patch + 1)
    raise ValueError(f"Unsupported bump part: {part}")


def _update_changelog(changelog_file: Path, new_version: str, notes: list[str], release_date: str) -> None:
    bullet_lines = "\n".join(f"- {n.strip()}" for n in notes if n.strip())
    if not bullet_lines:
        bullet_lines = "- 版本更新与常规维护。"
    entry = f"## v{new_version} ({release_date})\n{bullet_lines}\n"

    if changelog_file.is_file():
        existing = changelog_file.read_text(encoding="utf-8")
        if existing.lstrip().startswith("# "):
            header, _, rest = existing.partition("\n")
            rest_stripped = rest.lstrip("\r\n")
            updated = f"{header}\n\n{entry}\n{rest_stripped}" if rest_stripped else f"{header}\n\n{entry}"
        else:
            updated = f"# Changelog\n\n{entry}\n{existing.lstrip()}"
    else:
        updated = f"# Changelog\n\n{entry}"

    changelog_file.write_text(updated, encoding="utf-8", newline="\n")


def bump_version(
    part: str,
    notes: list[str] | None = None,
    init_file: Path = INIT_FILE,
    changelog_file: Path = CHANGELOG_FILE,
    dry_run: bool = False,
    release_date: str | None = None,
) -> tuple[str, str]:
    text = init_file.read_text(encoding="utf-8")
    current = read_version(init_file)
    next_ver = compute_next_version(current, part)
    old_str = format_version(current)
    new_str = format_version(next_ver)

    if dry_run:
        return old_str, new_str

    updated_text, count = _VERSION_RE.subn(rf"\g<1>{new_str}\g<5>", text, count=1)
    if count != 1:
        raise RuntimeError(f"Failed to update APP_VERSION in {init_file}")
    init_file.write_text(updated_text, encoding="utf-8", newline="\n")

    if changelog_file is not None:
        _update_changelog(
            changelog_file=changelog_file,
            new_version=new_str,
            notes=notes or [],
            release_date=release_date or date.today().isoformat(),
        )
    return old_str, new_str


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read or bump AtmoStudio APP_VERSION (SemVer).")
    parser.add_argument("part", nargs="?", choices=("major", "minor", "patch"), help="Version segment to increment.")
    parser.add_argument("--print", dest="print_only", action="store_true", help="Print current APP_VERSION and exit.")
    parser.add_argument("--note", action="append", default=[], help="Changelog bullet entry (repeatable).")
    parser.add_argument("--dry-run", action="store_true", help="Show what would change without modifying files.")
    args = parser.parse_args(argv)

    if args.print_only:
        print(format_version(read_version()))
        return 0

    if not args.part:
        parser.error("Specify one of: major, minor, patch (or use --print).")

    old_v, new_v = bump_version(args.part, notes=args.note, dry_run=args.dry_run)
    prefix = "[dry-run] " if args.dry_run else ""
    print(f"{prefix}{old_v} -> {new_v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
