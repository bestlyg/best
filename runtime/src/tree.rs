use super::{Tree, LIMIT};
use anyhow::{ensure, Context, Result};
use base64::{engine::general_purpose::STANDARD as BASE64, Engine};
use std::{
    fs::{self, OpenOptions},
    io::{Read, Write},
    path::Path,
};

pub fn simple(name: &str) -> bool {
    name.starts_with(|c: char| c.is_ascii_lowercase())
        && name
            .bytes()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || matches!(c, b'-' | b'_'))
}
#[cfg(any(windows, test))]
pub fn windows_component(name: &str) -> Result<()> {
    let stem = name
        .split('.')
        .next()
        .unwrap_or("")
        .trim_end()
        .to_ascii_uppercase();
    let device = matches!(
        stem.as_str(),
        "CON" | "PRN" | "AUX" | "NUL" | "CONIN$" | "CONOUT$"
    ) || ["COM", "LPT"].iter().any(|prefix| {
        stem.strip_prefix(prefix)
            .is_some_and(|n| n.chars().count() == 1 && "0123456789¹²³".contains(n))
    });
    ensure!(
        !name.is_empty()
            && !device
            && !name.ends_with(['.', ' '])
            && !name.chars().any(|c| c < ' ' || r#"<>:"/\|?*"#.contains(c)),
        "Invalid Windows path component"
    );
    Ok(())
}

#[test]
fn windows_avoids_device_names_and_aliases() {
    for name in [
        "NUL",
        "Aux.txt",
        "lpt1",
        "com².log",
        "foo:stream",
        "x.",
        "x ",
        "a/b",
        "..",
    ] {
        assert!(windows_component(name).is_err());
    }
    for name in ["company", "数据.xlsx", ".env", "a b", "auxiliary"] {
        windows_component(name).unwrap();
    }
}

pub fn relative(name: &str) -> Result<()> {
    #[cfg(windows)]
    for part in name.split('/') {
        windows_component(part)?;
    }
    ensure!(
        !(name.split('/').any(|s| matches!(s, "" | "." | ".."))
            || name.contains('\\')
            || name.chars().any(|c| c < ' ')
            || (cfg!(windows) && name.contains(':'))),
        "Invalid relative path"
    );
    Ok(())
}
/// Validate the wire format once for FUSE, WebDAV and ProjFS.
pub fn volume_entry(item: &serde_json::Value) -> Result<(&str, bool, Option<i64>)> {
    let name = item["name"].as_str().context("Missing entry name")?;
    ensure!(!name.contains('/'), "Expected one child");
    relative(name)?;
    let directory = match item["type"].as_str() {
        Some("directory") => true,
        Some("file") => false,
        _ => anyhow::bail!("Invalid volume entry type"),
    };
    let size = item
        .get("size")
        .map(|v| {
            v.as_i64()
                .filter(|n| !directory && *n >= 0)
                .context("Invalid file size")
        })
        .transpose()?;
    Ok((name, directory, size))
}

pub fn stage(root: &Path, tree: &Tree) -> Result<()> {
    ensure!(tree.len() <= 4096, "Too many entries");
    let mut size = 0;
    for (rel, value) in tree {
        relative(rel)?;
        let p = root.join(rel);
        if let Some(encoded) = value {
            let data = BASE64.decode(encoded)?;
            size += data.len();
            ensure!(size <= LIMIT, "Mount exceeds 32 MiB");
            fs::create_dir_all(p.parent().unwrap())?;
            fs::File::create_new(&p)?.write_all(&data)?;
        } else {
            fs::create_dir_all(p)?;
        }
    }
    Ok(())
}

pub fn collect(root: &Path) -> Result<Tree> {
    walk(root, 4096, LIMIT as u64, LIMIT as u64, |_, file, size| {
        let mut buf = Vec::new();
        file.take(size + 1).read_to_end(&mut buf)?;
        ensure!(buf.len() as u64 == size, "File size changed");
        Ok(BASE64.encode(buf))
    })
}
pub fn walk(
    root: &Path,
    count: usize,
    mut budget: u64,
    limit: u64,
    mut encode: impl FnMut(&str, fs::File, u64) -> Result<String>,
) -> Result<Tree> {
    #[cfg(windows)]
    crate::windows::no_reparse(root)?;
    ensure!(root.symlink_metadata()?.is_dir(), "Mount root was replaced");
    let mut tree = Tree::new();
    let mut pending = vec![root.to_owned()];

    while let Some(dir) = pending.pop() {
        for entry in fs::read_dir(dir)? {
            ensure!(tree.len() < count, "Too many files");
            let entry = entry?;
            let path = entry.path();
            #[cfg(windows)]
            crate::windows::no_reparse(&path)?;
            let key = path
                .strip_prefix(root)?
                .to_str()
                .context("Non-UTF-8 name")?
                .replace(std::path::MAIN_SEPARATOR, "/");
            relative(&key)?;
            if entry.file_type()?.is_dir() {
                pending.push(path);
                tree.insert(key, None);
            } else {
                ensure!(entry.file_type()?.is_file(), "Unsupported file type");
                let mut opts = OpenOptions::new();
                opts.read(true);
                #[cfg(unix)]
                {
                    use std::os::unix::fs::OpenOptionsExt;
                    opts.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK);
                }
                let file = opts.open(path)?;
                #[cfg(windows)]
                crate::windows::single_link(&file)?;
                let info = file.metadata()?;
                ensure!(info.is_file(), "Unsupported file type");
                #[cfg(unix)]
                {
                    use std::os::unix::fs::MetadataExt;
                    ensure!(info.nlink() == 1, "Hard links are not supported");
                }
                let size = info.len();
                ensure!(size <= limit, "File exceeds limit");
                budget = budget
                    .checked_sub(size)
                    .context("Workspace exceeds limit")?;
                let data = encode(&key, file, size)?;
                tree.insert(key, Some(data));
            }
        }
    }
    Ok(tree)
}
