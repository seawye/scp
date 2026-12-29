#!/usr/bin/env python3
"""Fail-closed release gates 2-10. No builds, source-tree tests or pretend passes."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
import xml.etree.ElementTree as ET
from pathlib import Path

from archives import (
    ASSETS,
    OPTIONAL,
    CheckError,
    checksums,
    inspect,
    require,
    sha256,
    unpack,
)
from launcher import verify_bundle
from scenarios import CASES, run_case
from server_runtime import lifecycle

GATES = {
    2: "Protocol",
    3: "Archives and startup scripts",
    4: "Server cold start, restart and clean stop",
    5: "Map installation and traversal",
    6: "Existing gameplay",
    7: "Client",
    8: "Launcher",
    9: "Launcher to a running round",
    10: "Two hours with ten bots and baseline comparison",
}


class Results:
    def __init__(self):
        self.cases: list[dict] = []

    def check(self, gate: int, name: str, function) -> bool:
        start = time.monotonic()
        try:
            detail = function()
            self.cases.append(
                {
                    "gate": gate,
                    "case": name,
                    "status": "pass",
                    "duration_s": time.monotonic() - start,
                    "detail": detail,
                }
            )
            print(f"PASS gate {gate}: {name}", flush=True)
            return True
        except Exception as error:  # noqa: BLE001 -- every unexpected case error must become a blocking failure, with the remaining gates still reported
            self.cases.append(
                {
                    "gate": gate,
                    "case": name,
                    "status": "fail",
                    "duration_s": time.monotonic() - start,
                    "error": f"{type(error).__name__}: {error}",
                }
            )
            print(f"FAIL gate {gate}: {name}: {error}", flush=True)
            if not isinstance(error, (CheckError, OSError, ValueError)):
                traceback.print_exc()
            return False

    def write(self, output: Path, hashes: dict, extraction: str) -> int:
        gates = []
        for number, title in GATES.items():
            cases = [case for case in self.cases if case["gate"] == number]
            gates.append(
                {
                    "gate": number,
                    "name": title,
                    "status": "pass"
                    if cases and all(c["status"] == "pass" for c in cases)
                    else "fail",
                    "cases": cases,
                }
            )
        success = all(gate["status"] == "pass" for gate in gates)
        data = {
            "schema_version": 1,
            "success": success,
            "archive_sha256": hashes,
            "extraction_root": extraction,
            "gates": gates,
            "limits": [
                "Gate 1 build/lint/unit CI is separate.",
                "Gate 11 real Windows 10 with the local SCP-profile launch path is separate. Microsoft/owner surfaces and all launcher Minecraft downloads must be absent; game inputs come from the user's official local install.",
                "No stable release may rely solely on this report.",
            ],
        }
        (output / "results.json").write_text(json.dumps(data, indent=2) + "\n")
        suite = ET.Element(
            "testsuite",
            name="release-archives",
            tests=str(len(self.cases)),
            failures=str(sum(c["status"] == "fail" for c in self.cases)),
            time=f"{sum(c['duration_s'] for c in self.cases):.3f}",
        )
        for case in self.cases:
            element = ET.SubElement(
                suite,
                "testcase",
                classname=f"gate.{case['gate']}",
                name=case["case"],
                time=f"{case['duration_s']:.3f}",
            )
            if case["status"] == "fail":
                ET.SubElement(element, "failure", message=case["error"]).text = case[
                    "error"
                ]
        ET.ElementTree(suite).write(
            output / "junit.xml", encoding="utf-8", xml_declaration=True
        )
        print(
            f"\nGates passed: {sum(g['status'] == 'pass' for g in gates)}/9. Stable-release approval: {'NOT PROVIDED (gate 1/11 separate)' if success else 'BLOCKED'}."
        )
        return 0 if success else 1


def manifest(root: Path) -> None:
    path = root / "release-manifest.json"
    require(path.is_file(), f"{root.name}: release-manifest.json missing")
    data = json.loads(path.read_text())
    require(
        data.get("schema_version", data.get("schema")) == 1,
        "Unknown release manifest schema",
    )
    require(
        data.get("version") and data.get("commit") and data.get("component"),
        "Release manifest version/commit/component missing",
    )
    from archives import safe_name

    files = data.get("files")
    require(isinstance(files, dict) and files, "Release manifest file list missing")
    actual = {
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if p.is_file() and p != path
    }
    require(
        actual == set(files),
        f"Release manifest coverage differs: missing={sorted(actual - set(files))}, extra={sorted(set(files) - actual)}",
    )
    for name, record in files.items():
        path = root / safe_name(name)
        require(isinstance(record, dict), f"Invalid manifest record: {name}")
        require(
            path.is_file()
            and path.stat().st_size == record.get("size")
            and sha256(path) == record.get("sha256"),
            f"Manifest mismatch: {name}",
        )


def consistent_assets(roots: dict[str, Path], hashes: dict[str, str]) -> dict:
    from archives import one, safe_name

    require(
        set(ASSETS) <= set(roots),
        "All mandatory archives must pass inspection before cross-asset comparison",
    )
    metadata = [
        json.loads((roots[key] / "release-manifest.json").read_text())
        for key in ("client", "core", "plugins", "complete")
    ]
    require(
        len({item["version"] for item in metadata}) == 1,
        "Release asset versions differ",
    )
    require(
        len({item["commit"] for item in metadata}) == 1,
        "Release assets were built from different commits",
    )
    require(
        sha256(one(roots["core"], "hybrid.exe"))
        == sha256(one(roots["complete"], "hybrid.exe")),
        "Complete bundle has a different server core",
    )
    require(
        sha256(one(roots["plugins"], "scp_bundle.dll"))
        == sha256(one(roots["complete"], "scp_bundle.dll")),
        "Complete bundle has a different SCP plugin",
    )
    pack_hash = hashes[ASSETS["pack"]]
    for key in ("client", "complete"):
        require(
            sha256(one(roots[key], ASSETS["pack"])) == pack_hash,
            f"{key} ships a different resource pack",
        )
    map_metadata = json.loads(one(roots["map"], "map-manifest.json").read_text())
    for record in map_metadata["files"]:
        relative = safe_name(record["path"])
        expected = roots["complete"] / relative
        require(
            expected.is_file() and sha256(expected) == record["sha256"],
            f"Complete bundle map differs: {relative}",
        )
    return {
        "version": metadata[0]["version"],
        "commit": metadata[0]["commit"],
        "matching_embedded_components": True,
    }


def execute(args) -> int:
    output = args.output.resolve()
    require(
        not output.exists() or not any(output.iterdir()),
        "Output must be a new/empty directory (stale evidence is forbidden)",
    )
    output.mkdir(parents=True, exist_ok=True)
    results = Results()
    hashes = {}
    archives = args.archives.resolve()
    specs, baseline = {}, None
    # Invalid/missing configuration is a failed runtime case, never a fallback pass.
    config_error = None
    try:
        if args.scenarios:
            specs = json.loads(args.scenarios.read_text(encoding="utf-8"))
            require(
                isinstance(specs, dict),
                "Scenarios JSON must be an object keyed by case name",
            )
            require(
                not set(specs) - set(CASES),
                f"Unknown scenarios: {sorted(set(specs) - set(CASES))}",
            )
        if args.baseline:
            baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    except (CheckError, OSError, ValueError, TypeError) as error:
        config_error = str(error)
    if isinstance(specs, dict):
        specs.setdefault(
            "load.two_hours",
            {
                "argv": [
                    sys.executable,
                    str(Path(__file__).with_name("headless_load.py").resolve()),
                ],
                "timeout_s": 10800,
            },
        )
    checksum_ok = results.check(
        3, "archives.sha256", lambda: hashes.update(checksums(archives))
    )
    with tempfile.TemporaryDirectory(prefix="SCP acceptance ") as temporary:
        work = Path(temporary)
        roots = {}
        for key, name in {
            **ASSETS,
            **{k: v for k, v in OPTIONAL.items() if (archives / v).is_file()},
        }.items():
            path = archives / name

            def extract(key=key, path=path):
                require(
                    path.is_file(),
                    f"Missing final archive: {path.name}; build and download release artifacts first",
                )
                require(
                    checksum_ok,
                    "Unverified archives must not be extracted or executed; fix SHA256SUMS",
                )
                root = unpack(path, work / key)
                inspect(key, root)
                if key not in {"pack", "map"}:
                    manifest(root)
                roots[key] = root
                return {
                    "archive": path.name,
                    "sha256": hashes[path.name],
                    "unpacked_files": sum(p.is_file() for p in root.rglob("*")),
                }

            results.check(3, f"archives.{key}", extract)
        results.check(
            3,
            "archives.consistent_versions_and_components",
            lambda: consistent_assets(roots, hashes),
        )

        # Run actual packaged start scripts. Complete Windows is mandatory; Linux is additive.
        platform = "complete" if os.name == "nt" else "linux"

        def server_run(key, plugin, label):
            require(key in roots, f"{key} server archive unavailable or invalid")
            with tempfile.TemporaryDirectory(prefix="SCP server ") as run_dir:
                root = Path(run_dir) / "bundle with spaces"
                shutil.copytree(roots[key], root)
                return lifecycle(
                    root,
                    output / label,
                    with_plugin=plugin,
                    accept_eula=args.accept_eula,
                    timeout=args.server_timeout,
                )

        complete_ok = False
        if platform == "complete":
            complete_ok = results.check(
                4,
                "server.lifecycle",
                lambda: server_run("complete", True, "server-lifecycle"),
            )
            results.check(
                3,
                "scripts.complete",
                lambda: require(
                    complete_ok, "Complete bundle start script/lifecycle did not pass"
                ),
            )
            results.check(
                3, "scripts.core", lambda: server_run("core", False, "core-script")
            )
        else:
            results.check(
                4,
                "server.lifecycle",
                lambda: require(
                    False,
                    "Mandatory archives target Windows x64; run acceptance on a Windows runner (Linux is not a Windows run)",
                ),
            )
            if "linux" in roots:
                results.check(
                    3,
                    "scripts.linux",
                    lambda: server_run("linux", False, "linux-script"),
                )

        def launcher_integrity():
            require("client" in roots, "Client archive unavailable or invalid")
            with tempfile.TemporaryDirectory(prefix="SCP launcher ") as disposable:
                root = Path(disposable) / "bundle with spaces"
                shutil.copytree(roots["client"], root)
                return verify_bundle(root, output / "launcher-integrity")

        results.check(8, "launcher.portable_integrity", launcher_integrity)

        for case, (gate, _, _) in CASES.items():
            if os.name == "nt" and case in {"scripts.core", "scripts.complete"}:
                continue

            def scenario(case=case):
                require(
                    config_error is None,
                    f"Invalid runtime configuration: {config_error}",
                )
                require(
                    case in specs,
                    f"{case}: no real runtime driver configured; see tools/acceptance/README.md",
                )
                # Each scenario receives a clean copy, never another scenario's mutated installation.
                with tempfile.TemporaryDirectory(prefix="SCP runtime ") as runtime:
                    copies = {}
                    for key, root in roots.items():
                        copies[key] = Path(runtime) / key
                        shutil.copytree(root, copies[key])
                    return run_case(
                        case,
                        specs[case],
                        copies,
                        hashes,
                        output / case,
                        baseline,
                        accept_eula=args.accept_eula,
                    )

            results.check(gate, case, scenario)
        return results.write(output, hashes, str(work))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archives",
        type=Path,
        required=True,
        help="Downloaded final assets and SHA256SUMS",
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="New/empty evidence directory"
    )
    parser.add_argument(
        "--scenarios",
        type=Path,
        help="Trusted workflow-owned runtime driver argv per case",
    )
    parser.add_argument(
        "--baseline", type=Path, help="Same-machine pre-change load baseline JSON"
    )
    parser.add_argument(
        "--accept-eula",
        action="store_true",
        help="Explicit consent to the Minecraft EULA for disposable test servers",
    )
    parser.add_argument("--server-timeout", type=float, default=180)
    args = parser.parse_args()
    try:
        require(0 < args.server_timeout <= 900, "Server timeout must be in (0,900]")
        return execute(args)
    except (CheckError, OSError, ValueError) as error:
        print(f"Acceptance setup failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
