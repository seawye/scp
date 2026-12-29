#!/usr/bin/env python3
"""Linux-only core-server measurement on disposable worlds, not an SCP acceptance test."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import statistics
import subprocess
import threading
import time


def proc_sample(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1].split()
    return {"t": time.monotonic(), "cpu_ticks": int(fields[11]) + int(fields[12]),
            "rss_mib": int(fields[21]) * os.sysconf("SC_PAGE_SIZE") / 1024**2,
            "threads": int(fields[17])}


def sample_phase(pid, seconds):
    rows = []
    until = time.monotonic() + seconds
    while True:
        rows.append(proc_sample(pid))
        if rows[-1]["t"] >= until:
            break
        time.sleep(0.25)
    cpu_percent = 100 * (rows[-1]["cpu_ticks"] - rows[0]["cpu_ticks"]) / (
        os.sysconf("SC_CLK_TCK") * (rows[-1]["t"] - rows[0]["t"]))
    return {"cpu_percent_one_core": cpu_percent,
            "rss_median_mib": statistics.median(r["rss_mib"] for r in rows),
            "rss_peak_mib": max(r["rss_mib"] for r in rows),
            "threads_max": max(r["threads"] for r in rows), "samples": rows}


def run_session(binary, loadbot, folder, logs, suffix, seconds, players):
    lines = queue.Queue()
    env = {**os.environ, "HYBRID_EULA": "true", "HYBRID_COLOR": "never"}
    start = time.monotonic()
    proc = subprocess.Popen([str(binary), "run", "--dir", str(folder)], env=env,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, bufsize=1)
    bot = None

    def read():
        with (logs / f"{suffix}-server.log").open("w") as output:
            for line in proc.stdout:
                at = time.monotonic()
                output.write(line)
                output.flush()
                lines.put((at, line))
            lines.put((time.monotonic(), None))

    reader = threading.Thread(target=read)
    reader.start()

    def until(text, timeout=120):
        deadline = time.monotonic() + timeout
        while True:
            at, line = lines.get(timeout=max(0.001, deadline - time.monotonic()))
            if line is None:
                raise RuntimeError(f"server exited before {text!r}; see logs")
            if text in line:
                return at, line

    result = {}
    try:
        ready, _ = until("Done (")
        result["startup_seconds"] = ready - start
        # Exclude the initial post-start idle memory release from the steady idle window.
        time.sleep(3)
        result["idle"] = sample_phase(proc.pid, seconds)
        if loadbot:
            botlog = logs / f"{suffix}-bots.jsonl"
            with botlog.open("w") as output:
                bot = subprocess.Popen(
                    [str(loadbot), "--host", "127.0.0.1", "--port", "25579",
                     "--source-ips", "1", "--view-distance", "4", "--prefix", "perf",
                     "--seed", "1", "--movement", "still"],
                    stdin=subprocess.PIPE, stdout=output,
                    stderr=(logs / f"{suffix}-bots-stderr.log").open("w"), text=True,
                )
                bot.stdin.write(f"target {players}\n")
                bot.stdin.flush()
                time.sleep(10)
                result["players"] = sample_phase(proc.pid, seconds)
                proc.stdin.write("list\ntps\n")
                proc.stdin.flush()
                bot.stdin.write("quit\n")
                bot.stdin.flush()
                bot.wait(timeout=10)
            reports = [json.loads(line) for line in botlog.read_text().splitlines()
                       if line.startswith("{")]
            result["bot_reports"] = len(reports)
            result["online_last"] = reports[-1]["online"] if reports else 0
            result["bot_failed"] = reports[-1]["failed"] if reports else None
            result["bot_disconnected"] = reports[-1]["disconnected"] if reports else None
            result["bot_chunks"] = reports[-1]["chunks"] if reports else None
            if result["online_last"] != players or result["bot_failed"] != 0:
                raise RuntimeError(f"player workload not reached: {result}")
        proc.stdin.write("stop\n")
        proc.stdin.flush()
        result["exit_code"] = proc.wait(timeout=30)
        if result["exit_code"]:
            raise RuntimeError(f"unclean server exit: {result['exit_code']}")
        return result
    finally:
        if bot and bot.poll() is None:
            bot.kill()
            bot.wait()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        reader.join(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--loadbot", type=Path)
    parser.add_argument("--vanilla-cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--players", type=int, default=4)
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    binary = args.binary.resolve()
    loadbot = args.loadbot.resolve() if args.loadbot else None
    result = {"binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
              "setup": "fresh worlds, seed 12345, balanced profile, 2 CPU/2048 MiB "
                       "configured budget (not OS limits), view/simulation 4, offline "
                       "loopback only; no plugins; vanilla assets prewarmed; "
                       "CPU 100%=one core; RSS sampled every 250ms", "rounds": []}
    for index in range(args.rounds):
        folder = args.out / f"world-{index + 1}"
        folder.mkdir()
        (folder / "cache").mkdir()
        shutil.copytree(args.vanilla_cache, folder / "cache/vanilla")
        (folder / "server.properties").write_text(
            "server-ip=127.0.0.1\nserver-port=25579\nonline-mode=false\nlevel-seed=12345\n"
            "view-distance=4\nsimulation-distance=4\nallow-flight=true\n"
            "pause-when-empty-seconds=0\n")
        (folder / "hybrid.toml").write_text(
            'profile = "balanced"\n[performance.budget]\ncpu = 2.0\nmemory = 2048\n'
            '[updates]\nauto-update = false\n')
        cold = run_session(binary, loadbot, folder, args.out, f"{index + 1}-fresh",
                           args.seconds, args.players)
        restart = run_session(binary, None, folder, args.out, f"{index + 1}-restart",
                              args.seconds, args.players)
        result["rounds"].append({"fresh": cold, "restart": restart})
        (args.out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
        # Worlds/cache contain locally extracted Mojang data; do not distribute them.
        shutil.rmtree(folder)
    print(json.dumps([{k: {"startup_seconds": v["startup_seconds"],
                           "idle": {p: n for p, n in v["idle"].items() if p != "samples"},
                           "players": {p: n for p, n in v.get("players", {}).items()
                                       if p != "samples"}}
                       for k, v in r.items()} for r in result["rounds"]], indent=2))


if __name__ == "__main__":
    main()
