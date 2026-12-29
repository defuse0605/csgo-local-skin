#!/usr/bin/env python3
"""Regenerate package.json, the application integrity manifest.

package.json is not an npm config. start.py hashes the listed files as raw
bytes, so this script must run after line endings are normalized.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_ROOTS = ("08-player", "04-local-inventory")
SKIP_DIRS = {
    ".git",
    ".github",
    "dist",
    "build",
    "runtime",
    "__pycache__",
    "local",
    "local-records",
    "tests",
}
SKIP_NAMES = {
    ".DS_Store",
    "Thumbs.db",
    "release.json",
    "shared-looks.json",
    "active-session.json",
    "inventory.lock",
    "preview.lock",
    "shared-looks.lock",
}
SKIP_SUFFIXES = {".pyc", ".pyo", ".backup", ".stage", ".tmp", ".log", ".lock"}


def _skip(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    if any(part in SKIP_DIRS for part in rel.parts):
        return True
    if path.name in SKIP_NAMES or path.suffix.lower() in SKIP_SUFFIXES:
        return True
    return False


def git_tracked(root: Path) -> list[Path] | None:
    try:
        raw = subprocess.check_output(
            ["git", "-C", str(root), "ls-files", "-z"],
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    files = []
    for name in raw.decode("utf-8").split("\0"):
        if not name:
            continue
        path = root / name
        if path.is_file():
            files.append(path)
    return files


def app_files(root: Path) -> list[Path]:
    files = [root / "start.py"]
    for base in APP_ROOTS:
        folder = root / base
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if path.is_file() and not _skip(path, root):
                files.append(path)
    unique = []
    seen = set()
    for path in files:
        key = path.relative_to(root).as_posix()
        if key not in seen and path.is_file():
            seen.add(key)
            unique.append(path)
    return sorted(unique, key=lambda p: p.relative_to(root).as_posix())


def app_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in app_files(root)
    }


def write_manifest(root: Path) -> dict[str, str]:
    manifest = app_manifest(root)
    target = root / "package.json"
    target.write_bytes((json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Regenerate the package.json integrity manifest.")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = write_manifest(root)
    print(f"wrote {root / 'package.json'} ({len(manifest)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
