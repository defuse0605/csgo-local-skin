"""Atomic write and interruption tests. Happy-path only is not enough."""
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "08-player"))

import atomic_io


class AtomicWriteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.target = self.folder / "active-session.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_successful_write_replaces_atomically(self):
        atomic_io.write_bytes(self.target, b'{"schema":8}', exclusive=True)
        self.assertEqual(self.target.read_bytes(), b'{"schema":8}')
        leftovers = [p.name for p in self.folder.iterdir() if p.name.endswith(".tmp")]
        self.assertEqual(leftovers, [])

    def test_interrupt_before_replace_leaves_original(self):
        self.target.write_bytes(b"original")

        def boom(src, dst):
            raise OSError("injected interrupt before replace")

        with mock.patch("atomic_io.os.replace", side_effect=boom):
            with self.assertRaises(OSError):
                atomic_io.write_bytes(self.target, b"partial-new")
        self.assertEqual(self.target.read_bytes(), b"original")
        leftovers = [p for p in self.folder.iterdir() if p.name.endswith(".tmp")]
        self.assertEqual(leftovers, [])

    def test_interrupt_during_write_does_not_create_target(self):
        real_fsync = os.fsync

        def boom(fd):
            real_fsync(fd)
            raise OSError("injected interrupt after fsync")

        with mock.patch("atomic_io.os.fsync", side_effect=boom):
            with self.assertRaises(OSError):
                atomic_io.write_bytes(self.target, b"half", exclusive=True)
        self.assertFalse(self.target.exists())
        leftovers = [p for p in self.folder.iterdir() if p.name.endswith(".tmp")]
        self.assertEqual(leftovers, [])

    def test_leftover_stage_does_not_block_later_save(self):
        stale = self.folder / "shared-looks.stage"
        stale.write_bytes(b"stale")
        profile = self.folder / "shared-looks.json"
        atomic_io.cleanup_sidecars(self.folder, ("shared-looks",), suffixes=(".tmp", ".stage"))
        self.assertFalse(stale.exists())
        atomic_io.write_bytes(profile, b'{"7":[7,921]}')
        atomic_io.write_bytes(profile, b'{"7":[7,921],"60":[60,984]}')
        self.assertEqual(profile.read_bytes(), b'{"7":[7,921],"60":[60,984]}')

    def test_half_written_temp_is_not_the_target(self):
        temp = self.folder / "active-session.json.deadbeef.tmp"
        temp.write_bytes(b"{")
        self.assertFalse(self.target.exists())
        atomic_io.cleanup_sidecars(self.folder, ("active-session",))
        self.assertFalse(temp.exists())
        atomic_io.write_bytes(self.target, b'{"schema":8}', exclusive=True)
        self.assertEqual(self.target.read_bytes(), b'{"schema":8}')

    def test_exclusive_create_refuses_existing_file(self):
        self.target.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            atomic_io.write_bytes(self.target, b"overwrite", exclusive=True)
        self.assertEqual(self.target.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
