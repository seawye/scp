#!/usr/bin/env python3
"""Build and independently verify SCP release archives. Python 3.11+, no packages."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
import tarfile
import tempfile
import tomllib
import zipfile

NAMES = (
    "SCP-Launcher-Client-Windows-x64.zip",
    "SCP-Server-Core-Windows-x64.zip",
    "SCP-Server-Core-Linux-x64.tar.gz",
    "SCP-Server-Plugins.zip",
    "SCP-Foundation-Map.zip",
    "SCP-Resource-Pack.zip",
    "SCP-Complete-Server-Windows-x64.zip",
)
MANIFEST = "release-manifest.json"
MAX_UNPACKED = 8 * 1024**3
FORBIDDEN_PARTS = {".git", ".env", ".ssh", "target", "node_modules", "__pycache__"}
LOCAL_PATH = re.compile(r"(?:[A-Za-z]:[\\/](?:Users|workspace)[\\/]|/workspace/|/home/runner/|/work/repos/)")


class InvalidRelease(ValueError):
    """A missing, corrupt or unsafe release input."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise InvalidRelease(message)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def safe_name(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    require(bool(name) and not path.is_absolute() and "\\" not in name
            and all(p not in {"", ".", ".."} and ":" not in p for p in name.split("/")),
            f"Unsafe archive member: {name!r}")
    require(not any(p in FORBIDDEN_PARTS for p in path.parts), f"Private/build path: {name}")
    require(not any(p.endswith(".") or p.endswith(" ") for p in path.parts),
            f"Nonportable filename: {name}")
    return path


def extract(archive: Path, destination: Path) -> None:
    """No symlinks, duplicate/case-colliding names, traversal, devices or unbounded output."""
    destination.mkdir(parents=True, exist_ok=False)
    seen: set[str] = set()
    size = 0

    def target(name: str, length: int) -> Path:
        nonlocal size
        rel = safe_name(name.rstrip("/"))
        key = rel.as_posix().casefold()
        require(key not in seen, f"Duplicate archive member: {name}")
        seen.add(key)
        size += length
        require(size <= MAX_UNPACKED, f"Archive exceeds unpacked limit: {archive}")
        return destination.joinpath(*rel.parts)

    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as source:
            for entry in source.infolist():
                out = target(entry.filename, entry.file_size)
                mode = entry.external_attr >> 16
                require(not stat.S_ISLNK(mode), f"Symlink: {entry.filename}")
                if entry.is_dir():
                    out.mkdir(parents=True, exist_ok=True)
                    continue
                require(not stat.S_IFMT(mode) or stat.S_ISREG(mode), f"Special file: {entry.filename}")
                out.parent.mkdir(parents=True, exist_ok=True)
                with source.open(entry) as data, out.open("xb") as stream:
                    shutil.copyfileobj(data, stream)
                out.chmod(0o755 if mode & 0o111 else 0o644)
    else:
        with tarfile.open(archive, "r:gz") as tar_source:
            for tar_entry in tar_source:
                out = target(tar_entry.name, tar_entry.size)
                require(tar_entry.isfile() or tar_entry.isdir(), f"Nonregular tar member: {tar_entry.name}")
                if tar_entry.isdir():
                    out.mkdir(parents=True, exist_ok=True)
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                tar_data = tar_source.extractfile(tar_entry)
                if tar_data is None:
                    raise InvalidRelease(f"Unreadable tar member: {tar_entry.name}")
                with tar_data, out.open("xb") as stream:
                    shutil.copyfileobj(tar_data, stream)
                out.chmod(0o755 if tar_entry.mode & 0o111 else 0o644)


def files(root: Path) -> dict[str, Path]:
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), f"Symlink in input: {path}")
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            safe_name(rel)
            result[rel] = path
    require(bool(result), f"Empty directory: {root}")
    return result


