#!/usr/bin/env python3
"""Real ten-client soak driver. Prepared, legally sourced client resources are required."""

from __future__ import annotations

import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

from archives import CheckError, one, require
from processes import start_process, stop_tree
from scenarios import CASES
from server_runtime import RunningServer, free_port, status


def tree_metrics(process, psutil):
    cpu, rss = 0.0, 0
    processes = [psutil.Process(process.pid)]
    processes.extend(processes[0].children(recursive=True))
    for item in processes:
        try:
            times = item.cpu_times()
            cpu += times.user + times.system
            rss += item.memory_info().rss
        except psutil.NoSuchProcess:
            continue
    require(rss > 0, "Server process tree disappeared")
    return cpu, rss


def prepare_resources(client: Path, output: Path) -> list[str]:
    """Use the shipped preparer and user-owned verified inputs, never bundle Mojang data."""
    preparer = one(client, "scp-prepare.exe" if os.name == "nt" else "scp-prepare")
    evidence = []
    for mode, switches in (
        ("prepare", ["--prepare", "--complete"]),
        ("check", ["--check"]),
    ):
        name = f"resources-{mode}.log"
        evidence.append(name)
        command = [
            str(preparer),
            *switches,
            "--root",
            str(client),
            "--output",
            str(client / "resources"),
        ]
        with (output / name).open("wb") as log:
            process = start_process(
                command,
                cwd=client,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                code = process.wait(timeout=1800)
            finally:
                stop_tree(process)
        require(
            code == 0,
            f"Packaged resource {mode} failed with {code}; provide licensed pinned game/server inputs and JDK25, see {name}",
        )
    return evidence


def main() -> int:
    import psutil

    require(
        os.environ.get("SCP_ACCEPTANCE_CASE") == "load.two_hours",
        "Run this driver through run.py, not as a release approval by itself",
    )
    require(
        os.environ.get("SCP_ACCEPTANCE_EULA") == "true",
        "Set SCP_ACCEPTANCE_EULA=true only after accepting the Minecraft EULA",
    )
    roots = json.loads(os.environ["SCP_ACCEPTANCE_ROOTS"])
    client, complete, output = (
        Path(roots[key]) for key in ("client", "complete", "output")
    )
    executable = one(client, "scp-client.exe" if os.name == "nt" else "scp-client")
    preparation_evidence = prepare_resources(client, output)
    resources = executable.parent / "resources"
    require(
        resources.is_dir(),
        "Prepare licensed client resources inside the disposable client installation first",
    )
    server = RunningServer(
        complete, output / "server.log", free_port(), 300, offline_test=True
    )
    clients, logs = [], []
    chunks_ms, samples = [], []
    try:
        startup = server.start()
        server_process = server.process
        if server_process is None:
            raise CheckError("Packaged server did not create a process")
        server.wait_for(r"SCP: Am I Alive\? gameplay suite enabled")
        for index in range(10):
            home = output / f"bot-{index:02}"
            home.mkdir()
            log = (output / f"bot-{index:02}.log").open("wb")
            logs.append(log)
            command = [
                str(executable),
                "--headless",
                "--server",
                f"127.0.0.1:{server.port}",
                "--name",
                f"ScpSoak{index:02}",
                "--resources",
                str(resources),
                "--game-dir",
                str(home),
                "--render-distance",
                "2",
            ]
            clients.append(
                start_process(
                    command,
                    cwd=client,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                )
            )
        join_deadline = time.monotonic() + 180
        while status(server.port)["players"]["online"] < 10:
            require(
                all(p.poll() is None for p in clients),
                "A real headless client exited before joining",
            )
            require(
                time.monotonic() < join_deadline,
                "Ten real clients did not reach the server within 180 seconds",
            )
            time.sleep(0.25)
        start = previous = time.monotonic()
        previous_cpu, _ = tree_metrics(server_process, psutil)
        sample_file = output / "samples.jsonl"
        with sample_file.open("w") as stream:
            index = 0
            while True:
                now = time.monotonic()
                require(
                    server_process.poll() is None
                    and all(p.poll() is None for p in clients),
                    "Server/client crash during soak",
                )
                online = status(server.port)["players"]["online"]
                require(online >= 10, f"Only {online} clients remain connected")
                cpu, rss = tree_metrics(server_process, psutil)
                percent = max(
                    0, 100 * (cpu - previous_cpu) / max(now - previous, 0.001)
                )
                sample = {
                    "elapsed_s": now - start,
                    "rss_bytes": rss,
                    "cpu_percent": percent,
                    "connected_play_bots": online,
                }
                samples.append(sample)
                stream.write(json.dumps(sample) + "\n")
                stream.flush()
                previous, previous_cpu = now, cpu
                if now - start >= 7200:
                    break
                if index % 4 == 0:
                    # Observe actual newly loaded chunks via the server's execute-if-loaded condition.
                    # This is chunk acquisition latency (includes a tick), not an invented MSPT.
                    x = 1024 + 16 * (index // 4)
                    chunk_start = time.monotonic()
                    server.command(f"forceload add {x} 1024")
                    deadline = time.monotonic() + 10
                    while True:
                        offset = len(server.text())
                        server.command(f"execute if loaded {x} 120 1024")
                        try:
                            original = server.timeout
                            server.timeout = min(
                                0.25, max(0.01, deadline - time.monotonic())
                            )
                            server.wait_for(
                                r"(?:commands\.execute\.conditional\.pass|test passed)",
                                offset,
                            )
                            break
                        except CheckError:
                            require(
                                time.monotonic() < deadline,
                                "Forced chunk did not load within 10s",
                            )
                        finally:
                            server.timeout = original
                    chunks_ms.append((time.monotonic() - chunk_start) * 1000)
                    server.command(f"forceload remove {x} 1024")
                index += 1
                time.sleep(max(0, start + index * 20 - time.monotonic()))
        for process in clients:
            stop_tree(process)
        clients.clear()
        server.stop()
        for log in logs:
            log.flush()
        require(
            all(
                "SCP resource pack"
                in (output / f"bot-{index:02}.log").read_text(errors="replace")
                for index in range(10)
            ),
            "Not all headless clients mounted the SCP pack",
        )
        # This driver does not claim visible rendering or account authentication.
        report = {
            "schema_version": 1,
            "case": "load.two_hours",
            "nonce": os.environ["SCP_ACCEPTANCE_NONCE"],
            "archive_sha256": json.loads(os.environ["SCP_ACCEPTANCE_ARCHIVES"]),
            "assertions": {key: True for key in CASES["load.two_hours"][2]},
            "evidence": preparation_evidence
            + ["server.log", "samples.jsonl"]
            + [f"bot-{index:02}.log" for index in range(10)],
            "machine": {
                "os": platform.platform(),
                "cpu": platform.processor(),
                "logical_cpus": psutil.cpu_count(),
                "ram_bytes": psutil.virtual_memory().total,
                "configuration": "headless-load-v1:10clients:render-distance2:20s-samples",
            },
            "samples": samples,
            "metrics": {
                "startup_s": startup["startup_s"],
                "peak_rss_bytes": max(s["rss_bytes"] for s in samples),
                "mean_cpu_percent": statistics.mean(
                    s["cpu_percent"] for s in samples[1:]
                ),
                "chunk_load_p95_ms": sorted(chunks_ms)[
                    math.ceil(len(chunks_ms) * 0.95) - 1
                ],
            },
        }
        Path(os.environ["SCP_ACCEPTANCE_REPORT"]).write_text(
            json.dumps(report, indent=2) + "\n"
        )
        return 0
    finally:
        for process in clients:
            stop_tree(process)
        server.close()
        for log in logs:
            log.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        CheckError,
        OSError,
        ValueError,
        ImportError,
        subprocess.SubprocessError,
    ) as error:
        print(f"Headless soak FAILED: {error}", file=sys.stderr)
        sys.exit(1)
