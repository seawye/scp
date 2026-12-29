"""Small deterministic fixtures test the gate logic, not the unreleased game."""

import contextlib
import copy
import io
import json
import os
import socket
import stat
import struct
import sys
import tarfile
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from archives import (
    CheckError,
    checksums,
    content_scan,
    inspect,
    inspect_map,
    pe_x64,
    safe_name,
    sha256,
    unpack,
)
from launcher import command as launcher_command
from run import Results, consistent_assets, execute, manifest
from scenarios import CASES, evidence_files, run_case, validate_load, validate_report
from server_runtime import frame, lifecycle, read_varint, status, varint


class Scratch(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def zip(self, entries, name="asset.zip"):
        path = self.root / name
        with zipfile.ZipFile(path, "w") as archive:
            for key, value in entries.items():
                archive.writestr(key, value)
        return path

    def sumfile(self, names):
        (self.root / "SHA256SUMS").write_text(
            "".join(f"{sha256(self.root / name)}  {name}\n" for name in names)
        )


class ExtractionTests(Scratch):
    def test_zip_roundtrip(self):
        root = unpack(self.zip({"folder/file.txt": "contents"}), self.root / "out")
        self.assertEqual((root / "folder/file.txt").read_text(), "contents")

    def test_tar_roundtrip_preserves_script_executable(self):
        path = self.root / "asset.tar.gz"
        with tarfile.open(path, "w:gz") as archive:
            info = tarfile.TarInfo("start-server.sh")
            info.size, info.mode = 4, 0o755
            archive.addfile(info, io.BytesIO(b"exit"))
        root = unpack(path, self.root / "out")
        self.assertTrue((root / "start-server.sh").stat().st_mode & stat.S_IXUSR)

    def test_path_variants_are_rejected(self):
        for name in (
            "../evil",
            "/evil",
            "C:/evil",
            "foo\\evil",
            "foo:stream",
            "NUL",
            "aux.txt",
            "x/COM1",
            "foo.",
            "foo ",
            "a/\x01x",
            "file?",
        ):
            with self.subTest(name=name), self.assertRaises(CheckError):
                safe_name(name)

    def test_zip_traversal_writes_nothing(self):
        archive = self.zip({"../evil": "bad"})
        with self.assertRaises(CheckError):
            unpack(archive, self.root / "out")
        self.assertFalse((self.root / "evil").exists())
        self.assertFalse((self.root / "out").exists())

    def test_zip_case_collision(self):
        with self.assertRaises(CheckError):
            unpack(self.zip({"File": "a", "file": "b"}), self.root / "out")

    def test_zip_symlink(self):
        path = self.root / "link.zip"
        with zipfile.ZipFile(path, "w") as archive:
            info = zipfile.ZipInfo("link")
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, "../outside")
        with self.assertRaises(CheckError):
            unpack(path, self.root / "out")

    def test_tar_symlink_and_hardlink(self):
        for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
            path = self.root / "link.tar.gz"
            with tarfile.open(path, "w:gz") as archive:
                info = tarfile.TarInfo("link")
                info.type, info.linkname = kind, "../outside"
                archive.addfile(info)
            with self.assertRaises(CheckError):
                unpack(path, self.root / "out")

    def test_archive_limits_and_existing_directory(self):
        path = self.zip({"file": "abcd"})
        with patch("archives.MAX_BYTES", 3), self.assertRaises(CheckError):
            unpack(path, self.root / "out")
        with patch("archives.MAX_FILES", 0), self.assertRaises(CheckError):
            unpack(path, self.root / "out")
        (self.root / "exists").mkdir()
        with self.assertRaises(CheckError):
            unpack(path, self.root / "exists")