def audit(root: Path, original_pack: bool = False) -> None:
    for name, path in files(root).items():
        # Prepared Mojang resources are private. Original exporter Java sources are allowed.
        require((original_pack or "assets/minecraft/" not in name) and "data/minecraft/" not in name
                and path.suffix.lower() not in {".jar", ".pem", ".key"}
                and path.name not in {"horizon-data.bin", "horizon-resources.json", "session.json"},
                f"Nonredistributable or secret input: {name}")
        if path.suffix.lower() in {".json", ".toml", ".properties", ".ps1", ".bat", ".sh", ".md", ".txt"}:
            text = path.read_text(encoding="utf-8-sig")
            require(not LOCAL_PATH.search(text.replace("\\\\", "\\")), f"Developer-local path in {name}")
            if path.suffix == ".json":
                json.loads(text)
            if path.suffix == ".toml":
                tomllib.loads(text)


def binary(path: Path, system: str) -> None:
    require(path.is_file(), f"Missing binary: {path}")
    with path.open("rb") as stream:
        head = stream.read(64)
        if system == "windows":
            require(len(head) >= 64 and head[:2] == b"MZ", f"Not a PE binary: {path}")
            stream.seek(struct.unpack_from("<I", head, 60)[0])
            require(stream.read(6) == b"PE\0\0\x64\x86", f"Not Windows x64: {path}")
        else:
            require(len(head) >= 20 and head[:6] == b"\x7fELF\x02\x01"
                    and struct.unpack_from("<H", head, 18)[0] == 62,
                    f"Not Linux x64 ELF: {path}")


def check_pack(archive: Path, metadata: Path) -> None:
    meta = json.loads(metadata.read_text(encoding="utf-8"))
    require(bool(meta.get("version")) and meta.get("file") == "SCP-Resource-Pack.zip"
            and meta.get("size") == archive.stat().st_size and meta.get("sha256") == sha256(archive),
            "Resource pack metadata does not match its bytes")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "pack"
        extract(archive, root)
        # Original replacement textures intentionally use Minecraft's namespace.
        # This exception applies only to the separately authored resource pack.
        audit(root, original_pack=True)
        require((root / "pack.mcmeta").is_file() and (root / "pack.png").is_file(),
                "Resource pack needs pack.mcmeta and pack.png at archive root")
        meta = json.loads((root / "pack.mcmeta").read_text())
        require("pack" in meta, "Invalid pack.mcmeta")
        require(any((root / "assets/scp").rglob("*")), "Resource pack has no original SCP assets")


def check_map(root: Path) -> dict:
    manifests = [p for p in root.glob("*manifest*.json") if p.name != MANIFEST]
    require(len(manifests) == 1, "Map needs exactly one root *manifest*.json")
    meta = json.loads(manifests[0].read_text())
    entries = meta.get("files")
    if isinstance(entries, list):
        entries = {entry.get("path"): entry for entry in entries}
    require(isinstance(entries, dict) and bool(entries), "Map manifest needs a nonempty files table")
    actual = files(root)
    for name, expected in entries.items():
        safe_name(name)
        if isinstance(expected, dict):
            if "size" in expected:
                require(name in actual and actual[name].stat().st_size == expected["size"],
                        f"Map size mismatch: {name}")
            expected = expected.get("sha256")
        require(name in actual and sha256(actual[name]) == expected, f"Map checksum mismatch: {name}")
    # README/LICENSE may sit outside the world's integrity table, but not world data.
    world_name = meta.get("world", "world")
    require(len(safe_name(world_name).parts) == 1, "Map world must be a single relative folder")
    world = root / world_name
    require((world / "level.dat").is_file(), "Map has no ready world level.dat")
    require(any(p.is_file() for p in world.rglob("*.mca")), "Map has no region data")
    for path in world.rglob("*"):
        if path.is_file():
            require(path.relative_to(root).as_posix() in entries, f"Untracked map file: {path.name}")
    return meta


