//! Verified, installation-local project pack. Downloads and repair belong to the launcher;
//! the game mounts the checked archive without unpacking or copying it into the game folder.
use horizon_assets::{resource_source::ResourceSource, zip::Zip};
use serde::Deserialize;
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::{self, Read},
    path::{Path, PathBuf},
};

pub const ARCHIVE: &str = "SCP-Resource-Pack.zip";
pub const MANIFEST: &str = "SCP-Resource-Pack.json";
const MAX_MANIFEST: u64 = 16 * 1024;
const MAX_ARCHIVE: u64 = 64 * 1024 * 1024;
const MAX_EXPANDED: u64 = 128 * 1024 * 1024;
const MAX_ENTRY: u64 = 16 * 1024 * 1024;
const MAX_ENTRIES: usize = 4096;

#[derive(Deserialize)]
struct Manifest {
    version: String,
    file: String,
    size: u64,
    sha256: String,
}

pub struct VerifiedPack {
    pub version: String,
    pub source: ResourceSource,
}

/// Distinguishes a broken required installation pack from an optional user-selected pack.
/// The startup loader may fall back without a user's optional pack, but not without this one.
#[derive(Debug)]
pub struct LoadError(pub String);

impl std::fmt::Display for LoadError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(&self.0)
    }
}

impl std::error::Error for LoadError {}

fn invalid(message: impl std::fmt::Display) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message.to_string())
}

/// Prefer resources explicitly selected by the launcher, then the portable install beside
/// the executable. Never search the working directory or a user's downloaded packs.
pub fn locate(resources: &Path, executable: &Path) -> Option<PathBuf> {
    let beside_executable = executable
        .parent()
        .unwrap_or_else(|| Path::new(""))
        .join("resources/scp-pack");
    [resources.join("scp-pack"), beside_executable]
        .into_iter()
        .find(|dir| dir.exists())
}

/// An absent project pack is allowed for vanilla/developer installations. An installation
/// that contains the pack directory must be complete: partial updates are not silently ignored.
pub fn installed(resources: &Path) -> Result<Option<VerifiedPack>, LoadError> {
    let executable = std::env::current_exe().map_err(|error| LoadError(error.to_string()))?;
    locate(resources, &executable)
        .map(|dir| {
            verify(&dir).map_err(|error| {
                LoadError(format!(
                    "SCP resource pack at {}: {error}. Repair the resource pack in the launcher",
                    dir.display()
                ))
            })
        })
        .transpose()
}

