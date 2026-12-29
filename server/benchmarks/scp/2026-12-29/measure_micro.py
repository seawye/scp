#!/usr/bin/env python3
"""Interleave already-built benchmark binaries; never include build time."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess


def duration_us(value):
    match = re.fullmatch(r"([0-9.]+)(ns|µs|ms|s)", value)
    if not match:
        raise ValueError(f"unrecognised duration: {value}")
    return float(match[1]) * {"ns": 0.001, "µs": 1, "ms": 1000, "s": 1e6}[match[2]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=6)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    binaries = {"before": args.before.resolve(), "after": args.after.resolve()}
    result = {
        "unit": "microseconds_per_iteration",
        "rounds": [],
        "binary_sha256": {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in binaries.items()
        },
        "method": "AB BA AB BA AB BA; 100 calibrated samples per benchmark per run; "
                  "MICROBENCH_MEASURE_MS=1000; median of round medians; no CPU affinity",
    }
    pattern = re.compile(r"^(.+?)\s+time: \[(\S+) (\S+) (\S+)\] \((\d+) samples\)$", re.M)
    for index in range(args.rounds):
        for side in (["before", "after"] if index % 2 == 0 else ["after", "before"]):
            output = subprocess.check_output(
                [str(binaries[side]), "--bench"], text=True,
                env={**os.environ, "MICROBENCH_MEASURE_MS": "1000"},
            )
            (args.out / f"{index + 1}-{side}.log").write_text(output)
            values = {
                m[1].strip(): {"min": duration_us(m[2]), "median": duration_us(m[3]),
                               "max": duration_us(m[4]), "samples": int(m[5])}
                for m in pattern.finditer(output)
            }
            if len(values) != 8:
                raise RuntimeError(f"expected all 8 original benchmarks, got {len(values)}")
            result["rounds"].append({"round": index + 1, "side": side, "benchmarks": values})
    summary = {}
    for name in values:
        sides = {}
        for side in binaries:
            medians = [r["benchmarks"][name]["median"] for r in result["rounds"]
                       if r["side"] == side]
            median = statistics.median(medians)
            sides[side] = {
                "median": median, "min_round": min(medians), "max_round": max(medians),
                "mad_percent": 100 * statistics.median(abs(x - median) for x in medians) / median,
            }
        sides["change_percent"] = 100 * (sides["after"]["median"] / sides["before"]["median"] - 1)
        summary[name] = sides
    result["summary"] = summary
    (args.out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
