# Acceptance tests of release archives

These are **fail-closed** checks for release gates **2–10**. They never build the
game, never run Cargo tests as a substitute for distribution testing, and never
interpret an absent runtime driver as a skip/pass.

## Run from the release workflow

Use Python **3.11+ on a Windows x64 runner**. Download the final release assets
into a single directory, including `SHA256SUMS` and `SCP-Resource-Pack.json`.
Do not point `--archives` at a source checkout or a build output directory.

```powershell
python tools/acceptance/run.py --archives downloaded-assets --output acceptance-evidence --accept-eula --scenarios runtime-scenarios.json --baseline baseline-load.json
```

Only use `--accept-eula` after accepting the [Minecraft EULA](https://aka.ms/MinecraftEULA).
This option starts disposable local servers; it does not change a production server.

Exit codes:

* **0**: every configured mandatory case in gates 2–10 passed.
* **1**: at least one gate failed, was not run, lacks a driver, or lacks an archive.
* **2**: invocation/output-directory setup failed.

Always upload the entire output directory, including `results.json`, `junit.xml`
and per-case logs, even when the command fails. Never use `continue-on-error`,
`|| true`, a subset of the cases, or a fixture report to approve a stable release.
Do not reuse a nonempty output directory.

The runner safely extracts verified archives into **new system temporary
directories outside the checkout**. Every runtime scenario gets its own clean
copy of those installations. Disposable installations are removed afterward;
logs, report hashes and measurements stay in the output directory. Executable
paths and working directories contain spaces deliberately.

**A zero exit is not stable-release approval.** Gate 1 (clean build, unit tests,
format and lint) and gate 11 (the local SCP-profile path on a real Windows 10 PC)
must be independently satisfied. GitHub's Windows Server runner is not a real
Windows 10 test. Per lapp's local-profile contract, Microsoft/owner UI, CLI,
MCP and strings leave the launcher entirely. **No launcher path downloads
Minecraft files**, even for a former owner profile. Find/select an official
local installation and verify its published hashes; missing files must produce
instructions to install/start that version in the official launcher. Downloads,
updates and repair of our own client/pack/config remain hash-checked. No
credentials or private key material belong in configuration, archives, reports,
exports, command lines or logs.

## What is implemented directly

| Gate | Direct executable checks | Additional required runtime cases |
| --- | --- | --- |
| 2 | Driver execution, exact assertion coverage, fresh nonce, asset binding and evidence validation | Full protocol parity; malformed/unauthorised packet rejection against actual binaries |
| 3 | All six required archives; optional Linux core; complete SHA256SUMS coverage; safe ZIP/TAR extraction; file inventories; PE/ELF architecture; plugin folder; map manifests; resource-pack manifests; embedded component identity; version/build-commit consistency; local-path/private-file/Mojang distribution denylist | Launcher start script; on Windows the two server scripts are executed directly |
| 4 | On Windows: execute Complete Bundle start script, TCP Minecraft status, SCP plugin enabled, force-load and write a gold block, clean save/stop, restart, query the persisted block, check unrelated user file, clean stop, reject error logs | None for the defined lifecycle test |
| 5 | Ready-world file hashes, map size/level/layout checks as part of archive inspection | Fresh/existing/reinstall preservation; actual door traversal and lift passengers |
| 6 | Runtime assertion/evidence enforcement | Existing SCP health, warhead permissions, cards and items; stolen nickname, wrong admin key, replayed/expired challenge, wrong address; valid per-connection grant and old-client compatibility |
| 7 | Runtime assertion/evidence enforcement | Actual client start/join/disconnect/rejoin and **visible** resource pack |
| 8 | Invoke real packaged launcher `--scp-verify-bundle` and `--scp-verify-pack`, corrupt pack, require both commands to reject it, restore, require acceptance | Versioned, atomic, multi-profile local storage/import/rename/settings/history/OS key storage; no Minecraft download or Microsoft/owner surface anywhere; our downloads/launch/cancel/network/interrupted-update/repair |
| 9 | Runtime assertion/evidence enforcement | Local SCP profile → our client install → official local resources → launch → Complete Bundle → visible pack → active round → local history |
| 10 | Real `headless_load.py` driver; independent two-hour duration validation; >=10 Play-state connections; continuous samples; post-warmup memory trend; same-machine baseline regression limits | Prepared licensed client resources and actual baseline required |

The distribution denylist catches well-known bundled Mojang binaries, asset
caches and renamed JARs containing Mojang classes. It is **not** a copyright
provenance detector for arbitrary binary data. Preserve licence notices and
review asset provenance independently.

No final archives existed when this harness was introduced. Its deterministic
fixtures prove the checks accept/reject their inputs; **they are not runtime
evidence for the game**. Missing runtime scenarios intentionally prevent a
stable release until real drivers and finished archives are available.

## Runtime scenario contract

The workflow, **not an untrusted archive**, supplies a JSON object keyed by the
case names in `scenarios.py:CASES`. Each value contains:

* `argv`: a nonempty array of executable/argument strings; no shell expansion.
* `timeout_s`: positive deadline, default 300, maximum 10800.

Placeholders in argv:

* `{client}`, `{core}`, `{plugins}`, `{map}`, `{pack}`, `{complete}`: clean,
  unpacked installation directories.
* `{linux}`: present only when the optional Linux core passed validation.
* `{output}`: new persistent output directory for this case.
* `{report}`, `{nonce}`, `{case}`: exact report path, unique run nonce and case ID.

The process starts **inside its extracted subject installation**, with stdin
closed. Source/import overrides (`PYTHONPATH`, Cargo target wrappers, LD_PRELOAD)
are removed. The process tree is terminated after completion or timeout. A
driver may be external test code, but must execute/query the binaries in these
directories, not a source-tree build or a previously installed executable.
Do not use a command which merely writes a successful report.

The driver receives:

* `SCP_ACCEPTANCE_CASE`, `SCP_ACCEPTANCE_NONCE`, `SCP_ACCEPTANCE_REPORT`.
* `SCP_ACCEPTANCE_ARCHIVES`: JSON mapping final asset filenames to their SHA256.
* `SCP_ACCEPTANCE_ROOTS`: JSON mapping archive keys/output to absolute directories.

Exit nonzero on any failed observation. On success write the report:

```json
{
  "schema_version": 1,
  "case": "the exact SCP_ACCEPTANCE_CASE",
  "nonce": "the exact SCP_ACCEPTANCE_NONCE",
  "archive_sha256": {"the exact asset mapping": "from SCP_ACCEPTANCE_ARCHIVES"},
  "assertions": {"every required assertion for this case": true},
  "evidence": ["observations.log"]
}
```

The runner checks **every** assertion named for that case, requires literal JSON
`true` (not `1` or `"true"`), rejects missing/extra assertions, rejects a stale
nonce/wrong asset set, and requires nonempty regular evidence files inside the
case output. It hashes those files into `results.json`. The report is a driver
interface, not an alternative to implementing a real driver. A driver must not
assert `pack_visible` from a headless mount log, add a licence bypass, enable a
Mojang downloader for a local profile, or require Microsoft sign-in.
`security.nickname_admin` must
exercise a second untrusted client using a privileged nickname; trusting its
deterministic offline UUID is not identity verification.

The nickname-admin test uses the **shipped default**, without opting into legacy
offline operator privileges, and must also prove the console retains control.
`security.offline_operators_opt_in` runs a separate clean installation, explicitly
enables the legacy operator setting, verifies its startup security warning and
the documented legacy behaviour, and never changes the shipped default.

Admin-proof cases verify the **functional acceptance/rejection contract** of
the established signature implementation, not cryptographic hardness. Use the
maintained implementation already used by the product: listed key and valid
domain/nonce/UUID/address context grant rights for that connection only; a stolen
nickname, wrong/unlisted key, reused nonce, expired nonce or unconfigured address
must not. Negative/absent responses keep a normal player connected. Old clients
must still join. Never export private keys or put them in argv to drive a test.
Offline transport is not encrypted: these tests do not claim protection against
active traffic modification.

On Windows, built-in core/Complete script checks replace `scripts.core` and
`scripts.complete`. On non-Windows these mandatory Windows cases remain
unsatisfied; the optional Linux lifecycle is additive, never a substitute.

## Real headless soak driver

Install the one optional dependency:

```powershell
python -m pip install -r tools/acceptance/requirements-load.txt
```

`load.two_hours` defaults to the included `headless_load.py` driver with a
10800-second deadline. `--accept-eula` is forwarded explicitly to this driver.
An alternative trusted driver can be configured with `timeout_s` **>=7300**.
The harness provides all paths through environment variables.

The driver starts the **packaged** server script bound to loopback, with
offline identities enabled **only as a transient environment override for this
disposable test server**. It launches ten actual packaged headless clients,
waits for ten online players, requires all client/server processes to stay
alive, records CPU/RSS and player counts every 20 seconds for at least 7200
seconds, and exercises newly forced chunks. It measures observed
execute-if-loaded latency, which includes the tick: this is not labelled MSPT
or pure disk I/O. The driver requires the pack mount log from all ten clients.
It does not claim visual rendering or Microsoft account authentication.

Do not redistribute Mojang resources to make CI green. The driver invokes the
**packaged** `scp-prepare.exe --prepare --complete --root CLIENT --output
CLIENT/resources`, then `--check`, in the disposable installation. Supply its
documented inputs as environment variables: `HORIZON_MINECRAFT_DIR` (the
user-owned official launcher folder with the pinned game installed) and
`JAVA_HOME` (JDK25, including `javac`). The packaged preparer must honor the same
official-local-inputs/no-download contract; its lock file validates inputs and no
unverified game files are executed. Preparation logs are included in evidence.
Without legally available inputs, preparation/clients fail and the gate fails.
Allow up to 10800 seconds for the scenario, including preparation and shutdown.

### Baseline JSON

Capture the same driver's output on the pre-change **packaged baseline** using
the same machine/configuration. Pass an object with its `machine` and `metrics`
fields to `--baseline`; `machine` must match exactly.

Metrics: `startup_s`, `peak_rss_bytes`, `mean_cpu_percent`,
`chunk_load_p95_ms`; all baseline values must be finite and positive. A >10%
regression in any metric fails. After the first ten minutes, RSS growth must
remain <=0.5 MiB/min by linear fit and its endpoint increase must not exceed
both 10% and 32 MiB. Samples must cover the actual two-hour run, never have a
gap >30.5 seconds, and always show at least ten connected Play-state bots.
A short CI smoke run cannot satisfy this gate.

## Harness regression tests

No Rust build or runtime archive is needed:

```powershell
python -m unittest discover -s tools/acceptance -p "test_*.py" -v
python -m compileall -q tools/acceptance
```

Fixtures cover archive traversal/link/alias/collision/expansion, checksums,
inventory corruption, architecture, path and Mojang denylists, runtime
subprocesses, stale/missing/false reports, evidence paths, status TCP framing,
duration/bots/sample gaps/leaks/baseline regressions, and absent archives.
Fixture logs are explicitly not game acceptance evidence.