def manifest(root: Path, component: str, version: str, commit: str) -> None:
    audit(root)
    write_json(root / MANIFEST, {
        "schema": 1, "component": component, "version": version, "commit": commit,
        "files": {name: {"sha256": sha256(path), "size": path.stat().st_size}
                  for name, path in files(root).items() if name != MANIFEST},
    })


def check_manifest(root: Path) -> dict:
    metadata = json.loads((root / MANIFEST).read_text())
    actual = files(root)
    expected = metadata["files"]
    require(set(actual) == set(expected) | {MANIFEST}, "Archive file set differs from manifest")
    for name, info in expected.items():
        require(info["size"] == actual[name].stat().st_size
                and info["sha256"] == sha256(actual[name]), f"Checksum mismatch: {name}")
    return metadata


def pack(root: Path, out: Path) -> None:
    """Stable member order, modes and timestamps, independent of source mtimes."""
    if out.name.endswith(".zip"):
        with zipfile.ZipFile(out, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, path in files(root).items():
                entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                mode = 0o755 if path.suffix == ".sh" or path.name == "hybrid" else 0o644
                entry.external_attr = (stat.S_IFREG | mode) << 16
                archive.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED,
                                 compresslevel=9)
    else:
        with out.open("xb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", filename="", mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as archive:
                for name, path in files(root).items():
                    tar_entry = tarfile.TarInfo(name)
                    tar_entry.size = path.stat().st_size
                    tar_entry.mode = 0o755 if path.name == "hybrid" or path.suffix == ".sh" else 0o644
                    with path.open("rb") as data:
                        archive.addfile(tar_entry, data)


def copy_tree(source: Path, destination: Path) -> None:
    files(source)  # Reject missing trees and symlinks before following them.
    shutil.copytree(source, destination, dirs_exist_ok=True)


def merge_tree(source: Path, destination: Path) -> None:
    for name, path in files(source).items():
        out = destination / name
        require(not out.exists() or (out.is_file() and sha256(out) == sha256(path)),
                f"Conflicting component files: {name}")
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, out)


def check_layout(root: Path, component: str) -> None:
    required = []
    if component in {NAMES[1], NAMES[2], NAMES[-1]}:
        linux = component == NAMES[2]
        binary(root / ("hybrid" if linux else "hybrid.exe"), "linux" if linux else "windows")
        required += ["server.properties", "hybrid.toml", "start-server.sh" if linux else "start-server.bat"]
    if component in {NAMES[3], NAMES[-1]}:
        required += ["plugins/scp-bundle/plugin.toml", "plugins/scp-bundle/config.toml",
                     "plugins/scp-bundle/admins.toml"]
        binary(root / "plugins/scp-bundle/scp_bundle.dll", "windows")
        binary(root / "plugins/scp-bundle/libscp_bundle.so", "linux")
        admin_config = root / "plugins/scp-bundle/admins.toml"
        require(admin_config.is_file(), "Missing fail-closed admin policy")
        policy = tomllib.loads(admin_config.read_text())
        require(policy.get("admins") == [] and policy.get("public_addresses") == [],
                "Public release must ship an empty admin policy, never real or fixture keys")
        require(not (root / "ops.json").exists(), "Never ship operator credentials")
    if component == NAMES[0]:
        for name in ("scp-client.exe", "scp-launcher.exe", "scp-prepare.exe", "horizon-ctl.exe"):
            binary(root / name, "windows")
        required += ["SCP-Client.json", "research-lock.json", "prepare-client.ps1", "start-client.bat"]
        meta = json.loads((root / "SCP-Client.json").read_text())
        for entry in meta["files"]:
            path = root.joinpath(*safe_name(entry["path"]).parts)
            require(path.is_file() and path.stat().st_size == entry["size"]
                    and sha256(path) == entry["sha256"], f"Portable client checksum: {entry['path']}")
    if component in {NAMES[0], NAMES[-1]}:
        check_pack(root / "resources/scp-pack/SCP-Resource-Pack.zip",
                   root / "resources/scp-pack/SCP-Resource-Pack.json")
    if component == NAMES[-1]:
        map_meta = check_map(root)
        properties = (root / "server.properties").read_text()
        require(re.search(r"(?m)^level-name=" + re.escape(map_meta.get("world", "world")) + r"$",
                          properties) is not None, "Complete server must start in its packaged map")
    for name in required:
        require((root / name).is_file(), f"Missing {component} runtime file: {name}")


