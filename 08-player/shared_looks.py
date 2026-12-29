"""Locked atomic save of the two-team shared looks profile."""
from pathlib import Path
import hashlib
import json

from atomic_io import cleanup_sidecars, write_bytes
from config_lock import holding

HOME = Path(__file__).resolve().parent
PROFILE = HOME / "shared-looks.json"
RECORDS = HOME / "local-records"
CHANGED = "双阵营设置已变化，请重新选择"


def read_profile(path=None):
    path = Path(path) if path is not None else PROFILE
    if not path.exists():
        return {}
    return json.loads(path.read_bytes())


def save_locked(changed, expected, *, profile=None, records=None, read_current=None, wait=None):
    """Save *changed* only if the on-disk profile still equals *expected*."""
    profile = Path(profile) if profile is not None else PROFILE
    records = Path(records) if records is not None else RECORDS
    reader = read_current if read_current is not None else (lambda: read_profile(profile))
    lock_wait = {} if wait is None else {"wait": wait}
    with holding(**lock_wait):
        cleanup_sidecars(profile.parent, ("shared-looks",), suffixes=(".tmp", ".stage"))
        current = reader()
        if current != expected:
            raise ValueError(CHANGED)
        buf = json.dumps(changed, sort_keys=True, indent=2).encode()
        if profile.exists():
            old = profile.read_bytes()
            if records.resolve() != records:
                raise ValueError("留档目录异常")
            records.mkdir(exist_ok=True)
            copy = records / ("shared-" + hashlib.sha256(old).hexdigest()[:16] + ".json")
            if not copy.exists():
                write_bytes(copy, old, exclusive=True)
            if hashlib.sha256(copy.read_bytes()).hexdigest() != hashlib.sha256(old).hexdigest():
                raise ValueError("双阵营留档校验失败")
        write_bytes(profile, buf, exclusive=False)
        if hashlib.sha256(profile.read_bytes()).hexdigest() != hashlib.sha256(buf).hexdigest():
            raise ValueError("双阵营设置写入后校验失败")
        return changed
