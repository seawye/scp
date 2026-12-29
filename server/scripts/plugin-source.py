#!/usr/bin/env python3
"""Print the verified source directory of a bundled plugin."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def source(name):
    pin = json.loads((ROOT / "plugins.lock").read_text())[name]
    repo, rev = pin["repo"], pin["rev"]
    if repo != f"https://github.com/hthoene/soulshale-{name}" or not re.fullmatch("[0-9a-f]{40}", rev):
        sys.exit(f"Invalid source pin for {name}")
    # The Rust build cache prunes files inside target before saving it.
    cache = ROOT / ".plugin-sources"
    path = cache / rev
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
            subprocess.run(["git", "fetch", "-q", "--depth=1", repo, rev], cwd=tmp, check=True)
            subprocess.run(["git", "checkout", "-q", "--detach", rev], cwd=tmp, check=True)
            try:
                Path(tmp).rename(path)
            except OSError:
                if not path.exists():
                    raise
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True)
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--ignored"], cwd=path)
    if head.strip() != rev or dirty:
        sys.exit(f"Unexpected plugin sources in {path}, remove that cache directory")
    return prepare(path, name, repo, rev)


def hashes(folder):
    """All prepared source bytes, including the lockfile; never trust a dirty cache."""
    return {
        p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.name != "HYBRID-PORT.json"
    }


def port_file(relative, data, name):
    """Namespace-only port; retain copyright, licences, authors and upstream URLs."""
    if relative.suffix == ".rs":
        text = data.decode("utf-8")
        return re.sub(r"\bsoulshale_(\w+)\b", r"hybrid_\1", text).encode("utf-8")
    if relative.as_posix() == "plugin.toml":
        return data.replace(b'"soulshale-', b'"hybrid-').replace(b'"soulshale_', b'"hybrid_')
    if relative.as_posix() != "Cargo.toml":
        return data
    text = data.decode("utf-8")
    text = text.replace(f'name = "soulshale-{name}"', f'name = "hybrid-{name}"')
    for old, package, local in [
        ("soulshale-plugin", "hybrid-plugin", "crates/hybrid-plugin"),
        ("soulshale-nbt", "hybrid-nbt", "crates/hybrid-nbt"),
        ("soulshale-protocol", "hybrid-protocol", "crates/hybrid-protocol"),
        ("microbench", "microbench", "tools/microbench"),
    ]:
        dependency = f"{package} = {{ path = {json.dumps(str(ROOT / local))} }}"
        text = re.sub(
            rf'^{re.escape(old)} = \{{ git = "https://github.com/hthoene/soulshale", rev = "[0-9a-f]{{40}}" \}}$',
            lambda _: dependency,
            text,
            flags=re.MULTILINE,
        )
    if 'git = "https://github.com/hthoene/soulshale"' in text:
        sys.exit(f"Unported SDK dependency in {name}: review the pinned source")
    return text.encode("utf-8")


def prepare(upstream, name, repo, rev):
    """Keep the immutable checkout and port a separate copy to this renamed ABI."""
    adapter = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    ports = ROOT / ".plugin-sources/ports"
    ports.mkdir(parents=True, exist_ok=True)
    path = ports / f"{name}-{rev}-{adapter[:16]}"
    stamp = path / "HYBRID-PORT.json"
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=ports) as tmp:
            work = Path(tmp) / "source"
            shutil.copytree(upstream, work, ignore=shutil.ignore_patterns(".git"))
            for p in work.rglob("*"):
                if p.is_file():
                    p.write_bytes(port_file(p.relative_to(work), p.read_bytes(), name))
            # Preserve pinned registry versions while replacing the upstream SDK by
            # this checkout's SDK. The smoke test still compiles with --locked.
            subprocess.run(
                ["cargo", "update", "--workspace", "--manifest-path", str(work / "Cargo.toml")],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            record = {
                "repo": repo,
                "rev": rev,
                "adapter_sha256": adapter,
                "operation": "Namespace-only Rust port to the local Hybrid ABI; licences and authors unchanged",
                "files": hashes(work),
            }
            (work / "HYBRID-PORT.json").write_text(json.dumps(record, indent=2) + "\n")
            try:
                work.rename(path)
            except OSError:
                if not path.exists():
                    raise
    try:
        record = json.loads(stamp.read_text())
    except (OSError, ValueError):
        sys.exit(f"Missing port provenance in {path}, remove that cache directory")
    if (
        record.get("repo") != repo
        or record.get("rev") != rev
        or record.get("adapter_sha256") != adapter
        or record.get("files") != hashes(path)
    ):
        sys.exit(f"Unexpected prepared plugin sources in {path}, remove that cache directory")
    return path


if __name__ == "__main__":
    print(source(sys.argv[1]).as_posix())