def build(inputs: Path, output: Path, version: str, commit: str) -> None:
    require(bool(re.fullmatch(r"v?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", version)), "Invalid release version")
    require(bool(re.fullmatch(r"[0-9a-f]{40}", commit)), "Supply the full source commit")
    output.mkdir(parents=True, exist_ok=True)
    require(not any(output.iterdir()), "Output must be empty; old assets must not enter a release")
    pack_zip = inputs / "pack/SCP-Resource-Pack.zip"
    pack_json = inputs / "pack/SCP-Resource-Pack.json"
    check_pack(pack_zip, pack_json)
    with tempfile.TemporaryDirectory(prefix="scp-package-") as temporary:
        work = Path(temporary)
        map_root = work / "map"
        extract(inputs / "map/SCP-Foundation-Map.zip", map_root)
        audit(map_root)
        map_meta = check_map(map_root)
        roots = {}
        for system, suffix in (("windows", "Windows-x64.zip"), ("linux", "Linux-x64.tar.gz")):
            core = work / f"core-{system}"
            copy_tree(inputs / f"server-{system}", core)
            binary(core / ("hybrid.exe" if system == "windows" else "hybrid"), system)
            roots[f"SCP-Server-Core-{suffix}"] = core
        plugins = work / "plugins"
        for system in ("windows", "linux"):
            merge_tree(inputs / f"plugins-{system}", plugins)
        config = plugins / "plugins/scp-bundle"
        for plugin_name in ("plugin.toml", "config.toml"):
            require((config / plugin_name).is_file(), f"Missing plugin {plugin_name}")
        binary(config / "scp_bundle.dll", "windows")
        binary(config / "libscp_bundle.so", "linux")
        roots["SCP-Server-Plugins.zip"] = plugins
        client = work / "client"
        copy_tree(inputs / "client-windows", client)
        for name in ("scp-launcher.exe", "scp-client.exe", "scp-prepare.exe", "horizon-ctl.exe"):
            binary(client / name, "windows")
        require((client / "research-lock.json").is_file(), "Missing client preparation lock")
        require((client / "prepare-client.ps1").is_file(), "Missing legal first-run preparation script")
        original_sources = client / "mods/horizon/src/test/java/dev/horizonlab/parity"
        require(any(original_sources.glob("*.java")), "Missing original Java preparation sources")
        pack_dir = client / "resources/scp-pack"
        pack_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pack_zip, pack_dir / pack_zip.name)
        shutil.copy2(pack_json, pack_dir / pack_json.name)
        write_json(client / "SCP-Client.json", {
            "version": version,
            "files": [{"path": name, "size": path.stat().st_size, "sha256": sha256(path)}
                      for name, path in files(client).items()
                      if name not in {"scp-launcher.exe", "SCP-Client.json", MANIFEST}],
        })
        roots[NAMES[0]] = client
        complete = work / "complete"
        copy_tree(roots[NAMES[1]], complete)
        merge_tree(plugins, complete)
        for name, path in files(map_root).items():
            # Keep map instructions without replacing the complete bundle's README.
            target = complete / (name if name.startswith(map_meta.get("world", "world") + "/")
                                 or "manifest" in path.name or name == map_meta.get("layout")
                                 else f"docs/map/{name}")
            require(not target.exists(), f"Map would overwrite another component: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
        properties = complete / "server.properties"
        text = properties.read_text()
        require(re.search(r"(?m)^level-name=.*$", text) is not None, "Missing level-name setting")
        properties.write_text(re.sub(r"(?m)^level-name=.*$",
                                     "level-name=" + map_meta.get("world", "world"), text),
                              encoding="utf-8")
        # The shipped nickname profile cannot authenticate with online-mode=true.
        # Keep the unauthenticated bundle local-only until the operator explicitly
        # configures and secures a network deployment; core defaults remain online.
        text = properties.read_text()
        for key, value in (("online-mode", "false"), ("server-ip", "127.0.0.1")):
            require(re.search(r"(?m)^" + key + r"=.*$", text) is not None,
                    f"Missing {key} setting")
            text = re.sub(r"(?m)^" + key + r"=.*$", key + "=" + value, text)
        properties.write_text(text, encoding="utf-8")
        pack_dir = complete / "resources/scp-pack"
        pack_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pack_zip, pack_dir / pack_zip.name)
        shutil.copy2(pack_json, pack_dir / pack_json.name)
        roots[NAMES[-1]] = complete
        for name, root in roots.items():
            check_layout(root, name)
            manifest(root, name, version, commit)
            pack(root, output / name)
        shutil.copy2(inputs / "map/SCP-Foundation-Map.zip", output / NAMES[4])
        shutil.copy2(pack_zip, output / NAMES[5])
        shutil.copy2(pack_json, output / pack_json.name)
    sums = "".join(f"{sha256(p)}  {p.name}\n" for p in sorted(output.iterdir()))
    (output / "SHA256SUMS").write_text(sums, encoding="utf-8")
    verify(output)


