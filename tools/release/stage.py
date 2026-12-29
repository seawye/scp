#!/usr/bin/env python3
"""Stage build outputs for release.py; contains no downloads or compilation."""
import argparse
import shutil
from pathlib import Path

from release import InvalidRelease, binary, copy_tree, files, require

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = Path(__file__).parent / "templates"
DOCS = ("README.md", "INSTALL.md", "SERVER_SETUP.md", "CLIENT_SETUP.md", "RELEASE_NOTES.md")


def copy(source: Path, target: Path) -> None:
    require(source.is_file(), f"Missing input: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def docs(destination: Path) -> None:
    for name in DOCS:
        copy(ROOT / name, destination / name)


def licences(component: str, destination: Path) -> None:
    source = ROOT / component
    require((source / "LICENSE").is_file(), f"Missing required {component}/LICENSE")
    if component == "client":
        for name in ("LICENSES/MIT.txt", "LICENSES/GPL-3.0.txt", "THIRD_PARTY_NOTICES.md"):
            require((source / name).is_file(), f"Missing required client/{name}")
    for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
        if (source / name).is_file():
            copy(source / name, destination / "licences" / component / name)
    if (source / "LICENSES").is_dir():
        copy_tree(source / "LICENSES", destination / "licences" / component / "LICENSES")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=("server", "plugins", "client", "launcher"), required=True)
    parser.add_argument("--platform", choices=("windows", "linux"), default="windows")
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--third-party", type=Path)
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.iterdir()), "Stage output must be empty")
    if args.kind == "server":
        exe = "hybrid.exe" if args.platform == "windows" else "hybrid"
        binary(args.build_dir / exe, args.platform)
        copy(args.build_dir / exe, out / exe)
        for name in ("server.properties", "hybrid.toml",
                     "start-server.bat" if args.platform == "windows" else "start-server.sh"):
            copy(TEMPLATES / name, out / name)
        docs(out)
        licences("server", out)
        require(args.third_party is not None, "Server stage requires --third-party licence report")
        copy(args.third_party, out / "licences/server/THIRD-PARTY-LICENSES")
    elif args.kind == "plugins":
        library = "scp_bundle.dll" if args.platform == "windows" else "libscp_bundle.so"
        binary(args.build_dir / library, args.platform)
        destination = out / "plugins/scp-bundle"
        copy(args.build_dir / library, destination / library)
        for name in ("plugin.toml", "config.toml"):
            copy(ROOT / "server/plugins/scp/scp-bundle" / name, destination / name)
        copy(TEMPLATES / "admins.toml", destination / "admins.toml")
        licences("server", out)
        docs(out)
    elif args.kind == "launcher":
        binary(args.build_dir / "horizon-launcher.exe", "windows")
        copy(args.build_dir / "horizon-launcher.exe", out / "scp-launcher.exe")
    else:
        for original, name in (("horizon-official.exe", "scp-client.exe"),
                               ("horizon-prepare.exe", "scp-prepare.exe"),
                               ("horizon-ctl.exe", "horizon-ctl.exe")):
            binary(args.build_dir / original, "windows")
            copy(args.build_dir / original, out / name)
        copy(ROOT / "client/research-lock.json", out / "research-lock.json")
        source = Path("mods/horizon/src/test/java/dev/horizonlab/parity")
        # Only original Java sources, never jars, generated classes or prepared game assets.
        java = ROOT / "client" / source
        require(any(java.rglob("*.java")), "Missing original preparation sources")
        for path in java.rglob("*.java"):
            copy(path, out / source / path.relative_to(java))
        # Preserve compiler source hash semantics for version-to-version preparation.
        copy_tree(ROOT / "client/crates/horizon-prepare", out / "crates/horizon-prepare")
        for name in ("prepare-client.ps1", "start-client.bat"):
            copy(TEMPLATES / name, out / name)
        licences("client", out)
        docs(out)
    # Cargo/FFI runtime dependencies must travel with the corresponding build output.
    # Only direct runtime libraries, never .lib import libraries or debug symbols.
    for pattern in ("*.dll", "*.so", "*.so.*"):
        for library in args.build_dir.glob(pattern):
            if args.kind in {"server", "client", "launcher"}:
                copy(library, out / library.name)
    files(out)
    print(f"Staged {args.kind}/{args.platform} in {out}")


if __name__ == "__main__":
    try:
        main()
    except InvalidRelease as error:
        raise SystemExit(f"Stage refused: {error}") from error
