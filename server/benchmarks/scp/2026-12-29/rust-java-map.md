# Rust / Java boundary, inspected 2026-12-29

Source baseline: `seawye/scp` main
`d98df2e0427d3fbdd60762ce2ea0c92349473c4c`.
The performance change is isolated to palette lookup in `hybrid-chunk`;
it does not replace any of the following boundaries.
Unqualified `hybrid-*` source paths below are under `server/crates/`.

## Runtime ownership

| Component | Actual implementation / boundary | Source |
|---|---|---|
| Executable, console, startup, stop, updates | Rust executable. The Java jar launcher is an optional bootstrap, not the server tick implementation. | `server/crates/hybrid/src/main.rs`, `server/tools/jar-launcher/` |
| Server tick, world lifecycle | Rust. Global/server owner and per-world owners; sequential or parallel dimension ticking according to the rule profile. | `hybrid-server`, `hybrid-server-state`, `hybrid-world`; `server/docs/architecture/server-and-config.md` |
| Game mechanics, entities, inventories, block behaviour | Rust, with generated Minecraft data tables. Generated data and Java-exact arithmetic do not mean the tick executes Java. | `hybrid-game`, `hybrid-block`, `hybrid-item`, `hybrid-data`, `hybrid-base` |
| Chunk representation / block access / packet body encoding | Rust paletted containers, sections, heightmaps and light arrays. This stream optimises only an internal palette search, preserving the first matching palette index. | `hybrid-chunk/src/container.rs`, `section.rs`, `packet.rs` |
| Chunk scheduling, generation, lighting and persistence | Rust chunk runtime, compute workers, worldgen and lighting crates, Anvil / own-format codecs and storage. Slot providers may replace implementations. | `hybrid-world/src/chunks/`, `hybrid-worldgen`, `hybrid-light`, `hybrid-storage`; `hybrid-server/src/world_setup/` |
| Minecraft Java Edition protocol | Rust codec and multiversion translation, not Java bytecode. “Java Edition” names the protocol. | `hybrid-protocol`, `hybrid-multiversion` |
| Network I/O | Rust `hybrid-net`, its own Tokio runtime, admission/rate limits and bounded inbound/outbound queues. No Netty or JNI dependency appears in the server Cargo manifests. | `hybrid-net/src/lib.rs`, `conn/`, `outbound.rs`; `server/Cargo.toml` |
| SCP protocol, round/core state, roles, entities, items, facility, communications, admin | Existing Rust crates, composed into the native `scp-bundle` cdylib. They are not Java wrapped in Rust. Gameplay and map integration are separate work streams. | `server/plugins/scp/Cargo.toml`, nine listed workspace members |
| Native plugin discovery and execution | Real native module loading, not a placeholder registry: discover package, parse manifest, validate target/API/data version, open library, resolve ABI entry, call load, register hooks, enable, dispatch, disable. | `hybrid-plugin-host/src/loader.rs`, `entry.rs`, `lib.rs` |
| Plugin FFI | Versioned C ABI (`hybrid-abi`), safe Rust convenience layer (`hybrid-plugin`) and concrete world/server service implementations (`hybrid-plugin-bridge`). Native plugins are trusted machine code, not a sandbox. | `hybrid-abi`, `hybrid-plugin`, `hybrid-plugin-bridge` |
| Plugin events and tasks | Rust host dispatch and owner-aware scheduler. Per-plugin serialisation when required, re-entrancy checks and panic/crash attribution; callbacks must not run under unrelated state locks. | `hybrid-plugin-host/src/lib.rs`, `scheduler.rs`, `context.rs`, `events/` |
| Bukkit / Paper / Spigot compatibility | Optional external Open Bukkit Layer native plugin hosting a JVM and jar plugins. Rust `openbukkit` setup code installs pinned layer/runtime artifacts when relevant. Actual jar code and JVM internals remain Java; this checkout does not contain the layer implementation. | `hybrid-plugin-bridge/src/openbukkit.rs`, `openbukkit.txt`, `java-runtime.txt`, `hosting.rs` |
| JNI / Netty inside that adapter | Not established by this checkout or this measurement. No adapter/jar was installed during these runs. A complete Java-plugin/JNI/Netty compatibility or performance claim requires the pinned external layer and representative jars to be executed. | External `seawye/hybrid-bukkit-layer`; not modified or deleted |
| Vanilla data extraction and parity oracles | Java build/test tooling: data generator, extractor and oracle/agent. Data is extracted to a machine cache; Mojang code/assets are not part of the patch or evidence archive. | `server/tools/extractor/`, `tools/remapper/`, `hybrid-datagen`, `data/vanilla/version.toml` |

At this baseline `openbukkit.txt` pins layer version **0.1.46** and a minimum
Java release of **25**. `java-runtime.txt` holds per-target runtime pins
(including version groups 27.0.1.1+4 and 26.0.2.1+1); do not assume a single
bundled JVM version for every OS/architecture.

## Native lifetime and safety details

`hybrid-plugin-host/src/entry.rs::open` loads a trusted library using the platform
dynamic-library facade. It validates plugin information before `lib.keep()`.
Valid libraries are intentionally **never unloaded**: the host must not leave
callbacks or provider pointers into unmapped code. Disable is a lifecycle
transition, not proof of returning the library's memory to the OS.

The host already has load/enable/disable and real event/scheduler execution.
Replacing it with another Rust plugin system would duplicate an existing
implementation and risk ABI compatibility. This stream adds no ABI entry,
changes no network format and removes no Java compatibility path.

## Memory and threads: what the measurements mean

Rust's native core has no tracing garbage collector, so Java GC frequency is
**not applicable to the measured core-only processes**. This does not imply
that a server hosting Bukkit jars has no JVM GC.

The measured GNU/Linux build uses default features and the system allocator.
The explicit `release-allocator` feature enables jemalloc on Unix x86-64;
musl release builds have their own allocator selection. Do not present these
RSS numbers as Windows or release-allocator measurements.

Thread counts in the runtime CSV/JSON are OS process thread counts, including
network, world, worker, storage and support threads. CPU percent is process
user+system time divided by wall time; 100% means one core. The configured
2-core/2048-MiB budget is a Hybrid tuning input, not an operating-system hard cap
or an emulation of lapp's Athlon/Windows machine.

## Coverage limits / remaining integrated measurements

- Runs measure the isolated native core and its chunk pipeline, without SCP
  plugins, Java plugins, a rendered client or a resource pack.
- Facility installation/load time cannot be inferred from terrain generation.
  The old SCP map has a known unloaded-chunk failure, and the new map is being
  built in another stream. Measure the merged map separately.
- Allocation counts/bytes, lock wait times, queue depths and async-task lifetimes
  were not quantitatively profiled here. RSS is not an allocation counter.
- No Java adapter, JVM GC, JNI latency, Netty behaviour, Java jar compatibility,
  Windows 10/11 run, real graphical client, launcher startup or resource-pack
  load was measured by this stream.
- Short load windows are not leak detection or the required multi-hour soak.
  The existing red parity CI is not declared fixed by this performance patch.
