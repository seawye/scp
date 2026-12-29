"""Invoke the real packaged launcher's integrity CLI, including corrupted input."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from archives import one, require
from processes import start_process, stop_tree


def command(
    executable: Path, args: list[str], root: Path, log: Path, *, valid: bool
) -> dict:
    environment = os.environ.copy()
    # Keep all launcher's account/settings writes away from the runner's real profile.
    home = log.parent / "profile"
    home.mkdir(exist_ok=True)
    environment.update(
        HOME=str(home),
        USERPROFILE=str(home),
        APPDATA=str(home / "AppData/Roaming"),
        LOCALAPPDATA=str(home / "AppData/Local"),
        XDG_DATA_HOME=str(home / ".local/share"),
        XDG_CONFIG_HOME=str(home / ".config"),
    )
    with log.open("wb") as output:
        process = start_process(
            [str(executable), *args],
            cwd=root,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
        try:
            code = process.wait(timeout=60)
        finally:
            stop_tree(process)
    text = log.read_text(encoding="utf-8-sig", errors="replace")
    try:
        # Diagnostic lines may precede the CLI's final JSON record.
        decoder = json.JSONDecoder()
        records = []
        for index, char in enumerate(text):
            if char == "{":
                try:
                    record, _ = decoder.raw_decode(text[index:])
                    if isinstance(record, dict) and "ok" in record:
                        records.append(record)
                except ValueError:
                    pass
        require(records, "Launcher emitted no JSON integrity result")
        record = records[-1]
    except ValueError as error:
        raise ValueError("Launcher emitted invalid JSON") from error
    require(
        record.get("ok") is valid,
        f"Launcher did not {'accept the valid' if valid else 'reject the damaged'} bundle",
    )
    require((code == 0) is valid, f"Unexpected launcher exit {code}")
    return record


def verify_bundle(root: Path, output: Path) -> dict:
    require(
        os.name == "nt", "Packaged launcher is Windows x64; run this check on Windows"
    )
    output.mkdir(parents=True, exist_ok=False)
    executable = one(root, "scp-launcher.exe")
    metadata = json.loads(one(root, "SCP-Client.json").read_text())
    command(
        executable,
        ["--scp-verify-bundle", str(root)],
        root,
        output / "valid-bundle.log",
        valid=True,
    )
    pack = one(root, "SCP-Resource-Pack.json").parent
    command(
        executable,
        ["--scp-verify-pack", str(pack)],
        root,
        output / "valid-pack.log",
        valid=True,
    )
    # Corrupt a resource, never the executable we are about to run.
    archive = pack / "SCP-Resource-Pack.zip"
    original = archive.read_bytes()
    try:
        archive.write_bytes(original + b"\nacceptance-corruption\n")
        command(
            executable,
            ["--scp-verify-pack", str(pack)],
            root,
            output / "damaged-pack.log",
            valid=False,
        )
        command(
            executable,
            ["--scp-verify-bundle", str(root)],
            root,
            output / "damaged-bundle.log",
            valid=False,
        )
    finally:
        archive.write_bytes(original)
    command(
        executable,
        ["--scp-verify-bundle", str(root)],
        root,
        output / "restored-bundle.log",
        valid=True,
    )
    require(bool(metadata), "Empty portable bundle inventory")
    return {
        "valid_accepted": True,
        "damaged_pack_rejected": True,
        "damaged_bundle_rejected": True,
        "restored_accepted": True,
        "limit": "Does not substitute for real download/repair/cancellation/auth/UI scenarios",
    }
