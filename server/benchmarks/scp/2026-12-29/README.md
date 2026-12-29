# SCP native-core benchmark record — 2026-12-29

Base `d98df2e0427d3fbdd60762ce2ea0c92349473c4c`; implementation
`5b30ecf94555bf709e24feed3183aaea33bd29bc`.
These are **isolated Linux worker results, not Actions or Windows results**.

## Measured optimisation

The original `hybrid-chunk` indirect8 write benchmark identified the large
palette search. Statically sized 16-entry array chunks now separate the search
loop from its scalar tail, preserving first-match behaviour and palette order.
No dependencies, allocations, unsafe code, network or ABI changes were added.

| Existing workload, µs / iteration | Before | After | Change |
|---|---:|---:|---:|
| section/set_4096/indirect8 | 68.0885 | 31.6305 | **−53.545%** |
| section/set_4096/indirect4 | 24.436 | 24.582 | +0.597% |
| section/set_4096/direct | 27.009 | 25.3355 | −6.196% |
| chunk/set_block_4096 | 101.248 | 102.358 | +1.096% |
| packet/encode_chunk_with_light | 1.031 | 1.0425 | +1.115% |

Six rounds per side, AB/BA alternating, 100 calibrated samples per benchmark;
values are medians of round medians. Indirect8 round ranges were
67.85–68.83 µs before and 31.59–31.666 µs after. Callgrind 400-minus-200
iteration totals gave 1,523,634.95 → 725,520.95 instructions per iteration
(−52.382%, including identical batched cloning).

## Core runtime: no end-to-end improvement established

Median of three alternating runs per side:

| Metric | Before | After |
|---|---:|---:|
| Fresh seeded-world start, cached assets | 0.439942 s | 0.445822 s |
| Saved-world restart | 0.329894 s | 0.327884 s |
| Fresh idle RSS, sample-window median | 66.85 MiB | 66.71 MiB |
| Four still clients, RSS window median | 153.23 MiB | 155.08 MiB |
| Four still clients, CPU (100%=one core) | 4.33% | 4.20% |
| OS threads, idle / connected max | 20 / 21 | 20 / 21 |
| TPS at end, every run | 20.00 | 20.00 |
| Generate 81 full chunks, wall time | 2653 ms | 2703 ms |
| Generate 81 full chunks, process CPU | 714 ms | 712 ms |
| Disk-load 81 full chunks, wall time | 201 ms | 201 ms |
| Disk-load 81 full chunks, process CPU | 23 ms | 24 ms |

All six bot runs reached four online, zero failed joins/disconnects, 468
cumulative received chunks. Twelve server processes exited 0 and saved all
dimensions. All six chunk runs hashed the same 49 inner chunks:
`3d494e4a75703911`; this is not a full parity proof.

## Setup / files

- Debian 12 GNU x86-64, AMD EPYC 9654, about 7.8 GiB visible RAM, Rust 1.99.0,
  `release-fast`, default features/system allocator, locked dependencies.
  Worker requested 4 CPUs but Rust/affinity exposed 20 (`nproc`=4); see
  `environment.json`, rather than assuming a hard 4-CPU cap.
- Server: balanced, seed 12345, no plugins, loopback-only offline test,
  view/simulation 4, configured 2-core/2048-MiB Hybrid budget, not OS limits.
  New process/fresh world with prewarmed Vanilla and OS caches is **not**
  disk-cache-cold startup or a download-time measurement.
- Wait 3 s after ready, sample idle 15 s, join four `loadbot` clients, wait
  10 s, sample still-client load 15 s, stop/save/restart and sample idle 15 s.
  CPU/RSS/thread sampling interval: 250 ms. The configured budget does not
  emulate lapp's Athlon/Windows PC.
- Existing `chunk_bench`: radius 4, 2 threads, seed 12345, 50 ms tick,
  `--vanilla-order --load --hash`. Small tick-paced jobs are not peak throughput.
- `micro.json`: all original microbenchmarks, twelve round outputs parsed
  without rounding away small regressions, and binary SHA-256s.
- `summary.json`: all runtime/chunk round values and instruction totals.
- `rust-java-map.md`: source-grounded implementation and compatibility map.
- `measure_*.py`, `run-measurements.sh`, `summarize.sh`: exact-run drivers.
  Adjust the recorded worker paths/benchmark filename on another machine.
  Full raw logs/profiles and CPU samples are retained in the coordinator's
  `evidence/perf/`, not copied as generated data into the source tree.

## Checks and limits

Base `cargo test --locked --profile release-fast -p hybrid-chunk`: 20 passed.
Head: 21 passed; zero ignored/failed. Exhaustive first-match equivalence covers
lengths 0–256, all tail sizes, absent values and duplicates. Workspace Rust
format and changed-crate all-target clippy (`-D warnings`) passed on the worker.
Both server and real chunk-pipeline example builds passed.

**Not established:** a TPS improvement, memory improvement, full-workspace or
quick-parity pass, Java jar/JVM/JNI/Netty interoperability or GC, facility/SCP
plugin runtime and load time, allocation/lock/queue/task counts, moving-player
or multi-hour soak, Windows, graphical client, launcher or pack performance.
The existing red parity CI is not declared fixed by this optimisation.
