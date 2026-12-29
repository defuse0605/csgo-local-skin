"""Integrity manifest, line endings, packaging exclusions, and cmd fallbacks."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLAYER_CMDS = (
    "preview.cmd",
    "both.cmd",
    "knife.cmd",
    "check.cmd",
    "restore.cmd",
)


class ManifestAndEolTests(unittest.TestCase):
    def test_start_integrity_matches_working_tree(self):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "start.py"), "integrity"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("完整性校验通过", result.stdout)

    def test_manifest_hashes_are_generated_not_hand_edited(self):
        sys.path.insert(0, str(ROOT / "tools"))
        from write_manifest import app_manifest
        expected = app_manifest(ROOT)
        actual = json.loads((ROOT / "package.json").read_bytes())
        self.assertEqual(actual, expected)

    def test_cmd_files_are_crlf(self):
        for folder in (ROOT, ROOT / "08-player"):
            for path in folder.glob("*.cmd"):
                raw = path.read_bytes()
                self.assertGreater(raw.count(b"\r\n"), 0, path.name)
                self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"), path.name)

    def test_python_sources_are_lf(self):
        for path in [ROOT / "start.py", ROOT / "08-player" / "preview.py", ROOT / "08-player" / "gloves.py"]:
            raw = path.read_bytes()
            self.assertEqual(raw.count(b"\r\n"), 0, path.name)

    def test_player_cmd_falls_back_to_system_python(self):
        for name in PLAYER_CMDS:
            text = (ROOT / "08-player" / name).read_text("utf-8")
            self.assertIn(r"..\runtime\python.exe", text)
            self.assertIn('python -c "import sys"', text)
            self.assertIn('python3 -c "import sys"', text)
            self.assertIn('py -3 -c "import sys"', text)
            self.assertLess(text.index("runtime\\python.exe"), text.index('python -c "import sys"'))
            self.assertLess(text.index('python -c "import sys"'), text.index('python3 -c "import sys"'))
            self.assertLess(text.index('python3 -c "import sys"'), text.index('py -3 -c "import sys"'))

    def test_open_cmd_validates_pythonw_candidates(self):
        for path in (ROOT / "启动换肤.cmd", ROOT / "08-player" / "launch.cmd"):
            text = path.read_text("utf-8")
            self.assertIn(r"runtime\pythonw.exe", text)
            self.assertIn('pythonw -c "import sys"', text)
            self.assertIn('pyw -3 -c "import sys"', text)
            self.assertLess(text.index("runtime\\pythonw.exe"), text.index('pythonw -c "import sys"'))

    def test_internal_lf_hashes_still_match(self):
        checks = {
            ROOT / "08-player" / "gun_loadout.py": "a04d4b8c09567989aeda0062c9c00208f75bd38792895bf072543fed59b5c1ea",
            ROOT / "04-local-inventory" / "data" / "catalog.json": "d05682dbfdd15f62f4b1e09d37bb0f3fe5284f969f15db1dd08ddc338785b0b3",
            ROOT / "08-player" / "paint.json": "56b5ebf8d96f57504885a813f61e57878e0833e6e431564953bd449b3f83eca1",
            ROOT / "08-player" / "gloves.json": "6b8562259f4b9c54711d4a6fab3b120e8f2417d9395106e622eda71a744aaa5b",
            ROOT / "08-player" / "gold.vmt": "48c61016120a00b3e1dbf3c8f660cef41e426a1955a2b55efb254256d0efa713",
            ROOT / "08-player" / "knife_variants.py": "3a43b0ade042b1024a1043f315354a161ac48d60306779b52712d087bdea8f8d",
        }
        for path, digest in checks.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest, path.name)

    def test_release_file_list_excludes_local_junk(self):
        sys.path.insert(0, str(ROOT / "tools"))
        from build_release import release_files
        junk = [
            ROOT / "08-player" / "desk7-original.backup",
            ROOT / "08-player" / "shared-looks.stage",
            ROOT / "08-player" / "preview.log",
            ROOT / "08-player" / "active-session.json",
            ROOT / "08-player" / "shared-looks.lock",
        ]
        created = []
        try:
            for path in junk:
                if not path.exists():
                    path.write_bytes(b"local-junk")
                    created.append(path)
            names = {p.relative_to(ROOT).as_posix() for p in release_files(ROOT)}
            for path in junk:
                self.assertNotIn(path.relative_to(ROOT).as_posix(), names)
            self.assertIn("start.py", names)
            self.assertIn("08-player/preview.py", names)
        finally:
            for path in created:
                path.unlink(missing_ok=True)


class FreshCloneEolTests(unittest.TestCase):
    def _clone_and_check(self, autocrlf):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "clone"
            head = subprocess.check_output(
                ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
            ).strip()
            subprocess.check_call(
                [
                    "git",
                    "clone",
                    "--local",
                    "--no-hardlinks",
                    "--no-checkout",
                    "-c",
                    f"core.autocrlf={autocrlf}",
                    str(ROOT),
                    str(dest),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            subprocess.check_call(
                ["git", "-C", str(dest), "checkout", "--detach", head],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            result = subprocess.run(
                [sys.executable, "-X", "utf8", str(dest / "start.py"), "integrity"],
                cwd=dest,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, f"autocrlf={autocrlf}\n{result.stdout}{result.stderr}")
            cmd = (dest / "08-player" / "preview.cmd").read_bytes()
            self.assertEqual(cmd.count(b"\n"), cmd.count(b"\r\n"))
            py = (dest / "08-player" / "picker.py").read_bytes()
            self.assertEqual(py.count(b"\r\n"), 0)

    def test_clone_autocrlf_false(self):
        self._clone_and_check("false")

    def test_clone_autocrlf_true(self):
        self._clone_and_check("true")


if __name__ == "__main__":
    unittest.main()