def verify(output: Path) -> dict:
    """Every archive is extracted into a new independent directory, outside the checkout."""
    sums = output / "SHA256SUMS"
    require(sums.is_file(), "Missing SHA256SUMS")
    entries = {}
    for line in sums.read_text().splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([^/\\]+)", line)
        if match is None:
            raise InvalidRelease("Malformed SHA256SUMS")
        digest, name = match.groups()
        safe_name(name)
        require(name not in entries and name != "SHA256SUMS", f"Duplicate checksum: {name}")
        entries[name] = digest
    required = set(NAMES) | {"SCP-Resource-Pack.json"}
    require(set(entries) == required, "SHA256SUMS must name the complete, exact release asset set")
    actual = {p.name for p in output.iterdir() if p.is_file()}
    require(actual == required | {"SHA256SUMS"}, "Unexpected or missing release assets")
    for name, digest in entries.items():
        require((output / name).is_file() and sha256(output / name) == digest,
                f"Release checksum mismatch: {name}")
    check_pack(output / NAMES[5], output / "SCP-Resource-Pack.json")
    verified = []
    with tempfile.TemporaryDirectory(prefix="scp-independent-") as work:
        for index, name in enumerate(NAMES):
            root = Path(work) / str(index)
            extract(output / name, root)
            audit(root, original_pack=name == NAMES[5])
            if name == NAMES[4]:
                check_map(root)
            elif name != NAMES[5]:
                check_manifest(root)
                check_layout(root, name)
            verified.append(name)
    result = {"schema": 1, "archives": verified, "checksums": "passed", "contents": "passed",
              "runtime": "not run by static verifier"}
    print(json.dumps(result, indent=2))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("build")
    create.add_argument("--inputs", type=Path, required=True)
    create.add_argument("--output", type=Path, required=True)
    create.add_argument("--version", required=True)
    create.add_argument("--commit", required=True)
    check = commands.add_parser("verify")
    check.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.inputs, args.output, args.version, args.commit)
        else:
            verify(args.output)
    except (InvalidRelease, OSError, ValueError, zipfile.BadZipFile, tarfile.TarError) as error:
        parser.exit(1, f"Release refused: {error}\n")


if __name__ == "__main__":
    main()
