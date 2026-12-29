"""Inspect and unpack release assets without consulting the source checkout."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import stat
import struct
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

ASSETS = {
    "client": "SCP-Launcher-Client-Windows-x64.zip",
    "core": "SCP-Server-Core-Windows-x64.zip",
    "plugins": "SCP-Server-Plugins.zip",
    "map": "SCP-Foundation-Map.zip",
    "pack": "SCP-Resource-Pack.zip",
    "complete": "SCP-Complete-Server-Windows-x64.zip",
}
OPTIONAL = {"linux": "SCP-Server-Core-Linux-x64.tar.gz"}
MAX_FILES = 100_000
MAX_BYTES = 8 * 1024**3
TEXT_SUFFIXES = {
    ".bat",
    ".cmd",
    ".ps1",
    ".sh",
    ".toml",
    ".json",
    ".properties",
    ".txt",
    ".md",
    ".yml",
    ".yaml",
}
LOCAL_PATH = re.compile(
    r"(?i)(?:[a-z]:[\\/]+Users[\\/]|/(?:home|Users|workspace)/|/work/(?:repos|bots)/|"
    r"(?:^|[\s\"'])[a-z]:[\\/]+(?:builds|projects|src)[\\/])"
)


class CheckError(Exception):
    """A failed acceptance assertion, not a skipped test."""


def require(condition: object, message: str) -> None:
    if not condition:
        raise CheckError(message)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_name(name: str) -> Path:
    require(
        bool(name) and not any(ord(c) < 32 for c in name) and "\\" not in name,
        f"Unsafe archive path: {name!r}",
    )
    p = PurePosixPath(name)
    require(
        not p.is_absolute() and ".." not in p.parts and bool(p.parts),
        f"Unsafe archive path: {name!r}",
    )
    require(
        all(not any(c in part for c in ':<>|?*"') for part in p.parts),
        f"Drive/ADS/invalid Windows character in archive path: {name!r}",
    )
    # Windows aliases can overwrite another entry or escape the intended namespace.
    for part in p.parts:
        require(not part.endswith((" ", ".")), f"Windows path alias: {name!r}")
        require(
            not re.match(r"(?i)^(con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|$)", part),
            f"Windows device path: {name!r}",
        )
    return Path(*p.parts)


def unpack(archive: Path, destination: Path) -> Path:
    """Reject links/devices, aliases, traversal and excessive expansion before writing."""
    require(
        not destination.exists(), f"Extraction directory must be new: {destination}"
    )
    seen: set[str] = set()
    with (
        zipfile.ZipFile(archive)
        if archive.name.endswith(".zip")
        else tarfile.open(archive, "r:gz") as source
    ):
        entries = []
        total = 0
        if isinstance(source, zipfile.ZipFile):
            for info in source.infolist():
                path = safe_name(info.filename.rstrip("/"))
                kind = (info.external_attr >> 16) & 0o170000
                require(
                    kind in (0, stat.S_IFREG, stat.S_IFDIR),
                    f"Link/device in {archive.name}: {info.filename}",
                )
                require(
                    not (info.flag_bits & 1),
                    f"Encrypted archive member: {info.filename}",
                )
                entries.append((path, info.is_dir(), info.file_size, info))
        else:
            for info in source.getmembers():
                path = safe_name(info.name.rstrip("/"))
                require(
                    info.isfile() or info.isdir(),
                    f"Link/device in {archive.name}: {info.name}",
                )
                entries.append((path, info.isdir(), info.size, info))
        require(len(entries) <= MAX_FILES, "Archive contains too many entries")
        for path, is_dir, size, _ in entries:
            key = path.as_posix().casefold()
            require(key not in seen, f"Duplicate/case-colliding archive member: {path}")
            seen.add(key)
            if not is_dir:
                total += size
            require(total <= MAX_BYTES, "Archive exceeds unpacked size limit")
        destination.mkdir(parents=True)
        for path, is_dir, _, info in entries:
            target = destination / path
            if is_dir:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(source, zipfile.ZipFile) and isinstance(
                info, zipfile.ZipInfo
            ):
                stream = source.open(info)
                mode = info.external_attr >> 16
            elif isinstance(source, tarfile.TarFile) and isinstance(
                info, tarfile.TarInfo
            ):
                stream = source.extractfile(info)
                mode = info.mode
            else:
                raise CheckError(f"Invalid archive member type: {path}")
            if stream is None:
                raise CheckError(f"Unreadable member: {path}")
            with stream, target.open("xb") as output:
                shutil.copyfileobj(stream, output)
            if mode & 0o111:
                target.chmod(0o755)
    return destination


def checksums(directory: Path) -> dict[str, str]:
    path = directory / "SHA256SUMS"
    require(path.is_file(), "SHA256SUMS is missing; generate it from the final assets")
    result = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *]([^\r\n]+)", line)
        if match is None:
            raise CheckError(f"Malformed SHA256SUMS line: {line!r}")
        digest, name = match.groups()
        require(
            safe_name(name).name == name, f"SHA256SUMS must use asset basenames: {name}"
        )
        require(
            name.casefold() not in {n.casefold() for n in result},
            f"Duplicate checksum: {name}",
        )
        result[name] = digest.lower()
    expected = {
        p.name
        for p in directory.iterdir()
        if p.is_file() and p.name.endswith((".zip", ".tar.gz", ".exe", ".json"))
    }
    require(
        expected == set(result),
        f"Checksum coverage differs: missing={sorted(expected - set(result))}, extra={sorted(set(result) - expected)}",
    )
    for name, digest in result.items():
        require(
            sha256(directory / name) == digest,
            f"Checksum mismatch: {name}; rebuild or redownload the asset",
        )
    return result


def one(root: Path, name: str) -> Path:
    matches = [
        p
        for p in root.rglob("*")
        if p.is_file() and p.name.casefold() == name.casefold()
    ]
    require(
        len(matches) == 1,
        f"Expected exactly one {name}, found {len(matches)} in {root.name}",
    )
    return matches[0]


def pe_x64(path: Path) -> None:
    with path.open("rb") as stream:
        header = stream.read(64)
        require(
            len(header) == 64 and header[:2] == b"MZ",
            f"Not a Windows executable: {path.name}",
        )
        offset = struct.unpack_from("<I", header, 0x3C)[0]
        require(offset < path.stat().st_size - 6, f"Invalid PE offset: {path.name}")
        stream.seek(offset)
        require(
            stream.read(6) == b"PE\0\0\x64\x86", f"Not a Windows x64 PE: {path.name}"
        )


def content_scan(root: Path) -> None:
    """A conservative distribution denylist, not a proof of copyright provenance."""
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        name = p.name.lower()
        require(
            name
            not in {".env", "id_rsa", "id_ed25519", "accounts.json", "sessions.json"},
            f"Private/local file packaged: {p.relative_to(root)}",
        )
        require(
            name
            not in {
                "client.jar",
                "server.jar",
                "minecraft.jar",
                "minecraft_server.jar",
            },
            f"Mojang binary packaged: {p.relative_to(root)}",
        )
        parts = [part.lower() for part in p.relative_to(root).parts]
        require(
            not any(
                parts[i : i + 2] == ["assets", "objects"] for i in range(len(parts) - 1)
            ),
            f"Mojang asset cache packaged: {p.relative_to(root)}",
        )
        if p.suffix.lower() in TEXT_SUFFIXES:
            require(
                p.stat().st_size <= 16 * 1024**2,
                f"Text file too large to inspect: {p.name}",
            )
            text = p.read_text(encoding="utf-8-sig", errors="replace")
            require(
                not LOCAL_PATH.search(text),
                f"Developer-local path in {p.relative_to(root)}",
            )
            require(
                "-----BEGIN PRIVATE KEY-----" not in text
                and "-----BEGIN OPENSSH PRIVATE KEY-----" not in text,
                f"Private key in {p.relative_to(root)}",
            )
        if p.suffix.lower() == ".jar":
            with zipfile.ZipFile(p) as jar:
                require(
                    not any(
                        n.startswith(("net/minecraft/", "com/mojang/"))
                        and n.endswith(".class")
                        for n in jar.namelist()
                    ),
                    f"Mojang classes in {p.name}",
                )


def inspect_pack(root: Path) -> None:
    metadata = one(root, "pack.mcmeta")
    data = json.loads(metadata.read_text(encoding="utf-8"))
    require(isinstance(data.get("pack"), dict), "Resource pack has no pack metadata")
    require(bool(data["pack"].get("description")), "Resource pack description is empty")
    require(
        "pack_format" in data["pack"] or "min_format" in data["pack"],
        "Resource pack format is absent",
    )
    one(root, "pack.png")
    require(
        any(p.is_file() for p in (metadata.parent / "assets").rglob("*")),
        "Resource pack has no assets",
    )


def inspect_map(root: Path) -> None:
    path = one(root, "map-manifest.json")
    metadata = json.loads(path.read_text())
    require(
        metadata.get("schema_version") == 1 and metadata.get("world"),
        "Map manifest schema/world missing",
    )
    minimum, maximum = metadata["bounds"]["min"], metadata["bounds"]["max"]
    require(len(minimum) == len(maximum) == 3, "Map bounds must be 3D")
    require(
        maximum[0] - minimum[0] + 1 >= 400 and maximum[2] - minimum[2] + 1 >= 400,
        "Map territory is smaller than 400x400",
    )
    files = metadata.get("files")
    require(isinstance(files, list) and files, "Map manifest file list missing")
    listed = set()
    for record in files:
        relative = safe_name(record["path"])
        require(relative.as_posix() not in listed, "Duplicate map file")
        listed.add(relative.as_posix())
        target = path.parent / relative
        require(
            target.is_file()
            and target.stat().st_size == record["size"]
            and sha256(target) == record["sha256"],
            f"Map file mismatch: {relative}",
        )
    world = path.parent / safe_name(metadata["world"])
    require(world.is_dir(), "Map world folder missing")
    world_files = {
        p.relative_to(path.parent).as_posix() for p in world.rglob("*") if p.is_file()
    }
    require(
        world_files <= listed,
        f"Unlisted map world files: {sorted(world_files - listed)}",
    )
    layout = json.loads((path.parent / safe_name(metadata["layout"])).read_text())
    require(
        all(
            isinstance(layout.get(key), list) and layout[key]
            for key in ("rooms", "doors", "lifts", "spawns")
        ),
        "Map layout misses rooms/doors/lifts/spawns",
    )
    require(
        len({room["origin"][1] for room in layout["rooms"]}) >= 3,
        "Map does not have three distinct room levels",
    )


def inspect(key: str, root: Path) -> None:
    files = [p for p in root.rglob("*") if p.is_file()]
    require(files, f"Empty archive: {key}")
    content_scan(root)
    if key == "pack":
        inspect_pack(root)
        return
    require(
        any(p.name.lower().startswith("readme") for p in files),
        f"{key}: README/install instructions missing",
    )
    if key in {"client", "core", "complete", "plugins", "linux"}:
        require(
            any(
                p.name.lower().startswith(("license", "notice", "third_party"))
                for p in files
            ),
            f"{key}: licence/notices missing",
        )
    if key in {"core", "complete"}:
        pe_x64(one(root, "hybrid.exe"))
        one(root, "server.properties")
        script = one(root, "start-server.bat")
        require(
            "%~dp0" in script.read_text(errors="replace").lower(),
            "start-server.bat must anchor its working directory to %~dp0",
        )
    if key in {"plugins", "complete"}:
        manifest = one(root, "plugin.toml")
        require(
            manifest.parent.name == "scp-bundle",
            "SCP plugin must be in plugins/scp-bundle/",
        )
        text = manifest.read_text()
        require(
            re.search(r'(?m)^id\s*=\s*"scp-bundle"', text),
            "Wrong SCP plugin identifier",
        )
        one(manifest.parent, "config.toml")
        libraries = list(manifest.parent.glob("*scp_bundle.dll"))
        require(len(libraries) == 1, "Compiled Windows SCP plugin missing")
        pe_x64(libraries[0])
    if key == "client":
        pe_x64(one(root, "scp-client.exe"))
        # Launcher name is not mandated, but it must be a real executable, not a script.
        launchers = [
            p
            for p in files
            if p.suffix.lower() == ".exe" and "launcher" in p.stem.lower()
        ]
        require(len(launchers) == 1, "Expected exactly one launcher executable")
        pe_x64(launchers[0])
        one(root, "start-client.bat")
        one(root, "SCP-Client.json")
    if key in {"client", "complete"}:
        manifest = one(root, "SCP-Resource-Pack.json")
        data = json.loads(manifest.read_text())
        require(
            isinstance(data.get("version"), str) and data["version"],
            "Resource pack version missing",
        )
        pack = manifest.parent / safe_name(data["file"])
        require(pack.is_file(), "Bundled client resource pack missing")
        require(
            pack.stat().st_size == data["size"] and sha256(pack) == data["sha256"],
            "Client resource pack manifest mismatch",
        )
        require(
            manifest.parent.parts[-2:] == ("resources", "scp-pack"),
            "Resource pack must be in resources/scp-pack",
        )
    if key in {"map", "complete"}:
        one(root, "level.dat")
        require(
            any(p.suffix in {".mca", ".vwr"} for p in files),
            f"{key}: no generated world region files",
        )
        inspect_map(root)
    if key == "linux":
        executable = one(root, "hybrid")
        header = executable.read_bytes()[:20]
        require(
            header[:5] == b"\x7fELF\x02" and header[18:20] == b"\x3e\0",
            "Linux core is not ELF x64",
        )
        one(root, "start-server.sh")
