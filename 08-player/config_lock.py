"""Advisory lock for shared-looks saves. Independent of the preview session lock.

preview.lock is held for the whole game session, so config saves must not use
it. This lock is an OS lock on shared-looks.lock: a leftover file after a crash
does not block the next save.
"""
from pathlib import Path
import os
import time

HOME = Path(__file__).resolve().parent
LOCK = HOME / "shared-looks.lock"
BUSY = "另一个窗口正在保存双阵营外观，请稍后重试。"
WAIT_SECONDS = 2.0

_depth = 0
_handle = None


def _lock_handle(handle):
    handle.seek(0)
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock_handle(handle):
    handle.seek(0)
    if os.name == "nt":
        import msvcrt
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
    else:
        import fcntl
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def acquire(wait=WAIT_SECONDS):
    global _depth, _handle
    if _depth:
        _depth += 1
        return
    deadline = time.monotonic() + max(0.0, wait)
    handle = open(LOCK, "a+b")
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        while True:
            try:
                _lock_handle(handle)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise RuntimeError(BUSY) from None
                time.sleep(0.05)
    except Exception:
        handle.close()
        raise
    _handle = handle
    _depth = 1


def release():
    global _depth, _handle
    if _depth == 0:
        return
    _depth -= 1
    if _depth:
        return
    handle = _handle
    _handle = None
    if handle is None:
        return
    try:
        _unlock_handle(handle)
    finally:
        handle.close()


class holding:
    def __init__(self, wait=WAIT_SECONDS):
        self.wait = wait

    def __enter__(self):
        acquire(self.wait)
        return self

    def __exit__(self, exc_type, exc, tb):
        release()
        return False
