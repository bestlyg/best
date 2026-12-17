//! Reclaim only Runner-owned staging directories and reconstructible block caches.
//! A crashed process drops its OS lock. A slow or suspended one keeps it.
use anyhow::{ensure, Result};
use std::{
    fs::{self, File, OpenOptions},
    path::{Path, PathBuf},
    time::{Duration, SystemTime},
};

pub const MARKER: &str = ".runner-lease-v1";
const RETENTION: Duration = Duration::from_secs(24 * 3600);
const SCAN_INTERVAL: Duration = Duration::from_secs(60);

fn check_directory(path: &Path) -> Result<()> {
    let metadata = path.symlink_metadata()?;
    ensure!(metadata.is_dir(), "Invalid Runner directory");
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        ensure!(
            metadata.uid() == unsafe { libc::geteuid() } && metadata.mode() & 0o077 == 0,
            "Unsafe Runner directory"
        );
    }
    #[cfg(windows)]
    crate::windows::no_reparse(path)?;
    Ok(())
}

pub fn private(path: &Path) -> Result<()> {
    #[cfg(windows)]
    let builder = fs::DirBuilder::new();
    #[cfg(unix)]
    let mut builder = fs::DirBuilder::new();
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        builder.mode(0o700);
    }
    if let Err(e) = builder.create(path) {
        ensure!(
            e.kind() == std::io::ErrorKind::AlreadyExists,
            "Runner directory unavailable"
        );
    }
    check_directory(path)
}

// Never wait for another Runner, follow a symlink or truncate an existing file.
fn exclusive(path: &Path, create: bool) -> Result<File> {
    let mut opts = OpenOptions::new();
    opts.read(true).write(true).create(create);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        opts.mode(0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK);
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        use windows_sys::Win32::Storage::FileSystem::{
            FILE_FLAG_OPEN_REPARSE_POINT, FILE_SHARE_DELETE,
        };
        opts.share_mode(FILE_SHARE_DELETE)
            .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT);
    }
    let file = opts.open(path)?;
    let meta = file.metadata()?;
    ensure!(meta.is_file() && meta.len() == 0, "Invalid Runner lease");
    #[cfg(unix)]
    {
        use std::os::{fd::AsRawFd, unix::fs::MetadataExt};
        ensure!(
            meta.uid() == unsafe { libc::geteuid() } && meta.nlink() == 1,
            "Unsafe Runner lease"
        );
        ensure!(
            unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } == 0,
            "Runner directory in use"
        );
        let current = path.symlink_metadata()?;
        ensure!(
            (meta.dev(), meta.ino()) == (current.dev(), current.ino()),
            "Runner lease replaced"
        );
    }
    #[cfg(windows)]
    crate::windows::single_link(&file)?;
    Ok(file)
}

pub fn hold(dir: &Path) -> Result<File> {
    let file = exclusive(&dir.join(MARKER), true)?;
    file.set_modified(SystemTime::now())?;
    Ok(file)
}

pub fn root(parent: &Path) -> Result<PathBuf> {
    #[cfg(unix)]
    let root = parent.join(format!("best-sandbox-{}", unsafe { libc::geteuid() }));
    #[cfg(windows)]
    let root = parent.join("best-sandbox");
    private(&root)?;
    // Throttle across short-lived Runner invocations. Failure to sweep must
    // never prevent a call from using a new private directory.
    let stamp = root.join(".last-scan");
    if !stamp
        .symlink_metadata()
        .and_then(|m| m.modified())
        .is_ok_and(|t| t.elapsed().is_ok_and(|age| age < SCAN_INTERVAL))
    {
        if let Ok(lock) = exclusive(&stamp, true) {
            if lock.set_modified(SystemTime::now()).is_ok() {
                sweep(&root, RETENTION);
            }
        }
    }
    Ok(root)
}

fn sweep(root: &Path, retention: Duration) {
    let Ok(entries) = fs::read_dir(root) else {
        return;
    };
    for entry in entries.flatten() {
        let path = entry.path();
        let Some(name) = path.file_name().and_then(|n| n.to_str()) else {
            continue;
        };
        let view = name
            .strip_prefix("bs-")
            .is_some_and(|s| s.len() == 6 && s.bytes().all(|b| b.is_ascii_alphanumeric()));
        let cache = name
            .strip_prefix("best-work-")
            .is_some_and(|s| s.len() == 32 && s.bytes().all(|b| b.is_ascii_hexdigit()));
        if !(view || cache) || check_directory(&path).is_err() {
            continue;
        }
        // Check age *after* locking. A recently reacquired cache must survive.
        if let Ok(lease) = exclusive(&path.join(MARKER), false) {
            if lease
                .metadata()
                .and_then(|m| m.modified())
                .is_ok_and(|t| t.elapsed().is_ok_and(|age| age >= retention))
            {
                let _ = fs::remove_dir_all(&path);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sweep_only_expired_unlocked_owned_directories() {
        let base = tempfile::tempdir().unwrap();
        let root = root(base.path()).unwrap();
        let make = |name: &str| {
            let path = root.join(name);
            private(&path).unwrap();
            fs::write(path.join("data"), "keep").unwrap();
            path
        };
        let unmarked = make("bs-123abc");
        let foreign = make("user-data");
        let live = make("bs-abcdef");
        let fresh = make("bs-fedcba");
        let stale = make("bs-987xyz");
        let cache = make("best-work-abcdef0123456789abcdef0123456789");
        let old = SystemTime::now() - RETENTION - Duration::from_secs(60);
        for path in [&foreign, &stale, &cache] {
            hold(path).unwrap().set_modified(old).unwrap();
        }
        drop(hold(&fresh).unwrap());
        let locked = hold(&live).unwrap();
        locked.set_modified(old).unwrap();
        sweep(&root, RETENTION);
        for path in [&live, &fresh, &foreign, &unmarked] {
            assert!(path.join("data").is_file());
        }
        assert!(!stale.exists() && !cache.exists());
        drop(locked);
        sweep(&root, RETENTION);
        assert!(!live.exists());
    }

    #[cfg(unix)]
    #[test]
    fn sweep_skips_links_and_never_follows_view_links() {
        use std::os::unix::fs::symlink;
        let base = tempfile::tempdir().unwrap();
        let root = root(base.path()).unwrap();
        let external = base.path().join("outside");
        private(&external).unwrap();
        drop(hold(&external).unwrap());
        symlink(&external, root.join("bs-123456")).unwrap();
        let fake = root.join("bs-fakexx");
        private(&fake).unwrap();
        symlink(external.join(MARKER), fake.join(MARKER)).unwrap();
        let real = root.join("bs-realxx");
        private(&real).unwrap();
        drop(hold(&real).unwrap());
        symlink(&external, real.join("link")).unwrap();
        sweep(&root, Duration::ZERO);
        assert!(!real.exists());
        assert!(fake.exists() && external.join(MARKER).is_file());
    }
}
