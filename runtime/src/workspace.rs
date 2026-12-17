//! Content-addressed, private runner cache. Never link a cached inode into the guest.
use crate::{ipc, tree, Frame, Tree};
use anyhow::{ensure, Context, Result};
use base64::{engine::general_purpose::STANDARD as BASE64, Engine};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs::{self, File},
    io::{Read, Seek, Write},
    path::{Path, PathBuf},
};

const BLOCK: usize = 1024 * 1024;

fn key(f: &mut File, size: u64) -> Result<String> {
    let mut hash = Sha256::new();
    ensure!(
        std::io::copy(&mut f.take(size + 1), &mut hash)? == size,
        "File size changed"
    );
    f.rewind()?;
    Ok(format!("{size}-{:x}", hash.finalize()))
}

fn check_id(id: &str, len: usize) -> Result<()> {
    ensure!(
        id.len() == len
            && id
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "Invalid cache id"
    );
    Ok(())
}

fn entry_size(id: &str) -> Result<u64> {
    let (size, hash) = id.split_once('-').context("Invalid file id")?;
    check_id(hash, 64)?;
    let n = size.parse::<u64>()?;
    ensure!(n.to_string() == size, "Invalid file size");
    Ok(n)
}

fn directory(token: &str) -> Result<PathBuf> {
    check_id(token, 32)?;
    let path = std::env::temp_dir().join(format!("best-work-{token}"));
    #[cfg(not(unix))]
    let builder = fs::DirBuilder::new();
    #[cfg(unix)]
    let mut builder = fs::DirBuilder::new();
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        builder.mode(0o700);
    }
    if let Err(e) = builder.create(&path) {
        ensure!(
            e.kind() == std::io::ErrorKind::AlreadyExists,
            "Cache unavailable"
        );
    }
    #[cfg(windows)]
    crate::windows::no_reparse(&path)?;
    let m = path.symlink_metadata()?;
    ensure!(m.is_dir(), "Invalid cache");
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        ensure!(
            m.uid() == unsafe { libc::geteuid() } && m.mode() & 0o077 == 0,
            "Unsafe cache"
        );
    }
    Ok(path)
}

pub fn purge(token: &str) -> Result<Value> {
    fs::remove_dir_all(directory(token)?)?;
    Ok(json!({"exitCode":0,"stdout":"","stderr":""}))
}

fn prune(cache: &Path, manifest: &Tree) -> Result<()> {
    let keep: BTreeSet<_> = manifest.values().flatten().map(String::as_str).collect();
    for file in fs::read_dir(cache)? {
        let file = file?;
        if !keep.contains(file.file_name().to_str().unwrap_or("")) {
            fs::remove_file(file.path())?;
        }
    }
    Ok(())
}

fn stage(cache: &Path, root: &Path, manifest: &Tree, frame: &Frame) -> Result<()> {
    ensure!(manifest.len() <= frame.max_files(), "Too many files");
    prune(cache, manifest)?;
    let mut total = 0;
    for (rel, item) in manifest {
        tree::relative(rel)?;
        let target = root.join(rel);
        let Some(id) = item else {
            fs::create_dir_all(target)?;
            continue;
        };
        let size = entry_size(id)?;
        ensure!(
            size <= frame.max_file_bytes() && size <= frame.max_workspace_bytes() - total,
            "Workspace exceeds limit"
        );
        total += size;
        fs::create_dir_all(target.parent().unwrap())?;
        let cached = cache.join(id);
        if !cached.try_exists()? {
            let mut tmp = tempfile::NamedTempFile::new_in(cache)?;
            let mut offset = 0;
            while offset < size {
                let length = (size - offset).min(BLOCK as u64);
                let reply = ipc::request(
                    &json!({"op":"workspace","method":"get","path":rel,"offset":offset,"length":length}),
                )?;
                let data = BASE64.decode(
                    reply["value"]
                        .as_str()
                        .context("Workspace download failed")?,
                )?;
                ensure!(data.len() as u64 == length, "Incomplete block");
                tmp.write_all(&data)?;
                offset += length;
            }
            tmp.persist_noclobber(&cached)?;
        }
        let mut src = File::open(&cached)?;
        if key(&mut src, size).as_deref().ok() != Some(id.as_str()) {
            fs::remove_file(cached)?;
            anyhow::bail!("Workspace digest mismatch");
        }
        std::io::copy(&mut src, &mut File::create_new(target)?)?;
    }
    Ok(())
}

impl Frame {
    pub fn stage(&self, name: &str, root: &Path, files: &Tree) -> Result<()> {
        if name == "workspace" {
            if let Some(token) = &self.workspace_cache {
                return stage(&directory(token)?, root, files, self);
            }
        }
        if name == "workspace" {
            self.validate_inline(files)?;
        }
        tree::stage(root, files)
    }

    fn validate_inline(&self, files: &Tree) -> Result<()> {
        ensure!(files.len() <= self.max_files(), "Too many workspace files");
        let mut size = 0;
        for entry in files.values().flatten() {
            let bytes = (entry.len() / 4 * 3)
                .saturating_sub(entry.len() - entry.trim_end_matches('=').len())
                as u64;
            size += bytes;
            ensure!(
                bytes <= self.max_file_bytes() && size <= self.max_workspace_bytes(),
                "Workspace exceeds limit"
            );
        }
        Ok(())
    }

    pub fn finish(&self, view: &Path, mut output: Value) -> Result<Value> {
        let mut updates = BTreeMap::new();
        if output["exitCode"] == 0
            || (self.collect_on_failure
                && output["exitCode"].as_i64().is_some_and(|c| c > 0)
                && output["outputLimited"] != true)
        {
            for (name, mount) in &self.mounts {
                let crate::Mount::Sync {
                    files: before,
                    writable: true,
                } = mount
                else {
                    continue;
                };
                let root = view.join(name);
                if let (Some(token), "workspace") = (&self.workspace_cache, name.as_str()) {
                    let cache = directory(token)?;
                    let files = tree::walk(
                        &root,
                        self.max_files(),
                        self.max_workspace_bytes(),
                        self.max_file_bytes(),
                        |rel, mut file, size| {
                            let id = key(&mut file, size)?;
                            if before.get(rel).and_then(Option::as_ref) != Some(&id) {
                                let mut tmp = tempfile::NamedTempFile::new_in(&cache)?;
                                let mut buffer = vec![0u8; BLOCK.min(size as usize)];
                                let mut offset = 0;
                                while offset < size {
                                    let len = buffer.len().min((size - offset) as usize);
                                    let slice = &mut buffer[..len];
                                    file.read_exact(slice)?;
                                    tmp.write_all(slice)?;
                                    let reply = ipc::request(
                                        &json!({"op":"workspace","method":"put","path":rel,"offset":offset,"data":BASE64.encode(&*slice)}),
                                    )?;
                                    ensure!(reply["value"] == true, "Workspace upload failed");
                                    offset += len as u64;
                                }
                                tmp.persist(cache.join(&id))?;
                            }
                            Ok(id)
                        },
                    )?;
                    prune(&cache, &files)?;
                    updates.insert(name, files);
                } else {
                    let files = tree::collect(&root)?;
                    if name == "workspace" {
                        self.validate_inline(&files)?;
                    }
                    updates.insert(name, files);
                }
            }
        }
        output["trees"] = json!(updates);
        Ok(output)
    }
}

#[test]
fn cache_identifiers_cannot_escape() {
    for id in [
        "../x",
        "123",
        "-1",
        "2-../../",
        "4-abc",
        "18446744073709551616-a",
    ] {
        assert!(entry_size(id).is_err());
        assert!(directory(id).is_err());
    }
}
