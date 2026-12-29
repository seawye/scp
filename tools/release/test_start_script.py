"""POSIX entrypoint tests with a synthetic child; not a Hybrid runtime smoke."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class StartScriptTests(unittest.TestCase):
    def test_launch_from_another_directory_and_forward_arguments_and_exit_code(self):
        with tempfile.TemporaryDirectory(prefix="scp script with spaces ") as temporary:
            root = Path(temporary)
            script = root / "start-server.sh"
            shutil.copyfile(Path(__file__).parent / "templates/start-server.sh", script)
            child = root / "hybrid"
            child.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$@"\nexit 7\n')
            child.chmod(0o755)
            result = subprocess.run(["sh", str(script), "--dir", "path with spaces"],
                                    cwd="/tmp", capture_output=True, text=True)
            self.assertEqual(result.returncode, 7)
            self.assertEqual(result.stdout.splitlines(), [str(root), "--dir", "path with spaces"])

    def test_missing_executable_reports_how_to_fix(self):
        with tempfile.TemporaryDirectory() as temporary:
            script = Path(temporary) / "start-server.sh"
            shutil.copyfile(Path(__file__).parent / "templates/start-server.sh", script)
            result = subprocess.run(["sh", str(script)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Re-extract", result.stderr)


if __name__ == "__main__":
    unittest.main()
