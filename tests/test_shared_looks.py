"""Concurrent shared-looks saves must not lose updates."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLAYER = ROOT / "08-player"


def _patch_script(folder, body):
    header = "\n".join(
        [
            "import sys",
            "from pathlib import Path",
            f"sys.path.insert(0, {str(PLAYER)!r})",
            "import config_lock, shared_looks",
            f"folder = Path({str(folder)!r})",
            "config_lock.HOME = folder",
            'config_lock.LOCK = folder / "shared-looks.lock"',
            "shared_looks.HOME = folder",
            'shared_looks.PROFILE = folder / "shared-looks.json"',
            'shared_looks.RECORDS = folder / "local-records"',
        ]
    )
    return header + "\n" + textwrap.dedent(body).strip() + "\n"


class SharedLooksConcurrencyTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(PLAYER))
        import config_lock
        import shared_looks
        self.config_lock = config_lock
        self.shared_looks = shared_looks
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.profile = self.folder / "shared-looks.json"
        self.records = self.folder / "local-records"
        self._orig = {
            "lock_home": config_lock.HOME,
            "lock": config_lock.LOCK,
            "looks_home": shared_looks.HOME,
            "profile": shared_looks.PROFILE,
            "records": shared_looks.RECORDS,
        }
        config_lock.HOME = self.folder
        config_lock.LOCK = self.folder / "shared-looks.lock"
        config_lock._depth = 0
        config_lock._handle = None
        shared_looks.HOME = self.folder
        shared_looks.PROFILE = self.profile
        shared_looks.RECORDS = self.records

    def tearDown(self):
        try:
            self.config_lock.release()
        except Exception:
            pass
        self.config_lock.HOME = self._orig["lock_home"]
        self.config_lock.LOCK = self._orig["lock"]
        self.config_lock._depth = 0
        self.config_lock._handle = None
        self.shared_looks.HOME = self._orig["looks_home"]
        self.shared_looks.PROFILE = self._orig["profile"]
        self.shared_looks.RECORDS = self._orig["records"]
        # Windows can keep the byte-range lock for a short moment after a
        # killed child is reaped; retry cleanup instead of failing the test.
        for _ in range(20):
            try:
                self.tmp.cleanup()
                return
            except PermissionError:
                time.sleep(0.1)
        self.tmp.cleanup()

    def _sidecars(self):
        return [
            path.name
            for path in self.folder.iterdir()
            if path.name.endswith(".tmp") or path.name.endswith(".stage")
        ]

    def test_second_window_fails_clearly_while_lock_held(self):
        child = subprocess.Popen(
            [sys.executable, "-X", "utf8", "-c", _patch_script(self.folder, "config_lock.acquire(0)\nprint('held', flush=True)\nimport time\ntime.sleep(8)\n")],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        try:
            self.assertEqual(child.stdout.readline().strip(), "held")
            with self.assertRaises(RuntimeError) as caught:
                self.shared_looks.save_locked({"7": [7, 921]}, {}, wait=0)
            self.assertIn("另一个窗口正在保存双阵营外观，请稍后重试", str(caught.exception))
            self.assertFalse(self.profile.exists())
        finally:
            child.kill()
            child.wait(timeout=5)
            if child.stdout:
                child.stdout.close()
            if child.stderr:
                child.stderr.close()

    def test_two_processes_same_expected_do_not_lose_update(self):
        expected = {}
        first = {"7": [7, 921]}
        second = {"7": [7, 801]}
        script = _patch_script(
            self.folder,
            """
            import json,sys
            changed=json.loads(sys.argv[1])
            expected=json.loads(sys.argv[2])
            try:
                shared_looks.save_locked(changed, expected, wait=0)
                print('ok', json.dumps(changed, sort_keys=True), flush=True)
            except Exception as exc:
                print('err', str(exc), flush=True)
            """,
        )
        procs = [
            subprocess.Popen(
                [sys.executable, "-X", "utf8", "-c", script, json.dumps(value), json.dumps(expected)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            for value in (first, second)
        ]
        results = []
        try:
            for proc in procs:
                out, err = proc.communicate(timeout=10)
                results.append((proc.returncode, out.strip(), err))
        finally:
            for proc in procs:
                if proc.poll() is None:
                    proc.kill()
        successes = [row for row in results if row[1].startswith("ok ")]
        failures = [row for row in results if row[1].startswith("err ")]
        self.assertEqual(len(successes), 1, results)
        self.assertEqual(len(failures), 1, results)
        loser = failures[0][1]
        self.assertTrue(
            "另一个窗口正在保存双阵营外观，请稍后重试" in loser
            or "双阵营设置已变化，请重新选择" in loser,
            loser,
        )
        saved = json.loads(self.profile.read_text("utf-8"))
        winner = json.loads(successes[0][1][3:])
        self.assertEqual(saved, winner)
        self.assertIn(saved, (first, second))
        self.assertEqual(self._sidecars(), [])

    def test_killed_holder_releases_lock(self):
        child = subprocess.Popen(
            [sys.executable, "-X", "utf8", "-c", _patch_script(self.folder, "config_lock.acquire(0)\nprint('held', flush=True)\nimport time\ntime.sleep(30)\n")],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(child.stdout.readline().strip(), "held")
        child.kill()
        child.wait(timeout=5)
        if child.stdout:
            child.stdout.close()
        if child.stderr:
            child.stderr.close()
        self.assertTrue((self.folder / "shared-looks.lock").exists())
        # Use the product default wait: Windows can release a killed process's
        # byte-range lock a fraction of a second after the process is reaped.
        self.shared_looks.save_locked({"7": [7, 921]}, {})
        self.assertEqual(json.loads(self.profile.read_text("utf-8")), {"7": [7, 921]})
        self.assertEqual(self._sidecars(), [])

    def test_exception_releases_lock(self):
        def boom():
            raise RuntimeError("injected")

        with self.assertRaises(RuntimeError):
            self.shared_looks.save_locked({"7": [7, 921]}, {}, read_current=boom, wait=0)
        self.shared_looks.save_locked({"7": [7, 921]}, {}, wait=0)
        self.assertEqual(json.loads(self.profile.read_text("utf-8")), {"7": [7, 921]})

    def test_stale_lock_file_does_not_block(self):
        (self.folder / "shared-looks.lock").write_bytes(b"\0 leftover")
        self.shared_looks.save_locked({"7": [7, 921]}, {}, wait=0)
        self.assertEqual(json.loads(self.profile.read_text("utf-8")), {"7": [7, 921]})

    def test_preview_lock_does_not_block_config_save(self):
        import session_lock
        orig_home, orig_lock = session_lock.HOME, session_lock.LOCK
        session_lock.HOME = self.folder
        session_lock.LOCK = self.folder / "preview.lock"
        session_lock._depth = 0
        session_lock._handle = None
        try:
            session_lock.acquire("preview")
            self.shared_looks.save_locked({"7": [7, 921]}, {}, wait=0)
            self.assertEqual(json.loads(self.profile.read_text("utf-8")), {"7": [7, 921]})
        finally:
            session_lock.release()
            session_lock.HOME = orig_home
            session_lock.LOCK = orig_lock
            session_lock._depth = 0
            session_lock._handle = None

    def test_changed_expected_is_rejected_after_wait(self):
        self.profile.write_text(json.dumps({"7": [7, 921]}), encoding="utf-8")
        with self.assertRaises(ValueError) as caught:
            self.shared_looks.save_locked({"7": [7, 801]}, {}, wait=0)
        self.assertIn("双阵营设置已变化，请重新选择", str(caught.exception))
        self.assertEqual(json.loads(self.profile.read_text("utf-8")), {"7": [7, 921]})


if __name__ == "__main__":
    unittest.main()
