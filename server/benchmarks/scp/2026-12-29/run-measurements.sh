#!/usr/bin/env bash
# Run on an isolated Linux worker from the repository root, after building the base server.
set -euo pipefail
. /root/.cargo/env
repo="$PWD"
evidence=/tmp/perf-evidence
binaries=/tmp/perf-binaries
cp server/target/release-fast/deps/chunk-9c8d16d82da43a4a "$binaries/chunk-head"
cp server/crates/hybrid-chunk/src/container.rs /tmp/container-head.rs
trap 'cp /tmp/container-head.rs "$repo/server/crates/hybrid-chunk/src/container.rs"' EXIT
git show d98df2e:server/crates/hybrid-chunk/src/container.rs > server/crates/hybrid-chunk/src/container.rs
(
  cd server
  cargo build --locked --profile release-fast -p hybrid-server --example chunk_bench
) > "$evidence/build-chunks-base.log" 2>&1
cp server/target/release-fast/examples/chunk_bench "$binaries/chunks-base"
cp /tmp/container-head.rs server/crates/hybrid-chunk/src/container.rs
(
  cd server
  cargo build --locked --profile release-fast --bin hybrid
  cargo build --locked --profile release-fast -p hybrid-server --example chunk_bench
  cargo fmt --all --check
  cargo clippy --locked --profile release-fast -p hybrid-chunk --all-targets -- -D warnings
) > "$evidence/build-head-and-checks.log" 2>&1
cp server/target/release-fast/hybrid "$binaries/hybrid-head"
cp server/target/release-fast/examples/chunk_bench "$binaries/chunks-head"
python3 /tmp/measure_micro.py --before "$binaries/chunk-base" --after "$binaries/chunk-head" \
  --out "$evidence/micro" > "$evidence/micro-summary.log"
for side in base head; do
  for n in 200 400; do
    MICROBENCH_SMOKE_ITERS=$n valgrind --tool=callgrind \
      --callgrind-out-file="$evidence/palette-$side-$n.callgrind" \
      "$binaries/chunk-$side" section/set_4096/indirect8 \
      > "$evidence/palette-$side-$n-profile.log" 2>&1
  done
done
for round in 1 2 3; do
  order="base head"
  if [ "$round" = 2 ]; then order="head base"; fi
  for side in $order; do
    "$binaries/chunks-$side" --radius 4 --threads 2 --seed 12345 --tick-ms 50 \
      --vanilla-order --load --hash --dir "/tmp/perf-chunks-$round-$side" \
      > "$evidence/chunks-$round-$side.jsonl" \
      2> "$evidence/chunks-$round-$side-stderr.log"
  done
done
for round in 1 2 3; do
  order="base head"
  if [ "$round" = 2 ]; then order="head base"; fi
  for side in $order; do
    python3 /tmp/measure_server.py --binary "$binaries/hybrid-$side" \
      --loadbot server/target/release-fast/loadbot \
      --vanilla-cache /tmp/perf-smoke/cache/vanilla \
      --rounds 1 --seconds 15 --players 4 \
      --out "$evidence/server-$round-$side" > "$evidence/server-$round-$side-summary.log"
  done
done
echo "All measurement workloads finished."
