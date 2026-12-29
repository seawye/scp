"""Ensure rehoming cannot silently remove an original Hybrid test job/command."""
import re
import unittest

import rehome_server_ci


class OriginalServerChecksTests(unittest.TestCase):
    def test_original_test_jobs_and_cargo_commands_are_preserved(self):
        source = rehome_server_ci.SOURCE.read_text().split("\n  caches:", 1)[0]
        generated = rehome_server_ci.generate()
        jobs = lambda text: re.findall(r"(?m)^  ([a-z][a-z0-9-]+):$", text[text.index("\njobs:"):])
        self.assertEqual(jobs(source), jobs(generated))
        for line in source.splitlines():
            if "cargo " in line and not line.lstrip().startswith("#"):
                self.assertIn(line, generated)
        self.assertIn("cargo xtask golden check", generated)
        self.assertIn("shard: [1, 2, 3]", generated)
        self.assertNotIn("actions: write", generated)
        scp = generated.split("\n  scp-plugins:", 1)[1]
        self.assertIn("if: needs.changes.outputs.check == 'true'\n", scp)
        self.assertNotIn("startsWith(github.head_ref, 'scp/')", scp)
        self.assertIn("github.ref == 'refs/heads/integration/v1'", generated)


if __name__ == "__main__":
    unittest.main()
