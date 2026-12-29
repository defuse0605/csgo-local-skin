"""Process lock tests: contention, stale lock after kill, cancel/release."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
LOCK_MOD = ROOT / "08-player" / "session_lock.py"


def _child_script(lock_dir, hold_seconds, purpose="preview"):
    return textwrap.dedent(
        f"""
        import sys, time
        from pathlib import Path
        sys.path.insert(0, {str(ROOT / "08-player")!r})
        import session_lock
        session_lock.HOME = Path({str(lock_dir)!r})
        session_lock.LOCK = session_lock.HOME / "preview.lock"
        session_lock.acquire({purpose!r})
        print("held", flush=True)
        time.sleep({hold_seconds})
        session_lock.release()
        """
    )


class LockTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT / "08-player"))
        import session_lock
        self.session_lock = session_lock
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self._orig_home = session_lock.HOME
        self._orig_lock = session_lock.LOCK
        session_lock.HOME = self.folder
        session_lock.LOCK = self.folder / "preview.lock"
        session_lock._depth = 0
        session_lock._handle = None

    def tearDown(self):
        try:
            self.session_lock.release()
        except Exception:
            pass
        self.session_lock.HOME = self._orig_home
        self.session_lock.LOCK = self._orig_lock
        self.session_lock._depth = 0
        self.session_lock._handle = None
        # Windows may keep a killed child's byte-range lock briefly; retry
        # cleanup rather than failing the test on a transient sharing error.
        for _ in range(20):
            try:
                self.tmp.cleanup()
                return
            except PermissionError:
                time.sleep(0.1)
        self.tmp.cleanup()

    def test_second_process_gets_contention_message(self):
        child = subprocess.Popen(
            [sys.executable, "-c", _child_script(self.folder, 8)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            self.assertEqual(child.stdout.readline().strip(), "held")
            with self.assertRaises(RuntimeError) as caught:
                self.session_lock.acquire("restore")
            self.assertIn("另一份预览或恢复正在运行", str(caught.exception))
            self.assertIn("不要同时打开两个工具", str(caught.exception))
        finally:
            child.kill()
            child.wait(timeout=5)
            if child.stdout:
                child.stdout.close()
            if child.stderr:
                child.stderr.close()

    def test_stale_lock_file_after_kill_does_not_block(self):
        child = subprocess.Popen(
            [sys.executable, "-c", _child_script(self.folder, 30)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(child.stdout.readline().strip(), "held")
        child.kill()
        child.wait(timeout=5)
        if child.stdout:
            child.stdout.close()
        if child.stderr:
            child.stderr.close()
        self.assertTrue((self.folder / "preview.lock").exists())
        self.session_lock.acquire("restore")
        self.session_lock.release()

    def test_release_after_cancel_allows_next_acquire(self):
        self.session_lock.acquire("preview")
        self.session_lock.release()
        self.session_lock.acquire("restore")
        self.session_lock.release()

    def test_reentrant_same_process_does_not_deadlock(self):
        with self.session_lock.holding("preview"):
            with self.session_lock.holding("restore"):
                self.assertEqual(self.session_lock._depth, 2)
        self.assertEqual(self.session_lock._depth, 0)
        self.session_lock.acquire("prepare")
        self.session_lock.release()

    def test_lock_file_existence_alone_is_not_busy(self):
        (self.folder / "preview.lock").write_bytes(b"\0 leftover")
        self.session_lock.acquire("prepare")
        self.session_lock.release()


if __name__ == "__main__":
    unittest.main()
