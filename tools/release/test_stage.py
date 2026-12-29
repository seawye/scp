"""Exercise staging against the real source support files, with fake binaries only."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_release import elf, pe, write

HERE = Path(__file__).parent


class StagingTests(unittest.TestCase):
    def test_all_component_stages_and_support_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            licenses = root / "THIRD-PARTY-LICENSES"
            licenses.write_text("SYNTHETIC TEST INPUT. NOT A REAL DEPENDENCY LICENCE REPORT.\n")
            kinds = (("server", "windows"), ("server", "linux"),
                     ("plugins", "windows"), ("plugins", "linux"),
                     ("client", "windows"), ("launcher", "windows"))
            for kind, platform in kinds:
                with self.subTest(kind=kind, platform=platform):
                    build = root / f"build-{kind}-{platform}"
                    if kind == "server":
                        write(build / ("hybrid.exe" if platform == "windows" else "hybrid"),
                              pe() if platform == "windows" else elf())
                    elif kind == "plugins":
                        write(build / ("scp_bundle.dll" if platform == "windows" else "libscp_bundle.so"),
                              pe() if platform == "windows" else elf())
                    elif kind == "client":
                        for name in ("horizon-official.exe", "horizon-prepare.exe", "horizon-ctl.exe"):
                            write(build / name, pe())
                    else:
                        write(build / "horizon-launcher.exe", pe())
                    out = root / f"stage-{kind}-{platform}"
                    result = subprocess.run([
                        sys.executable, str(HERE / "stage.py"), "--kind", kind,
                        "--platform", platform, "--build-dir", str(build),
                        "--third-party", str(licenses), "--output", str(out),
                    ], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertTrue(any(out.iterdir()))
                    if kind == "client":
                        self.assertTrue((out / "research-lock.json").is_file())
                        self.assertTrue((out / "horizon-ctl.exe").is_file())
                        self.assertTrue((out / "licences/client/LICENSE").is_file())
                        self.assertTrue((out / "licences/client/LICENSES/MIT.txt").is_file())
                        self.assertTrue((out / "licences/client/THIRD_PARTY_NOTICES.md").is_file())
                        self.assertGreater(len(list(out.rglob("*.java"))), 1)
                        self.assertFalse(list(out.rglob("*.jar")))

    def test_missing_native_binary_has_actionable_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = subprocess.run([
                sys.executable, str(HERE / "stage.py"), "--kind", "launcher",
                "--build-dir", str(root), "--output", str(root / "out"),
            ], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Stage refused: Missing binary", result.stderr)


if __name__ == "__main__":
    unittest.main()
