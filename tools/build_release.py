#!/usr/bin/env python3
"""Build the portable release ZIP from git-tracked source files and a supplied runtime.

Usage:
    python tools/build_release.py --runtime "D:\\path\\to\\CSGO-Portable\\runtime"

The runtime directory is the bundled Python/numpy/Pillow/Tk tree used by the
existing portable build. It is not part of the source repository.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from write_manifest import SKIP_DIRS, SKIP_NAMES, SKIP_SUFFIXES, app_manifest, git_tracked

# Required third-party texts under <runtime>/licenses. Keep in sync with
# THIRD_PARTY_NOTICES.md; a release must not silently omit runtime licenses.
REQUIRED_LICENSES = (
    "OpenSSL-Apache-2.0.txt",
    "OpenSSL-3.5.10-Notice.txt",
    "zlib-LICENSE.txt",
    "libffi-LICENSE.txt",
    "expat-LICENSE.txt",
    "XZ-Utils-COPYING.txt",
    "XZ-Utils-0BSD.txt",
    "SQLite-Public-Domain.txt",
    "bzip2-LICENSE.txt",
    "Python-3.12-PSF-LICENSE.txt",
    "Python-3.12-incorporated-software.txt",
    "numpy-2.3.5-LICENSE.txt",
    "Pillow-13.0.0-LICENSE.txt",
    "Tcl-license.terms",
    "Tk-license.terms",
    "Microsoft-VCRuntime.txt",
    "README.md",
)

# Fallback when the tree is not a git checkout. Keep this list explicit.
ALLOWLIST = (
    ".gitattributes",
    ".gitignore",
    "LICENSE",
    "README.md",
    "THIRD_PARTY_NOTICES.md",
    "package.json",
    "requirements.txt",
    "start.py",
    "使用说明.txt",
    "启动换肤.cmd",
    "恢复原版.cmd",
    "自检.cmd",
    "tools/build_release.py",
    "tools/write_manifest.py",
)


def _excluded(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    if any(part in SKIP_DIRS or part in {".git", "dist", "build"} for part in rel.parts):
        return True
    if path.name in SKIP_NAMES or path.suffix.lower() in SKIP_SUFFIXES:
        return True
    if path.name.endswith(".backup") or path.suffix.lower() in {".backup", ".log"}:
        return True
    return False


def release_files(root: Path) -> list[Path]:
    tracked = git_tracked(root)
    files: list[Path] = []
    if tracked is not None:
        for path in tracked:
            if path.is_file() and not _excluded(path, root):
                files.append(path)
    else:
        for name in ALLOWLIST:
            path = root / name
            if path.is_file() and not _excluded(path, root):
                files.append(path)
        for base in ("08-player", "04-local-inventory"):
            folder = root / base
            if not folder.is_dir():
                continue
            for path in sorted(folder.rglob("*")):
                if path.is_file() and not _excluded(path, root):
                    files.append(path)
    unique = []
    seen = set()
    for path in files:
        key = path.resolve()
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return sorted(unique, key=lambda p: p.relative_to(root).as_posix())


def copy_release_tree(root: Path, stage: Path) -> None:
    for path in release_files(root):
        dest = stage / path.relative_to(root)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runtime", required=True, type=Path, help="bundled runtime directory (python.exe etc.)")
    ap.add_argument("--version", default="1.0.1")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    args = ap.parse_args()

    runtime = args.runtime.resolve()
    if not (runtime / "python.exe").is_file() or not (runtime / "pythonw.exe").is_file():
        print("runtime must contain python.exe and pythonw.exe:", runtime, file=sys.stderr)
        return 1
    missing = [name for name in REQUIRED_LICENSES if not (runtime / "licenses" / name).is_file()]
    if missing:
        print("runtime is missing third-party license files under licenses/:", ", ".join(missing), file=sys.stderr)
        return 1

    name = f"CSGO-Local-Skin-v{args.version}"
    args.out.mkdir(parents=True, exist_ok=True)
    stage = args.out / name
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir()
    copy_release_tree(ROOT, stage)
    shutil.copytree(runtime, stage / "runtime")
    # The manifest must be generated after the clean tree is in place.
    (stage / "package.json").write_text(
        json.dumps(app_manifest(stage), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    archive = args.out / f"{name}.zip"
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                zf.write(path, f"{name}/{path.relative_to(stage).as_posix()}")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    print("built", archive, f"{archive.stat().st_size / 1024 / 1024:.1f} MiB", digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
