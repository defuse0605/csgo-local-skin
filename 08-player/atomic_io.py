"""Same-directory atomic writes. A crash must not leave a half-written target."""
from pathlib import Path
import os

TEMP_SUFFIX = ".tmp"
STAGE_SUFFIX = ".stage"


def is_sidecar(name):
    lower = name.lower()
    return lower.endswith(TEMP_SUFFIX) or lower.endswith(STAGE_SUFFIX) or lower.endswith(".lock")


def temp_for(path):
    path = Path(path)
    return path.with_name(path.name + "." + os.urandom(8).hex() + TEMP_SUFFIX)


def _fsync_dir(folder):
    try:
        fd = os.open(folder, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def write_bytes(path, raw, *, exclusive=False):
    """Write *raw* to a sibling temp file, flush+fsync, then os.replace onto *path*."""
    path = Path(path)
    folder = path.parent
    if exclusive and os.path.lexists(path):
        raise FileExistsError(str(path))
    tmp = temp_for(path)
    try:
        with tmp.open("xb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        if exclusive and os.path.lexists(path):
            raise FileExistsError(str(path))
        os.replace(tmp, path)
        tmp = None
        _fsync_dir(folder)
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except FileNotFoundError:
                pass


def cleanup_sidecars(folder, prefixes, suffixes=(TEMP_SUFFIX,)):
    """Remove leftover sidecar files. Game .stage/.backup files are not deleted here."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    removed = []
    prefixes = tuple(prefixes)
    suffixes = tuple(suffixes)
    for entry in folder.iterdir():
        name = entry.name
        if not entry.is_file() or entry.is_symlink():
            continue
        if not name.endswith(suffixes):
            continue
        if prefixes and not name.startswith(prefixes):
            continue
        try:
            entry.unlink()
            removed.append(entry)
        except OSError:
            pass
    return removed
