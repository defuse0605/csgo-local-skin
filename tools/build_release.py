#!/usr/bin/env python3
"""Build the portable release ZIP from this repository and a supplied runtime.

Usage:
    python tools/build_release.py --runtime "D:\\path\\to\\CSGO-Portable\\runtime"

The runtime directory is the bundled Python/numpy/Pillow/Tk tree used by the
existing portable build. It is not part of the source repository.
"""
import argparse
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_ROOTS = ("08-player", "04-local-inventory")
SKIP_DIRS = {".git", ".github", "dist", "build", "runtime", "__pycache__", "local", "local-records"}
SKIP_NAMES = {".DS_Store", "Thumbs.db", "release.json", "shared-looks.json", "active-session.json", "inventory.lock"}


def app_manifest(root: Path) -> dict[str, str]:
    files = [root / "start.py"]
    for base in APP_ROOTS:
        for p in sorted((root / base).rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(root)
            if any(part in SKIP_DIRS for part in rel.parts):
                continue
            if p.name in SKIP_NAMES or p.suffix in (".pyc", ".pyo"):
                continue
            files.append(p)
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}


def copy_tree(src: Path, dst: Path, *, skip_runtime: bool = False) -> None:
    def ignore(directory: str, names: list[str]) -> set[str]:
        if Path(directory) == ROOT and skip_runtime:
            return set(SKIP_DIRS) | SKIP_NAMES
        return set(SKIP_DIRS) | SKIP_NAMES
    shutil.copytree(src, dst, ignore=ignore, dirs_exist_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runtime", required=True, type=Path, help="bundled runtime directory (python.exe etc.)")
    ap.add_argument("--version", default="1.0.0")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    args = ap.parse_args()

    runtime = args.runtime.resolve()
    if not (runtime / "python.exe").is_file() or not (runtime / "pythonw.exe").is_file():
        print("runtime must contain python.exe and pythonw.exe:", runtime, file=sys.stderr)
        return 1

    name = f"CSGO-Local-Skin-v{args.version}"
    args.out.mkdir(parents=True, exist_ok=True)
    stage = args.out / name
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir()
    copy_tree(ROOT, stage, skip_runtime=True)
    shutil.copytree(runtime, stage / "runtime")
    # The manifest must be generated after the clean tree is in place.
    (stage / "package.json").write_text(
        json.dumps(app_manifest(stage), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    # Refresh the repository manifest too so source and release stay in sync.
    (ROOT / "package.json").write_text(
        json.dumps(app_manifest(ROOT), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    archive = args.out / f"{name}.zip"
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for p in sorted(stage.rglob("*")):
            if p.is_file():
                zf.write(p, f"{name}/{p.relative_to(stage).as_posix()}")
    print("built", archive, f"{archive.stat().st_size / 1024 / 1024:.1f} MiB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