class IntegrityTests(Scratch):
    def test_cross_asset_identity_rejects_mixed_builds_and_components(self):
        roots = {}
        for key in ("client", "core", "plugins", "map", "pack", "complete"):
            roots[key] = self.root / key
            roots[key].mkdir()
            if key in ("client", "core", "plugins", "complete"):
                (roots[key] / "release-manifest.json").write_text(
                    json.dumps({"version": "1", "commit": "same-commit"})
                )
        for key in ("core", "complete"):
            (roots[key] / "hybrid.exe").write_bytes(b"FIXTURE-server")
        for key in ("plugins", "complete"):
            (roots[key] / "scp_bundle.dll").write_bytes(b"FIXTURE-plugin")
        for key in ("client", "complete"):
            (roots[key] / "SCP-Resource-Pack.zip").write_bytes(b"FIXTURE-pack")
        map_file = roots["complete"] / "scp_facility/level.dat"
        map_file.parent.mkdir()
        map_file.write_bytes(b"FIXTURE-map")
        (roots["map"] / "map-manifest.json").write_text(
            json.dumps(
                {
                    "files": [
                        {"path": "scp_facility/level.dat", "sha256": sha256(map_file)}
                    ]
                }
            )
        )
        hashes = {
            "SCP-Resource-Pack.zip": sha256(roots["client"] / "SCP-Resource-Pack.zip")
        }
        consistent_assets(roots, hashes)
        (roots["core"] / "hybrid.exe").write_bytes(b"different-server")
        with self.assertRaisesRegex(CheckError, "different server core"):
            consistent_assets(roots, hashes)
        (roots["core"] / "hybrid.exe").write_bytes(b"FIXTURE-server")
        (roots["core"] / "release-manifest.json").write_text(
            json.dumps({"version": "1", "commit": "different-commit"})
        )
        with self.assertRaisesRegex(CheckError, "different commits"):
            consistent_assets(roots, hashes)

    def map_fixture(self):
        world = self.root / "scp_facility"
        world.mkdir()
        (world / "level.dat").write_bytes(b"FIXTURE not actual world data")
        (world / "region").mkdir()
        (world / "region/r.0.0.mca").write_bytes(b"FIXTURE not an actual region")
        layout = {
            "rooms": [{"origin": [0, y, 0]} for y in (16, 32, 48)],
            "doors": [{"id": 1}],
            "lifts": [{"id": 1}],
            "spawns": [{"role": 1}],
        }
        (self.root / "map-layout.json").write_text(json.dumps(layout))
        files = [
            {
                "path": p.relative_to(self.root).as_posix(),
                "size": p.stat().st_size,
                "sha256": sha256(p),
            }
            for p in world.rglob("*")
            if p.is_file()
        ]
        metadata = {
            "schema_version": 1,
            "world": "scp_facility",
            "bounds": {"min": [0, 0, 0], "max": [399, 80, 399]},
            "files": files,
            "layout": "map-layout.json",
        }
        (self.root / "map-manifest.json").write_text(json.dumps(metadata))
        return world, layout, metadata

    def test_map_metadata_hashes_scale_levels_and_coverage(self):
        world, _, metadata = self.map_fixture()
        inspect_map(self.root)
        metadata["bounds"]["max"][0] = 398
        (self.root / "map-manifest.json").write_text(json.dumps(metadata))
        with self.assertRaisesRegex(CheckError, "400x400"):
            inspect_map(self.root)
        metadata["bounds"]["max"][0] = 399
        (self.root / "map-manifest.json").write_text(json.dumps(metadata))
        (world / "region/unlisted.mca").write_bytes(b"unlisted fixture")
        with self.assertRaisesRegex(CheckError, "Unlisted"):
            inspect_map(self.root)

    def test_map_bad_hash_and_missing_levels_fail(self):
        world, layout, _ = self.map_fixture()
        (world / "level.dat").write_bytes(b"corrupted")
        with self.assertRaisesRegex(CheckError, "mismatch"):
            inspect_map(self.root)
        (world / "level.dat").write_bytes(b"FIXTURE not actual world data")
        for room in layout["rooms"]:
            room["origin"][1] = 16
        (self.root / "map-layout.json").write_text(json.dumps(layout))
        with self.assertRaisesRegex(CheckError, "three distinct"):
            inspect_map(self.root)

    def test_checksums_include_json_sidecars(self):
        self.zip({"file": "ok"})
        (self.root / "pack.json").write_text("{}")
        self.sumfile(["asset.zip", "pack.json"])
        self.assertEqual(set(checksums(self.root)), {"asset.zip", "pack.json"})

    def test_checksums_corruption_missing_and_extra(self):
        self.zip({"file": "ok"})
        self.sumfile(["asset.zip"])
        with (self.root / "asset.zip").open("ab") as stream:
            stream.write(b"bad")
        with self.assertRaisesRegex(CheckError, "mismatch"):
            checksums(self.root)
        self.sumfile(["asset.zip"])
        (self.root / "extra.zip").write_bytes(b"x")
        with self.assertRaisesRegex(CheckError, "coverage"):
            checksums(self.root)

    def test_checksums_reject_traversal_duplicate_and_malformed(self):
        for text in (
            f"{'a' * 64}  ../asset.zip\n",
            f"{'a' * 64}  asset.zip\n{'b' * 64}  asset.zip\n",
            "nohash  asset.zip\n",
        ):
            (self.root / "SHA256SUMS").write_text(text)
            with self.assertRaises(CheckError):
                checksums(self.root)

    def test_manifest_exact_coverage_and_integrity(self):
        path = self.root / "data.txt"
        path.write_text("good")
        data = {
            "schema_version": 1,
            "component": "test",
            "version": "1",
            "commit": "abc",
            "files": {"data.txt": {"size": 4, "sha256": sha256(path)}},
        }
        metadata = self.root / "release-manifest.json"
        metadata.write_text(json.dumps(data))
        manifest(self.root)
        path.write_text("evil")
        with self.assertRaisesRegex(CheckError, "mismatch"):
            manifest(self.root)
        path.write_text("good")
        (self.root / "unlisted").write_text("oops")
        with self.assertRaisesRegex(CheckError, "coverage"):
            manifest(self.root)

    def test_pe_real_header_and_wrong_arch(self):
        path = self.root / "binary.exe"
        header = bytearray(128)
        header[:2] = b"MZ"
        struct.pack_into("<I", header, 0x3C, 64)
        header[64:70] = b"PE\0\0\x64\x86"
        path.write_bytes(header)
        pe_x64(path)
        path.write_bytes(b"MZ" + b"not a real executable")
        with self.assertRaises(CheckError):
            pe_x64(path)

    def test_local_path_and_private_files_rejected(self):
        path = self.root / "config.toml"
        for text in (
            'file = "C:\\\\Users\\\\developer\\\\game"',
            'path = "/workspace/scp/target/release/hybrid"',
        ):
            path.write_text(text)
            with self.assertRaises(CheckError):
                content_scan(self.root)
        path.unlink()
        (self.root / ".env").write_text("TOKEN=not-a-real-token")
        with self.assertRaises(CheckError):
            content_scan(self.root)

    def test_mojang_binary_and_asset_cache_rejected(self):
        (self.root / "client.jar").write_bytes(b"jar")
        with self.assertRaises(CheckError):
            content_scan(self.root)
        (self.root / "client.jar").unlink()
        directory = self.root / "assets/objects/aa"
        directory.mkdir(parents=True)
        (directory / "hash").write_bytes(b"data")
        with self.assertRaises(CheckError):
            content_scan(self.root)

    def test_mojang_classes_in_renamed_jar_rejected(self):
        self.zip({"net/minecraft/server/Main.class": b"bytecode"}, "renamed.jar")
        with self.assertRaises(CheckError):
            content_scan(self.root)

    def test_original_pack_namespace_is_allowed(self):
        directory = self.root / "assets/minecraft/textures"
        directory.mkdir(parents=True)
        (directory / "original.png").write_bytes(b"original fixture")
        content_scan(self.root)

    def test_pack_requires_metadata_icon_and_assets(self):
        (self.root / "pack.mcmeta").write_text(
            '{"pack":{"pack_format":75,"description":"Original SCP assets"}}'
        )
        (self.root / "pack.png").write_bytes(b"fixture")
        asset = self.root / "assets/scp/icon.png"
        asset.parent.mkdir(parents=True)
        asset.write_bytes(b"fixture")
        inspect("pack", self.root)
        asset.unlink()
        with self.assertRaises(CheckError):
            inspect("pack", self.root)


