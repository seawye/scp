"""Synthetic packaging tests. These are NOT runtime/world readiness evidence."""
import contextlib
import io
import json
from pathlib import Path
import struct
import tempfile
import tarfile
import unittest
import zipfile

import release


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode())


def pe():
    data = bytearray(128)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 64)
    data[64:70] = b"PE\0\0\x64\x86"
    return bytes(data)


def elf():
    data = bytearray(64)
    data[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<H", data, 18, 62)
    return bytes(data)


class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inputs = self.root / "inputs"
        for system in ("windows", "linux"):
            name = "hybrid.exe" if system == "windows" else "hybrid"
            write(self.inputs / f"server-{system}" / name, pe() if system == "windows" else elf())
            write(self.inputs / f"server-{system}/hybrid.toml", 'profile = "balanced"\n')
            write(self.inputs / f"server-{system}/server.properties",
                  "level-name=world\nonline-mode=true\nserver-ip=0.0.0.0\n")
            script = "start-server.bat" if system == "windows" else "start-server.sh"
            write(self.inputs / f"server-{system}" / script, "synthetic fixture\n")
            write(self.inputs / f"server-{system}/README.md", "Synthetic fixture, not an executable.")
            library = "scp_bundle.dll" if system == "windows" else "libscp_bundle.so"
            plugin = self.inputs / f"plugins-{system}/plugins/scp-bundle"
            write(plugin / library, pe() if system == "windows" else elf())
            write(plugin / "plugin.toml", 'id = "scp-bundle"\nlibrary = "scp_bundle"\n')
            write(plugin / "config.toml", "[facility]\nbuild_rooms_on_enable = true\n")
            write(plugin / "admins.toml", "public_addresses = []\nadmins = []\n")
        client = self.inputs / "client-windows"
        for name in ("scp-launcher.exe", "scp-client.exe", "scp-prepare.exe", "horizon-ctl.exe"):
            write(client / name, pe())
        write(client / "research-lock.json", '{"minecraft":{"version":"26.4.1"}}')
        write(client / "prepare-client.ps1", 'Write-Output "synthetic fixture"\n')
        write(client / "start-client.bat", "@echo synthetic fixture\n")
        write(client / "mods/horizon/src/test/java/dev/horizonlab/parity/PrepareWorker.java",
              "// Synthetic original exporter source fixture\n")
        pack = self.root / "pack"
        write(pack / "pack.mcmeta", '{"pack":{"pack_format":86,"description":"Fixture"}}')
        write(pack / "pack.png", b"synthetic png fixture")
        write(pack / "assets/scp/fixture.txt", "original")
        pack_zip = self.inputs / "pack/SCP-Resource-Pack.zip"
        pack_zip.parent.mkdir(parents=True)
        release.pack(pack, pack_zip)
        release.write_json(pack_zip.with_suffix(".json"), {
            "version": "1.0.0", "file": pack_zip.name,
            "size": pack_zip.stat().st_size, "sha256": release.sha256(pack_zip),
        })
        world = self.root / "map"
        write(world / "world/level.dat", b"synthetic world metadata, not NBT")
        write(world / "world/region/r.0.0.mca", b"synthetic region, not playable")
        release.write_json(world / "map-manifest.json", {
            "files": {n: release.sha256(p) for n, p in release.files(world).items()},
        })
        map_zip = self.inputs / "map/SCP-Foundation-Map.zip"
        map_zip.parent.mkdir(parents=True)
        release.pack(world, map_zip)

    def build(self, name="dist"):
        out = self.root / name
        with contextlib.redirect_stdout(io.StringIO()):
            release.build(self.inputs, out, "v1.0.0", "a" * 40)
        return out

    def test_all_archives_independently_unpack_and_have_checksums(self):
        out = self.build()
        self.assertEqual({p.name for p in out.iterdir()},
                         set(release.NAMES) | {"SHA256SUMS", "SCP-Resource-Pack.json"})
        with zipfile.ZipFile(out / release.NAMES[0]) as archive:
            meta = json.loads(archive.read("SCP-Client.json"))
            self.assertIn("scp-prepare.exe", {p["path"] for p in meta["files"]})
            self.assertNotIn("scp-launcher.exe", {p["path"] for p in meta["files"]})
            self.assertIn("resources/scp-pack/SCP-Resource-Pack.zip",
                          {p["path"] for p in meta["files"]})
        self.inputs.rename(self.root / "source-unavailable")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(release.verify(out)["checksums"], "passed")

    def test_build_is_byte_reproducible(self):
        one, two = self.build("one"), self.build("two")
        self.assertEqual((one / "SHA256SUMS").read_bytes(), (two / "SHA256SUMS").read_bytes())

    def test_offline_complete_is_loopback_only_and_core_stays_online(self):
        out = self.build()
        with zipfile.ZipFile(out / release.NAMES[-1]) as archive:
            properties = archive.read("server.properties").decode()
            self.assertIn("online-mode=false\n", properties)
            self.assertIn("server-ip=127.0.0.1\n", properties)
        with zipfile.ZipFile(out / release.NAMES[1]) as archive:
            self.assertIn("online-mode=true\n", archive.read("server.properties").decode())

    def test_missing_plugin_is_fatal(self):
        (self.inputs / "plugins-windows/plugins/scp-bundle/scp_bundle.dll").unlink()
        with self.assertRaises(release.InvalidRelease):
            self.build()

    def test_corrupt_pack_is_fatal(self):
        with (self.inputs / "pack/SCP-Resource-Pack.zip").open("ab") as stream:
            stream.write(b"corruption")
        with self.assertRaisesRegex(release.InvalidRelease, "metadata"):
            self.build()

    def test_tampered_archive_is_fatal(self):
        out = self.build()
        with (out / release.NAMES[1]).open("ab") as stream:
            stream.write(b"corruption")
        with self.assertRaisesRegex(release.InvalidRelease, "checksum"):
            release.verify(out)

    def test_extra_asset_and_stale_output_are_fatal(self):
        out = self.build()
        write(out / "forgotten.exe", pe())
        with self.assertRaises(release.InvalidRelease):
            release.verify(out)
        with self.assertRaisesRegex(release.InvalidRelease, "empty"):
            self.build()

    def test_wrong_architecture_is_fatal(self):
        write(self.inputs / "server-windows/hybrid.exe", elf())
        with self.assertRaisesRegex(release.InvalidRelease, "PE"):
            self.build()

    def test_mojang_resources_and_developer_paths_are_fatal(self):
        client = self.inputs / "client-windows"
        write(client / "resources/assets/minecraft/blocked.png", b"blocked")
        with self.assertRaisesRegex(release.InvalidRelease, "Nonredistributable"):
            self.build()
        (client / "resources/assets/minecraft/blocked.png").unlink()
        write(client / "options.json", '{"root":"C:\\\\Users\\\\someone\\\\game"}')
        with self.assertRaisesRegex(release.InvalidRelease, "Developer-local"):
            self.build("other")

    def test_hostile_zip_members_refused(self):
        for index, names in enumerate((["../outside"], ["/outside"], ["C:/outside"],
                                       ["a\\outside"], ["a", "A"], [".env"])):
            archive = self.root / f"hostile-{index}.zip"
            with zipfile.ZipFile(archive, "w") as stream:
                for name in names:
                    stream.writestr(name, "bad")
            with self.assertRaises(release.InvalidRelease):
                release.extract(archive, self.root / f"extract-{index}")

    def test_zip_symlinks_refused(self):
        archive = self.root / "symlink.zip"
        with zipfile.ZipFile(archive, "w") as stream:
            entry = zipfile.ZipInfo("link")
            entry.create_system = 3
            entry.external_attr = 0o120777 << 16
            stream.writestr(entry, "/etc/passwd")
        with self.assertRaisesRegex(release.InvalidRelease, "Symlink"):
            release.extract(archive, self.root / "symlink-out")

    def test_tar_links_refused(self):
        archive = self.root / "symlink.tar.gz"
        with tarfile.open(archive, "w:gz") as stream:
            entry = tarfile.TarInfo("link")
            entry.type = tarfile.SYMTYPE
            entry.linkname = "/etc/passwd"
            stream.addfile(entry)
        with self.assertRaisesRegex(release.InvalidRelease, "Nonregular"):
            release.extract(archive, self.root / "tar-out")

    def test_missing_start_script_is_fatal(self):
        (self.inputs / "client-windows/start-client.bat").unlink()
        with self.assertRaisesRegex(release.InvalidRelease, "start-client"):
            self.build()

    def test_component_collision_is_fatal(self):
        write(self.inputs / "plugins-linux/plugins/scp-bundle/config.toml", "[different]\n")
        with self.assertRaisesRegex(release.InvalidRelease, "Conflicting"):
            self.build()

    def test_trusted_administrator_key_must_never_ship(self):
        for system in ("windows", "linux"):
            write(self.inputs / f"plugins-{system}/plugins/scp-bundle/admins.toml",
                  'public_addresses=["localhost:25565"]\n[[admins]]\npublic_key="not-a-real-key"\nlevel=4\n')
        with self.assertRaisesRegex(release.InvalidRelease, "empty admin policy"):
            self.build()

    def test_map_world_name_is_honored(self):
        archive = self.inputs / "map/SCP-Foundation-Map.zip"
        original = self.root / "map"
        (original / "world").rename(original / "scp_facility")
        release.write_json(original / "map-manifest.json", {
            "world": "scp_facility",
            "files": {n: release.sha256(p) for n, p in release.files(original).items()
                      if n != "map-manifest.json"},
        })
        archive.unlink()
        release.pack(original, archive)
        out = self.build()
        with zipfile.ZipFile(out / release.NAMES[-1]) as complete:
            self.assertIn("scp_facility/level.dat", complete.namelist())

    def test_original_pack_can_override_minecraft_namespace(self):
        archive = self.inputs / "pack/SCP-Resource-Pack.zip"
        with zipfile.ZipFile(archive, "a") as stream:
            stream.writestr("assets/minecraft/textures/block/stone.png", b"original fixture pixels")
        meta = archive.with_suffix(".json")
        release.write_json(meta, {"version": "1", "file": archive.name,
                                 "size": archive.stat().st_size, "sha256": release.sha256(archive)})
        self.build()


if __name__ == "__main__":
    unittest.main()