/// Verify a pack before any resource decoder sees it. Hash the same open archive that will
/// be mounted: an atomic launcher update cannot swap a different pathname in after checking.
/// SHA-256 checks local integrity, not publisher authenticity; the launcher owns release trust.
pub fn verify(dir: &Path) -> io::Result<VerifiedPack> {
    let mut text = Vec::new();
    fs::File::open(dir.join(MANIFEST))?
        .take(MAX_MANIFEST + 1)
        .read_to_end(&mut text)?;
    if text.len() as u64 > MAX_MANIFEST {
        return Err(invalid("manifest exceeds 16 KiB"));
    }
    let manifest: Manifest = serde_json::from_slice(&text).map_err(invalid)?;
    if manifest.file != ARCHIVE {
        return Err(invalid("manifest must name SCP-Resource-Pack.zip"));
    }
    if manifest.version.is_empty()
        || manifest.version.len() > 64
        || !manifest
            .version
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b".-_+".contains(&b))
    {
        return Err(invalid("invalid pack version"));
    }
    if manifest.size == 0 || manifest.size > MAX_ARCHIVE {
        return Err(invalid("pack archive must be between 1 byte and 64 MiB"));
    }
    if manifest.sha256.len() != 64 || !manifest.sha256.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err(invalid(
            "manifest sha256 must contain 64 hexadecimal digits",
        ));
    }
    let path = dir.join(ARCHIVE);
    if fs::metadata(&path)?.len() != manifest.size {
        return Err(invalid("archive size differs from manifest"));
    }
    let archive = Zip::open_exact(&path)?;
    let mut reader = archive.reader();
    let mut hash = Sha256::new();
    let mut bytes = 0u64;
    let mut buffer = [0; 64 * 1024];
    loop {
        let read = reader.read(&mut buffer)?;
        if read == 0 {
            break;
        }
        bytes += read as u64;
        if bytes > manifest.size {
            return Err(invalid("archive size differs from manifest"));
        }
        hash.update(&buffer[..read]);
    }
    if bytes != manifest.size {
        return Err(invalid("archive size differs from manifest"));
    }
    if format!("{:x}", hash.finalize()) != manifest.sha256.to_ascii_lowercase() {
        return Err(invalid("archive SHA-256 differs from manifest"));
    }
    // The normal resource reader permits large third-party packs. This bundled project pack
    // has tighter limits for the target 3.4 GiB machines and never writes archive paths to disk.
    let mut index = zip::ZipArchive::new(archive.reader()).map_err(invalid)?;
    if index.len() > MAX_ENTRIES {
        return Err(invalid("project pack has too many entries"));
    }
    let mut expanded = 0u64;
    let mut names = std::collections::HashSet::new();
    for i in 0..index.len() {
        let entry = index.by_index(i).map_err(invalid)?;
        let name = entry.name().map_err(invalid)?.into_owned();
        if name.contains('\\')
            || name.contains(':')
            || name.starts_with('/')
            || name.split('/').any(|part| part == "..")
            || entry.enclosed_name().is_none()
            || !names.insert(name.to_owned())
            || entry
                .unix_mode()
                .is_some_and(|mode| mode & 0o170000 == 0o120000)
        {
            return Err(invalid(format!(
                "unsafe or duplicate archive entry: {name}"
            )));
        }
        expanded = expanded
            .checked_add(entry.size())
            .ok_or_else(|| invalid("expanded archive size overflow"))?;
        if entry.size() > MAX_ENTRY || expanded > MAX_EXPANDED {
            return Err(invalid("project pack exceeds decompression limits"));
        }
    }
    drop(index);
    if !names.contains("pack.mcmeta") {
        return Err(invalid("project pack is missing pack.mcmeta"));
    }
    Ok(VerifiedPack {
        version: manifest.version,
        source: ResourceSource::opened_archive(archive),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    use zip::{ZipWriter, write::SimpleFileOptions};

    fn pack(dir: &Path, extra_name: &str, bytes: &[u8]) {
        fs::create_dir_all(dir).unwrap();
        let mut zip = ZipWriter::new(fs::File::create(dir.join(ARCHIVE)).unwrap());
        for (name, data) in [
            (
                "pack.mcmeta",
                br#"{"pack":{"description":"Fixture","min_format":97,"max_format":97}}"#.as_slice(),
            ),
            (extra_name, bytes),
        ] {
            zip.start_file(name, SimpleFileOptions::default()).unwrap();
            zip.write_all(data).unwrap();
        }
        zip.finish().unwrap();
        write_manifest(dir);
    }

    fn write_manifest(dir: &Path) {
        let bytes = fs::read(dir.join(ARCHIVE)).unwrap();
        fs::write(
            dir.join(MANIFEST),
            serde_json::to_vec(&serde_json::json!({
                "version": "1.0.0",
                "file": ARCHIVE,
                "size": bytes.len(),
                "sha256": format!("{:x}", Sha256::digest(&bytes)),
            }))
            .unwrap(),
        )
        .unwrap();
    }

    fn error(dir: &Path) -> String {
        verify(dir).err().expect("must refuse pack").to_string()
    }

    #[test]
    fn verified_archive_is_read_without_extracting() {
        let dir = tempfile::tempdir().unwrap();
        pack(dir.path(), "assets/scp/test.txt", b"project override");
        let verified = verify(dir.path()).unwrap();
        assert_eq!(verified.version, "1.0.0");
        assert_eq!(
            verified.source.read("assets/scp/test.txt").unwrap(),
            b"project override"
        );
        assert!(!dir.path().join("assets").exists());
    }

    #[test]
    fn selected_resources_take_precedence_over_portable_installation() {
        let dir = tempfile::tempdir().unwrap();
        let resources = dir.path().join("custom");
        let exe = dir.path().join("portable/scp-client.exe");
        assert!(locate(&resources, &exe).is_none());
        fs::create_dir_all(exe.parent().unwrap().join("resources/scp-pack")).unwrap();
        assert_eq!(
            locate(&resources, &exe).unwrap(),
            exe.parent().unwrap().join("resources/scp-pack")
        );
        // Even an incomplete explicit update must not fall back to an older portable pack.
        fs::create_dir_all(resources.join("scp-pack")).unwrap();
        assert_eq!(
            locate(&resources, &exe).unwrap(),
            resources.join("scp-pack")
        );
        assert!(verify(&resources.join("scp-pack")).is_err());
    }

    #[test]
    fn corrupt_or_truncated_archive_is_rejected() {
        let dir = tempfile::tempdir().unwrap();
        pack(dir.path(), "assets/scp/test.txt", b"before");
        let mut bytes = fs::read(dir.path().join(ARCHIVE)).unwrap();
        bytes[40] ^= 1;
        fs::write(dir.path().join(ARCHIVE), &bytes).unwrap();
        assert!(error(dir.path()).contains("SHA-256"));
        bytes.truncate(12);
        fs::write(dir.path().join(ARCHIVE), bytes).unwrap();
        assert!(verify(dir.path()).is_err());
    }

    #[test]
    fn manifest_cannot_redirect_pack_or_lie_about_size() {
        let dir = tempfile::tempdir().unwrap();
        pack(dir.path(), "assets/scp/test.txt", b"test");
        let mut manifest: serde_json::Value =
            serde_json::from_slice(&fs::read(dir.path().join(MANIFEST)).unwrap()).unwrap();
        manifest["file"] = "../outside.zip".into();
        fs::write(dir.path().join(MANIFEST), manifest.to_string()).unwrap();
        assert!(error(dir.path()).contains("must name"));
        manifest["file"] = ARCHIVE.into();
        manifest["size"] = 1.into();
        fs::write(dir.path().join(MANIFEST), manifest.to_string()).unwrap();
        assert!(error(dir.path()).contains("size differs"));
    }

    #[test]
    fn oversized_manifests_and_unsafe_archive_entries_are_rejected() {
        let dir = tempfile::tempdir().unwrap();
        for name in ["../escape", "assets\\scp\\test", "/absolute", "C:/escape"] {
            pack(dir.path(), name, b"test");
            assert!(error(dir.path()).contains("archive entry"));
        }
        fs::write(
            dir.path().join(MANIFEST),
            vec![b' '; MAX_MANIFEST as usize + 1],
        )
        .unwrap();
        assert!(error(dir.path()).contains("manifest exceeds"));
    }

    #[test]
    fn compressed_bomb_is_rejected_before_loading_resources() {
        let dir = tempfile::tempdir().unwrap();
        let mut zip = ZipWriter::new(fs::File::create(dir.path().join(ARCHIVE)).unwrap());
        zip.start_file(
            "pack.mcmeta",
            SimpleFileOptions::default().compression_method(zip::CompressionMethod::Deflated),
        )
        .unwrap();
        let chunk = [b'x'; 64 * 1024];
        for _ in 0..257 {
            zip.write_all(&chunk).unwrap();
        }
        zip.finish().unwrap();
        write_manifest(dir.path());
        assert!(error(dir.path()).contains("decompression limits"));
    }
}
