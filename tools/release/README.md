# Release engineering

All commands run from the repository root. Python 3.11+ and its standard library
are sufficient for packaging and archive verification. Rust builds/tests belong
on GitHub runners, not the owner's 3.4 GB RAM machine.

## Active workflows

- `ci.yml`: original server CI through a reusable root workflow, independent
  formatting, client/launcher builds and tests.
- `release-tools.yml`: lightweight packaging unit tests, lint and types.
- `server-ci.yml`: the original full Hybrid test matrix rehomed for `server/`,
  including parity shards, goldens, doctests, lint and native SCP tests.
- `release.yml`: component builds, original map/pack generation, packaging,
  independent archive verification, real acceptance, then tag-only publication.

The nested legacy workflows are inert in this monorepo. They are not invoked to
publish `latest-build`, and no dependency points at the absent
`seawye/scp` `bukkit-layer-v0.1.43` release. The GNU Linux binary loads native SCP
plugins directly; this distribution does not include a Bukkit bridge.

## Staging contract

`stage.py` takes native build directories and copies required original support
files and runtime libraries. Inputs to `release.py build`:

```text
inputs/
  client-windows/       scp-launcher.exe, scp-client.exe, scp-prepare.exe,
                        research-lock.json, prepare-client.ps1,
                        original Java exporters and preparer source hash inputs
  server-windows/       hybrid.exe, start-server.bat, configuration, licences, docs
  server-linux/         hybrid (GNU), start-server.sh, configuration, licences, docs
  plugins-windows/      plugins/scp-bundle/{plugin.toml,config.toml,scp_bundle.dll}
  plugins-linux/        plugins/scp-bundle/{plugin.toml,config.toml,libscp_bundle.so}
  map/                 SCP-Foundation-Map.zip
  pack/                SCP-Resource-Pack.zip, SCP-Resource-Pack.json
```

Map ZIP: a ready world folder (`scp_facility/`) with `level.dat` and region files, plus a single root
`*manifest*.json` whose `files` table contains SHA-256 for every world file
(either `path -> sha256`, `path -> {sha256,...}`, or `[{path,sha256,...}]`).
The manifest's `world` names that folder, and `layout` names the room/door/lift
geometry metadata. The complete bundle retains these names.
Resource-pack metadata: `{version,file,size,sha256}`; `file` is exactly
`SCP-Resource-Pack.zip`. No Mojang files enter these inputs.

```sh
python tools/release/release.py build --inputs inputs --output dist \
  --version v1.0.0 --commit "$(git rev-parse HEAD)"
python tools/release/release.py verify --output dist
python -m unittest discover -s tools/release -p 'test_*.py' -v
```

Optional development checks: install `tools/release/requirements-ci.txt`, run
`ruff check --select F tools/release`, and
`mypy --follow-imports=silent tools/release/release.py tools/release/stage.py tools/release/rehome_server_ci.py`.
The active workflow also runs actionlint with shellcheck.

The output directory must be empty. Packaging is deterministic for identical
inputs/version/SHA (stable member ordering, timestamps and permissions).
SCP-Client.json lists verified portable runtime/preparation files for the
launcher's managed install; it excludes the launcher itself.

## What static verification proves

Every final archive is extracted into a new temporary directory outside the
checkout. Checks cover the exact asset set, checksums, manifests, PE/ELF x64
inputs, original pack structure, map data presence, JSON/TOML syntax, private
paths, links, traversal, duplicate/case-colliding paths and basic size bounds.
Synthetic fixtures test failure cases; they are never shipped as game artifacts.
Static verification does **not** assert that a world is playable or an executable
starts. It prints `runtime: not run by static verifier`.

## Stable publication

Tag `vX.Y.Z` triggers builds; it does not bypass tests. The publish job has explicit
dependencies on CI, all component builds, packaging and unpacked acceptance.
`tools/acceptance/run.py` receives the downloaded archives and writes evidence
even on failure. Missing runtime scenarios are failures, not skipped successes.
Real Windows 10/account-specific evidence cannot be inferred from hosted
Windows Server runners. See the acceptance tool's own documentation for its
scenario/evidence contract; supply those checks before a stable release.
After the operator has read and accepted the Minecraft EULA, they may set the
repository Actions variable `SCP_ACCEPT_EULA=true` to permit acceptance starts.
Absent consent is not silently turned into acceptance.
Local SCP profiles and the player's own official installed game are the entry
path. There is no Microsoft application-ID input and no Minecraft download path
in this launcher distribution.
The core keeps online mode; the complete bundle intentionally switches to
offline mode bound to 127.0.0.1. Public nickname-only administration is unsafe.

No stable release is created from `main` pushes, manual candidate builds, failing
jobs, or partial component builds. No release tag is moved and no existing asset
is overwritten by this workflow. Candidate archives remain Actions artifacts
when acceptance fails. Review `RELEASE_NOTES.md` before a real tag.

To test the complete pipeline before changing `main`, push the integrated source
to a fresh `candidate/<name>` branch. This runs all build/acceptance jobs but never
publishes. A `v1.0.0-rc.N` tag may publish a clearly labelled test-only prerelease
after compilation, unit checks and static archive verification. Its notes state
that runtime/Windows 10 acceptance is not certified; it is never marked latest.
Stable `v1.0.0` still depends on all mandatory runtime gates. A prerelease is a way
to obtain files for testing, not a claim that the project meets completion criteria.
