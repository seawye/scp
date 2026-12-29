#!/usr/bin/env python3
"""The native plugin source port changes names, not plugin behavior or provenance."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "plugin_source", Path(__file__).with_name("plugin-source.py")
)
SOURCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SOURCE)


class PluginSourceTests(unittest.TestCase):
    def test_rust_port_keeps_authorship_and_upstream_urls(self):
        original = (
            "// Copyright Hannes Thöne. Licensed under the Apache License, Version 2.0.\n"
            "//! https://github.com/hthoene/soulshale-voice\n"
            "use soulshale_plugin::prelude::*;\n"
            "soulshale_plugin::export_plugin!(Voice);\n"
        ).encode()
        ported = SOURCE.port_file(Path("src/lib.rs"), original, "voice")
        self.assertIn(b"use hybrid_plugin::prelude::*;", ported)
        self.assertIn(b"hybrid_plugin::export_plugin!(Voice);", ported)
        self.assertEqual(original.splitlines()[:2], ported.splitlines()[:2])

    def test_license_and_readme_are_byte_identical(self):
        for name in ["LICENSE", "NOTICE", "README.md", "AUTHORS"]:
            original = b"Original Soulshale material, copyright Hannes Th\xc3\xb6ne.\n"
            self.assertEqual(SOURCE.port_file(Path(name), original, "trim"), original)

    def test_manifest_uses_actual_local_sdk_not_a_git_substitute(self):
        original = (
            'name = "soulshale-distant"\n'
            'repository = "https://github.com/hthoene/soulshale-distant"\n'
            '[dependencies]\n'
            'soulshale-plugin = { git = "https://github.com/hthoene/soulshale", rev = "'
            + "a" * 40
            + '" }\n'
        ).encode()
        ported = SOURCE.port_file(Path("Cargo.toml"), original, "distant").decode()
        self.assertIn('name = "hybrid-distant"', ported)
        self.assertIn('repository = "https://github.com/hthoene/soulshale-distant"', ported)
        self.assertIn(f'hybrid-plugin = {{ path = {json.dumps(str(SOURCE.ROOT / "crates/hybrid-plugin"))} }}', ported)
        self.assertNotIn("git =", ported)

    def test_unknown_upstream_dependency_fails_closed(self):
        original = (
            'soulshale-unknown = { git = "https://github.com/hthoene/soulshale", rev = "'
            + "a" * 40
            + '" }\n'
        ).encode()
        with self.assertRaisesRegex(SystemExit, "Unported SDK dependency"):
            SOURCE.port_file(Path("Cargo.toml"), original, "distant")

    def test_untrusted_repository_and_nonimmutable_pin_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for repo, rev in [
                ("https://github.com/attacker/soulshale-voice", "a" * 40),
                ("https://github.com/hthoene/soulshale-voice", "main"),
            ]:
                (root / "plugins.lock").write_text(json.dumps({"voice": {"repo": repo, "rev": rev}}))
                with patch.object(SOURCE, "ROOT", root), self.assertRaisesRegex(SystemExit, "Invalid source pin"):
                    SOURCE.source("voice")

    def test_prepared_cache_tampering_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            upstream = root / "upstream"
            upstream.mkdir()
            (upstream / "Cargo.toml").write_text('[workspace]\n[package]\nname = "soulshale-voice"\n')
            (upstream / "LICENSE").write_text("Original licence\n")
            with patch.object(SOURCE, "ROOT", root), patch.object(SOURCE.subprocess, "run"):
                prepared = SOURCE.prepare(upstream, "voice", "upstream", "a" * 40)
                self.assertEqual((prepared / "LICENSE").read_bytes(), (upstream / "LICENSE").read_bytes())
                self.assertEqual(SOURCE.prepare(upstream, "voice", "upstream", "a" * 40), prepared)
                (prepared / "LICENSE").write_text("Tampered\n")
                with self.assertRaisesRegex(SystemExit, "Unexpected prepared plugin sources"):
                    SOURCE.prepare(upstream, "voice", "upstream", "a" * 40)

    def test_missing_provenance_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            upstream = root / "upstream"
            upstream.mkdir()
            (upstream / "Cargo.toml").write_text('[workspace]\n[package]\nname = "soulshale-voice"\n')
            with patch.object(SOURCE, "ROOT", root), patch.object(SOURCE.subprocess, "run"):
                prepared = SOURCE.prepare(upstream, "voice", "upstream", "a" * 40)
                (prepared / "HYBRID-PORT.json").unlink()
                with self.assertRaisesRegex(SystemExit, "Missing port provenance"):
                    SOURCE.prepare(upstream, "voice", "upstream", "a" * 40)


if __name__ == "__main__":
    unittest.main()