class RuntimeContractTests(Scratch):
    def test_local_profile_policy_and_admin_negative_cases_are_mandatory(self):
        for case in (
            "launcher.auth",
            "launcher.local_profiles",
            "launcher.offline_download_denied",
            "security.nickname_admin",
            "security.offline_operators_opt_in",
            "security.admin_valid",
            "security.admin_wrong_key",
            "security.admin_replay",
            "security.admin_wrong_address",
            "security.admin_expired",
            "security.admin_legacy_client",
            "e2e.round",
        ):
            report = self.report(case)
            validate_report(report, case, "fresh", {"asset.zip": "hash"})
            required = next(iter(report["assertions"]))
            report["assertions"][required] = False
            with self.subTest(case=case), self.assertRaises(CheckError):
                validate_report(report, case, "fresh", {"asset.zip": "hash"})

    def test_launcher_cli_accepts_valid_and_rejects_corrupted_result(self):
        launcher_command(
            Path(sys.executable),
            ["-c", "print('{\"ok\": true}')"],
            self.root,
            self.root / "valid.log",
            valid=True,
        )
        launcher_command(
            Path(sys.executable),
            ["-c", "import sys;print('{\"ok\": false}');sys.exit(2)"],
            self.root,
            self.root / "invalid.log",
            valid=False,
        )
        with self.assertRaisesRegex(CheckError, "no JSON"):
            launcher_command(
                Path(sys.executable),
                ["-c", "print('no report')"],
                self.root,
                self.root / "missing.log",
                valid=True,
            )

    def report(self, case="protocol.parity"):
        return {
            "schema_version": 1,
            "case": case,
            "nonce": "fresh",
            "archive_sha256": {"asset.zip": "hash"},
            "assertions": {key: True for key in CASES[case][2]},
        }

    def test_full_runtime_coverage_passes(self):
        validate_report(
            self.report(), "protocol.parity", "fresh", {"asset.zip": "hash"}
        )

    def test_missing_false_truthy_stale_wrong_archive_reports_fail(self):
        report = self.report()
        mutants = []
        altered = copy.deepcopy(report)
        del altered["assertions"]["all_packet_variants"]
        mutants.append(altered)
        for value in (False, 1, "true", None):
            altered = copy.deepcopy(report)
            altered["assertions"]["all_packet_variants"] = value
            mutants.append(altered)
        for key, value in (
            ("nonce", "old"),
            ("archive_sha256", {}),
            ("case", "other"),
            ("schema_version", 2),
        ):
            altered = copy.deepcopy(report)
            altered[key] = value
            mutants.append(altered)
        for altered in mutants:
            with self.subTest(altered=altered), self.assertRaises(CheckError):
                validate_report(
                    altered, "protocol.parity", "fresh", {"asset.zip": "hash"}
                )

    def test_evidence_missing_empty_and_escaping_fail(self):
        for evidence in ([], ["missing.log"], ["../outside.log"]):
            with self.assertRaises(CheckError):
                evidence_files({"evidence": evidence}, self.root)
        (self.root / "evidence.log").write_text("real log")
        self.assertEqual(
            len(evidence_files({"evidence": ["evidence.log"]}, self.root)), 1
        )

    def test_real_driver_process_contract(self):
        subject = self.root / "unpacked client"
        subject.mkdir()
        driver = self.root / "fixture_driver.py"
        driver.write_text(
            "import json,os,pathlib\n"
            "out=pathlib.Path(os.environ['SCP_ACCEPTANCE_REPORT'])\n"
            "(out.parent/'observation.log').write_text('FIXTURE, NOT THE GAME: process executed')\n"
            "report=dict(schema_version=1,case=os.environ['SCP_ACCEPTANCE_CASE'],nonce=os.environ['SCP_ACCEPTANCE_NONCE'],archive_sha256=json.loads(os.environ['SCP_ACCEPTANCE_ARCHIVES']),assertions={k:True for k in ('all_packet_variants','client_server_bytes_equal','roundtrip_equal')},evidence=['observation.log'])\n"
            "out.write_text(json.dumps(report))\n"
        )
        result = run_case(
            "protocol.parity",
            {"argv": [sys.executable, str(driver)]},
            {"client": subject},
            {"asset.zip": "hash"},
            self.root / "result",
        )
        self.assertIn("observation.log", result["evidence_sha256"])

    def test_zero_exit_without_report_is_not_a_pass(self):
        with self.assertRaisesRegex(CheckError, "did not produce"):
            run_case(
                "protocol.parity",
                {"argv": [sys.executable, "-c", "pass"]},
                {"client": self.root},
                {},
                self.root / "result",
            )

    def test_nonzero_driver_and_timeout_fail(self):
        with self.assertRaisesRegex(CheckError, "exited 7"):
            run_case(
                "protocol.parity",
                {"argv": [sys.executable, "-c", "raise SystemExit(7)"]},
                {"client": self.root},
                {},
                self.root / "nonzero",
            )
        with self.assertRaisesRegex(CheckError, "timed out"):
            run_case(
                "protocol.parity",
                {
                    "argv": [sys.executable, "-c", "import time;time.sleep(5)"],
                    "timeout_s": 0.05,
                },
                {"client": self.root},
                {},
                self.root / "timeout",
            )


