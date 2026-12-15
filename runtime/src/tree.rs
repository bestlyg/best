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
pub fn relative(name: &str) -> Result<()> {
    ensure!(
        !(name.split('/').any(|s| matches!(s, "" | "." | ".."))
            || name.contains('\\')
            || name.chars().any(|c| c < ' ')
            || (cfg!(windows) && name.contains(':'))),
        "Invalid relative path"
    );
    Ok(())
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
    ensure!(root.symlink_metadata()?.is_dir(), "Mount root was replaced");
    let mut tree = Tree::new();
    let mut pending = vec![root.to_owned()];
    let mut budget = LIMIT;
    while let Some(dir) = pending.pop() {
        for entry in fs::read_dir(dir)? {
            ensure!(tree.len() < 4096, "Too many files");
            let entry = entry?;
            let path = entry.path();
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
                let info = file.metadata()?;
                ensure!(info.is_file(), "Unsupported file type");
                #[cfg(unix)]
                {
                    use std::os::unix::fs::MetadataExt;
                    ensure!(info.nlink() == 1, "Hard links are not supported");
                }
                let mut buf = Vec::new();
                file.take(budget as u64 + 1).read_to_end(&mut buf)?;
                budget = budget
                    .checked_sub(buf.len())
                    .context("Workspace exceeds 32 MiB")?;
                tree.insert(key, Some(BASE64.encode(buf)));
            }
        }
    }
    Ok(tree)
}
