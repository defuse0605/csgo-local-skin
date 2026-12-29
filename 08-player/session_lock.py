"""Coordinate preview prep, preview run and restore across processes.

The lock is an OS advisory lock on preview.lock. The file may remain after a
crash; a dead process cannot keep the lock, so a leftover file never blocks
forever. Do not treat mere existence of the lock file as occupancy.
"""
from pathlib import Path
import json
import os
import time

HOME = Path(__file__).resolve().parent
LOCK = HOME / "preview.lock"

_depth = 0
_handle = None


def _read_info():
    try:
        raw = LOCK.read_bytes()
    except OSError:
        return None
    if raw[:1] == b"\0":
        raw = raw[1:]
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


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


def busy_message(info=None):
    info = info if info is not None else _read_info()
    detail = ""
    if info:
        pid = info.get("pid")
        purpose = info.get("purpose") or "预览"
        if pid:
            detail = f"（占用进程 PID {pid}，当前操作：{purpose}）"
    return (
        "另一份预览或恢复正在运行"
        + detail
        + "。请等待其结束，不要同时打开两个工具。"
        + "若确认没有预览窗口且游戏已退出，可重新运行；进程退出后锁会自动释放，不会因为残留的 .lock 文件永久卡住。"
    )


def acquire(purpose):
    global _depth, _handle
    if _depth:
        _depth += 1
        return
    handle = open(LOCK, "a+b")
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        _lock_handle(handle)
    except OSError:
        handle.close()
        raise RuntimeError(busy_message()) from None
    payload = json.dumps(
        {"pid": os.getpid(), "purpose": purpose, "started": time.time()},
        ensure_ascii=False,
    ).encode("utf-8")
    try:
        handle.seek(1)
        handle.truncate()
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    except OSError:
        _unlock_handle(handle)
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
    def __init__(self, purpose):
        self.purpose = purpose

    def __enter__(self):
        acquire(self.purpose)
        return self

    def __exit__(self, exc_type, exc, tb):
        release()
        return False