class LoadTests(unittest.TestCase):
    def fixture(self):
        machine = {
            "os": "fixture",
            "cpu": "fixture",
            "ram_bytes": 1024,
            "configuration": "fixture",
        }
        metrics = {
            "startup_s": 1,
            "peak_rss_bytes": 100 * 1024**2,
            "mean_cpu_percent": 20,
            "chunk_load_p95_ms": 10,
        }
        samples = [
            {
                "elapsed_s": t,
                "rss_bytes": 100 * 1024**2,
                "connected_play_bots": 10,
                "cpu_percent": 20,
            }
            for t in range(0, 7201, 30)
        ]
        return {"machine": machine, "metrics": metrics, "samples": samples}, {
            "machine": machine,
            "metrics": metrics,
        }

    def test_full_duration_flat_memory_comparable_baseline_passes(self):
        report, baseline = self.fixture()
        self.assertEqual(
            validate_load(report, baseline, 7201)["rss_slope_mib_per_min"], 0
        )

    def test_short_missing_bot_gap_growth_nan_and_regression_fail(self):
        for mutation in (
            "short",
            "bot",
            "gap",
            "growth",
            "nan",
            "baseline",
            "regression",
        ):
            report, baseline = self.fixture()
            elapsed = 7201
            if mutation == "short":
                elapsed = 60
            elif mutation == "bot":
                report["samples"][10]["connected_play_bots"] = 9
            elif mutation == "gap":
                del report["samples"][10]
            elif mutation == "growth":
                for sample in report["samples"]:
                    sample["rss_bytes"] += sample["elapsed_s"] * 1024**2 / 60
            elif mutation == "nan":
                report["samples"][0]["cpu_percent"] = float("nan")
            elif mutation == "baseline":
                baseline["machine"] = {"cpu": "different"}
            elif mutation == "regression":
                report["metrics"] = dict(report["metrics"], startup_s=1.2)
            with self.subTest(mutation=mutation), self.assertRaises(CheckError):
                validate_load(report, baseline, elapsed)


class NetworkTests(unittest.TestCase):
    def test_varint_boundaries_and_truncation(self):
        for value in (0, 1, 127, 128, 32767, 2**31 - 1, -1):
            self.assertEqual(read_varint(io.BytesIO(varint(value))), value & 0xFFFFFFFF)
        for data in (b"", b"\x80", b"\x80" * 6):
            with self.assertRaises(CheckError):
                read_varint(io.BytesIO(data))

    def test_status_against_real_local_tcp_socket(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        reply = {
            "version": {"name": "FIXTURE", "protocol": 999},
            "players": {"online": 10, "max": 20},
        }

        def serve():
            with listener:
                connection, _ = listener.accept()
                with connection:
                    connection.recv(4096)
                    payload = json.dumps(reply).encode()
                    connection.sendall(frame(b"\0" + varint(len(payload)) + payload))

        thread = threading.Thread(target=serve)
        thread.start()
        try:
            self.assertEqual(status(port), reply)
        finally:
            thread.join(timeout=3)


class LifecycleFixtureTests(Scratch):
    def fixture_server(self):
        # A controllable process+TCP fixture tests harness mechanics only, never the game.
        (self.root / "server.properties").write_text("level-name=world\n")
        source = r"""
import json,os,pathlib,socket,struct,sys,threading
root=pathlib.Path.cwd()
world=root/'world'
world.mkdir(exist_ok=True)
(world/'level.dat').write_bytes(b'FIXTURE: NOT A MINECRAFT WORLD')
listener=socket.socket()
listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
listener.bind(('127.0.0.1',int(os.environ['HYBRID_SERVER_PORT'])))
listener.listen()
def vi(value):
    result=bytearray()
    while True:
        byte=value&127
        value >>= 7
        result.append(byte|(128 if value else 0))
        if not value: return bytes(result)
def serve():
    while True:
        try: connection,_=listener.accept()
        except OSError: return
        with connection:
            connection.recv(4096)
            text=json.dumps(dict(version=dict(name='FIXTURE',protocol=999),players=dict(online=0,max=20))).encode()
            payload=b'\0'+vi(len(text))+text
            connection.sendall(vi(len(payload))+payload)
threading.Thread(target=serve,daemon=True).start()
print('SCP: Am I Alive? gameplay suite enabled [FIXTURE]',flush=True)
if (root/'inject-error').exists(): print('ERROR injected fixture error',flush=True)
for line in sys.stdin:
    if line.startswith('forceload'): print('commands.forceload.added.single',flush=True)
    elif line.startswith('setblock'):
        (world/'block').write_text('gold')
        print('commands.setblock.success',flush=True)
    elif line.startswith('execute'):
        print('commands.execute.conditional.pass' if (world/'block').exists() else 'commands.execute.conditional.fail',flush=True)
    elif line.startswith('stop'): break
listener.close()
"""
        (self.root / "fixture_server.py").write_text(source)
        if os.name == "nt":
            (self.root / "start-server.bat").write_text(
                f'@echo off\n"{sys.executable}" "%~dp0fixture_server.py"\n'
            )
        else:
            script = self.root / "start-server.sh"
            script.write_text(
                f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/fixture_server.py"\n'
            )
            script.chmod(0o755)

    def test_real_process_and_tcp_restart_checks_durable_marker(self):
        self.fixture_server()
        # A second world's level.dat must not confuse primary-world persistence.
        (self.root / "scp_facility").mkdir()
        (self.root / "scp_facility/level.dat").write_bytes(b"SECOND FIXTURE WORLD")
        result = lifecycle(
            self.root,
            self.root / "evidence",
            with_plugin=True,
            accept_eula=True,
            timeout=3,
        )
        self.assertTrue(result["block_preserved"])
        self.assertEqual(result["clean_stops"], 2)

    def test_server_log_error_fails(self):
        self.fixture_server()
        (self.root / "inject-error").touch()
        with self.assertRaisesRegex(CheckError, "logged an error"):
            lifecycle(
                self.root,
                self.root / "evidence",
                with_plugin=True,
                accept_eula=True,
                timeout=3,
            )

    def test_no_implicit_eula_acceptance(self):
        with self.assertRaisesRegex(CheckError, "accept-eula"):
            lifecycle(
                self.root,
                self.root / "evidence",
                with_plugin=True,
                accept_eula=False,
                timeout=1,
            )


class FailClosedTests(Scratch):
    def test_no_archives_marks_every_gate_failed_and_writes_junit(self):
        from argparse import Namespace

        args = Namespace(
            archives=self.root / "missing",
            output=self.root / "evidence",
            scenarios=None,
            baseline=None,
            accept_eula=False,
            server_timeout=1,
        )
        with contextlib.redirect_stdout(io.StringIO()) as captured:
            code = execute(args)
        self.assertIn("Gates passed: 0/9", captured.getvalue())
        self.assertEqual(code, 1)
        report = json.loads((args.output / "results.json").read_text())
        self.assertFalse(report["success"])
        self.assertEqual([g["gate"] for g in report["gates"]], list(range(2, 11)))
        self.assertTrue(all(g["status"] == "fail" for g in report["gates"]))
        self.assertTrue((args.output / "junit.xml").is_file())

    def test_partial_result_never_passes_untested_gates(self):
        results = Results()
        with contextlib.redirect_stdout(io.StringIO()):
            results.check(3, "fixture-only", lambda: None)
        output = self.root / "out"
        output.mkdir()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(results.write(output, {}, "fixture"), 1)

    def test_existing_evidence_is_rejected(self):
        from argparse import Namespace

        args = Namespace(output=self.root)
        (self.root / "stale.log").write_text("stale")
        with self.assertRaises(CheckError):
            execute(args)


if __name__ == "__main__":
    unittest.main()
