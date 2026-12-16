//! Shared high-level FUSE 2 callbacks. WinFsp uses its own stat ABI.
use crate::ipc;
#[cfg(windows)]
use crate::winfsp::{Stat as stat, ENOENT, S_IFDIR, S_IFREG};
use anyhow::{ensure, Context, Result};
use base64::{engine::general_purpose::STANDARD as BASE64, Engine};
#[cfg(unix)]
use libc::{mode_t, off_t, stat, ENOENT, S_IFDIR, S_IFREG};
use serde_json::{json, Value};
use std::ffi::{c_char, c_int, c_void, CStr, CString};
#[cfg(unix)]
use std::sync::OnceLock;
use std::{
    cell::RefCell,
    collections::{BTreeMap, VecDeque},
    sync::Arc,
    time::{Duration, Instant},
};
#[cfg(windows)]
#[allow(non_camel_case_types)]
type mode_t = u32;
#[cfg(windows)]
#[allow(non_camel_case_types)]
type off_t = i64;

type PathPtr = *const c_char;
type Handle = *mut c_void;
type Fill = unsafe extern "C" fn(Handle, PathPtr, *const stat, off_t) -> c_int;
// Prefix of libfuse 2.9 struct fuse_operations through create. The ABI accepts
// a size argument so no assumptions about platform-specific trailing fields
// are needed. Unused function slots are null.
type Empty = Option<extern "C" fn()>;
#[repr(C)]
pub(crate) struct Operations {
    getattr: extern "C" fn(PathPtr, *mut stat) -> c_int,
    readlink_getdir_mknod: [Empty; 3],
    mkdir: extern "C" fn(PathPtr, mode_t) -> c_int,
    unlink: extern "C" fn(PathPtr) -> c_int,
    rmdir: extern "C" fn(PathPtr) -> c_int,
    symlink: Empty,
    rename: extern "C" fn(PathPtr, PathPtr) -> c_int,
    link_chmod_chown: [Empty; 3],
    truncate: extern "C" fn(PathPtr, off_t) -> c_int,
    utime: Empty,
    open: Option<extern "C" fn(PathPtr, Handle) -> c_int>,
    read: extern "C" fn(PathPtr, *mut u8, usize, off_t, Handle) -> c_int,
    write: extern "C" fn(PathPtr, *const u8, usize, off_t, Handle) -> c_int,
    statfs_through_opendir: [Empty; 9],
    readdir: extern "C" fn(PathPtr, Handle, Fill, off_t, Handle) -> c_int,
    releasedir_through_access: [Empty; 5],
    create: extern "C" fn(PathPtr, mode_t, Handle) -> c_int,
}

#[cfg(unix)]
pub(crate) static VOLUME: OnceLock<(String, bool)> = OnceLock::new();
#[cfg(unix)]
fn volume() -> &'static (String, bool) {
    VOLUME.get().unwrap()
}
#[cfg(windows)]
use crate::winfsp::volume;

fn full(path: PathPtr) -> Result<String> {
    // libfuse supplies a NUL-terminated path valid for this callback.
    let p = unsafe { CStr::from_ptr(path) }.to_str()?;
    if p != "/" {
        crate::tree::relative(p.strip_prefix('/').context("Relative FUSE path")?)?;
    }
    Ok(format!("{}{p}", volume().0))
}
fn rpc(method: &str, path: PathPtr, mut data: Value) -> Result<Value> {
    ensure!(
        volume().1 || matches!(method, "stat" | "list" | "read"),
        "Read-only mount"
    );
    data["op"] = json!("volume");
    data["method"] = json!(method);
    data["path"] = json!(full(path)?);
    let mut reply = ipc::request(&data)?;
    ensure!(reply.get("value").is_some(), "Volume request refused");
    Ok(reply["value"].take())
}
fn guarded(f: impl FnOnce() -> Result<c_int>) -> c_int {
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(f))
        .ok()
        .and_then(Result::ok)
        .unwrap_or(-ENOENT)
}
// One short-lived, bounded index per FUSE worker. Only complete, authorized
// listings can establish that a child is absent. Live writable mounts consult
// the host on every getattr so host mutations and aliases remain visible.
#[derive(Default)]
struct Children {
    by_name: BTreeMap<Arc<str>, Child>,
    order: Vec<Arc<str>>,
}
impl Children {
    fn insert(&mut self, name: &str, child: Child) -> Result<()> {
        let name: Arc<str> = Arc::from(name);
        ensure!(
            self.by_name.insert(name.clone(), child).is_none(),
            "Duplicate name"
        );
        self.order.push(name);
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
enum Child {
    Directory,
    File(Option<i64>),
}

impl Child {
    fn attributes(self) -> Option<stat> {
        let (mode, size) = match self {
            Self::Directory => (S_IFDIR | 0o555, 0),
            Self::File(Some(size)) => (S_IFREG | 0o444, size),
            Self::File(None) => return None,
        };
        // FUSE requires a fully initialized native struct stat.
        let mut s: stat = unsafe { std::mem::zeroed() };
        #[cfg(unix)]
        unsafe {
            s.st_uid = libc::getuid();
            s.st_gid = libc::getgid();
        }
        s.st_mode = mode;
        if volume().1 {
            s.st_mode |= 0o222;
        }
        s.st_nlink = 1;
        s.st_size = size;
        Some(s)
    }
}

struct Directory {
    path: String,
    children: Children,
    expires: Instant,
    cost: usize,
}
#[derive(Default)]
struct Listings {
    recent: VecDeque<Directory>,
    cost: usize,
}

impl Listings {
    fn reserve(&mut self, cost: usize, cap: usize) -> bool {
        if cost > cap {
            return false;
        }
        while self.cost + cost > cap || self.recent.len() >= 64 {
            self.cost -= self.recent.pop_front().unwrap().cost;
        }
        true
    }

    fn remember(&mut self, path: &str, children: Children, cost: usize, ttl_ms: usize) {
        self.cost += cost;
        self.recent.push_back(Directory {
            path: path.to_owned(),
            children,
            expires: Instant::now() + Duration::from_millis(ttl_ms as u64),
            cost,
        });
    }
    fn get(&mut self, path: &str) -> Option<&mut Children> {
        let now = Instant::now();
        let i = self.recent.iter().position(|d| d.path == path)?;
        let dir = self.recent.remove(i)?;
        if dir.expires <= now {
            self.cost -= dir.cost;
            return None;
        }
        self.recent.push_back(dir);
        Some(&mut self.recent.back_mut()?.children)
    }

    fn lookup(&mut self, path: &str, fetch: impl FnOnce() -> Result<Child>) -> Result<Child> {
        let (parent, name) = path.rsplit_once('/').context("Missing parent")?;
        let Some(children) = self.get(parent) else {
            return fetch();
        };
        let child = children.by_name.get_mut(name).context("Missing child")?;
        if *child == Child::File(None) {
            *child = fetch()?;
        }
        Ok(*child)
    }
}

thread_local! {
    static LISTINGS: RefCell<Listings> = RefCell::new(Listings::default());
}

extern "C" fn getattr(p: PathPtr, out: *mut stat) -> c_int {
    guarded(|| {
        let path = full(p)?;
        let child = if path.ends_with('/') {
            Child::Directory
        } else {
            LISTINGS.with_borrow_mut(|cache| {
                cache.lookup(&path, || {
                    let info = rpc("stat", p, json!({}))?;
                    if info["dir"] == true {
                        return Ok(Child::Directory);
                    }
                    let size = info["size"]
                        .as_i64()
                        .filter(|n| *n >= 0)
                        .context("Missing size")?;
                    Ok(Child::File(Some(size)))
                })
            })?
        };
        // The caller owns a writable stat for this callback.
        unsafe { out.write(child.attributes().context("Missing size")?) };
        Ok(0)
    })
}

fn emit(buf: Handle, fill: Fill, name: &str, child: Option<Child>, next: usize) -> Result<bool> {
    let name = CString::new(name)?;
    let attr = child.and_then(Child::attributes);
    let ptr = attr.as_ref().map_or(std::ptr::null(), std::ptr::from_ref);
    Ok(unsafe { fill(buf, name.as_ptr(), ptr, next.try_into()?) } == 0)
}

extern "C" fn readdir(p: PathPtr, buf: Handle, fill: Fill, offset: off_t, _fi: Handle) -> c_int {
    guarded(|| {
        let path = full(p)?;
        let key = path.trim_end_matches('/');
        let start = usize::try_from(offset)?;
        for (i, name) in [".", ".."].iter().enumerate().skip(start) {
            if !emit(buf, fill, name, None, i + 1)? {
                return Ok(0);
            }
        }
        let first = start.saturating_sub(2);
        let policy = crate::limits::volume();
        LISTINGS.with_borrow_mut(|cache| {
            if let Some(children) = cache.get(key) {
                for (i, name) in children.order.iter().enumerate().skip(first) {
                    if !emit(buf, fill, name, Some(children.by_name[name]), i + 3)? {
                        break;
                    }
                }
                return Ok(0);
            }
            let mut cost = 256 + key.len();
            let mut children = Children::default();
            let mut full_buffer = false;
            let mut keep = first == 0 && !volume().1 && cache.reserve(cost, policy.cache);
            let complete = ipc::pages(
                first,
                |offset| rpc("list", p, json!({"offset":offset})),
                |i, item| {
                    let (name, directory, size) = crate::tree::volume_entry(item)?;
                    let child = if directory {
                        Child::Directory
                    } else {
                        Child::File(size)
                    };
                    // The kernel buffer can fill in the middle of a page. Finish
                    // indexing only while the read-only snapshot fits the budget.
                    if !full_buffer {
                        full_buffer = !emit(buf, fill, name, Some(child), i + 3)?;
                    }
                    if keep {
                        cost += 192 + name.len();
                        keep = cache.reserve(cost, policy.cache);
                        if keep {
                            children.insert(name, child)?;
                        } else {
                            children = Children::default();
                        }
                    }
                    Ok(!full_buffer || keep)
                },
            )?;
            if keep && complete {
                cache.remember(key, children, cost, policy.ttl_ms);
            }
            Ok(0)
        })
    })
}
extern "C" fn read(p: PathPtr, buf: *mut u8, n: usize, offset: off_t, _fi: Handle) -> c_int {
    guarded(|| {
        let mut done = 0;
        while done < n {
            let len = (n - done).min(crate::limits::volume().chunk);
            let position = offset
                .checked_add(done as off_t)
                .context("Invalid offset")?;
            let result = rpc("read", p, json!({"length":len,"offset":position}))?;
            let bytes = BASE64.decode(result.as_str().context("Invalid read response")?)?;
            ensure!(bytes.len() <= len, "Oversized read");
            // The supplied buffer is writable for n bytes.
            unsafe { std::ptr::copy_nonoverlapping(bytes.as_ptr(), buf.add(done), bytes.len()) }
            done += bytes.len();
            if bytes.len() < len {
                break;
            }
        }
        Ok(done as c_int)
    })
}
extern "C" fn write(p: PathPtr, buf: *const u8, n: usize, offset: off_t, _fi: Handle) -> c_int {
    guarded(|| {
        let bytes = unsafe { std::slice::from_raw_parts(buf, n) };
        let mut position = offset;
        for block in bytes.chunks(crate::limits::volume().chunk) {
            rpc(
                "write",
                p,
                json!({"data":BASE64.encode(block),"offset":position}),
            )?;
            position = position
                .checked_add(block.len() as off_t)
                .context("Invalid offset")?;
        }
        Ok(n as c_int)
    })
}
extern "C" fn truncate(p: PathPtr, n: off_t) -> c_int {
    guarded(|| {
        rpc("truncate", p, json!({"size":n}))?;
        Ok(0)
    })
}
extern "C" fn mkdir(p: PathPtr, _mode: mode_t) -> c_int {
    guarded(|| {
        rpc("mkdir", p, json!({}))?;
        Ok(0)
    })
}
extern "C" fn create(p: PathPtr, _mode: mode_t, _fi: Handle) -> c_int {
    guarded(|| {
        rpc("create", p, json!({}))?;
        Ok(0)
    })
}
extern "C" fn unlink(p: PathPtr) -> c_int {
    guarded(|| {
        rpc("unlink", p, json!({}))?;
        Ok(0)
    })
}
extern "C" fn rmdir(p: PathPtr) -> c_int {
    guarded(|| {
        rpc("rmdir", p, json!({}))?;
        Ok(0)
    })
}
extern "C" fn rename(p: PathPtr, to: PathPtr) -> c_int {
    guarded(|| {
        rpc("rename", p, json!({"to":full(to)?}))?;
        Ok(0)
    })
}

// WinFsp requires open even for path-based reads. getattr already checked existence.
#[cfg(windows)]
extern "C" fn open(_path: PathPtr, _fi: Handle) -> c_int {
    0
}

pub(crate) fn operations() -> Operations {
    Operations {
        getattr,
        readlink_getdir_mknod: [None; 3],
        mkdir,
        unlink,
        rmdir,
        symlink: None,
        rename,
        link_chmod_chown: [None; 3],
        truncate,
        utime: None,
        #[cfg(unix)]
        open: None,
        #[cfg(windows)]
        open: Some(open),
        read,
        write,
        statfs_through_opendir: [None; 9],
        readdir,
        releasedir_through_access: [None; 5],
        create,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn authorized_children_follow_provider_order_and_cache_known_sizes() -> Result<()> {
        let mut children = Children::default();
        children.insert("sub", Child::Directory)?;
        children.insert("empty", Child::File(Some(0)))?;
        children.insert("a", Child::File(None))?;
        assert_eq!(&*children.order[0], "sub");
        let mut cache = Listings::default();
        cache.remember("/d", children, 900, 2000);
        assert_eq!(cache.lookup("/d/empty", || panic!())?, Child::File(Some(0)));
        assert_eq!(
            cache.lookup("/d/a", || Ok(Child::File(Some(12))))?,
            Child::File(Some(12))
        );
        assert_eq!(cache.lookup("/d/a", || panic!())?, Child::File(Some(12)));
        assert!(cache.lookup("/d/secret", || panic!()).is_err());
        Ok(())
    }

    #[test]
    fn expires_and_evicts_by_bytes_and_recent_use() {
        let mut cache = Listings::default();
        cache.remember("/a", Children::default(), 500, 5000);
        cache.remember("/b", Children::default(), 400, 5000);
        assert!(cache.get("/a").is_some());
        assert!(cache.reserve(500, 1000));
        assert!(cache.get("/b").is_none());
        assert_eq!(cache.cost, 500);
        assert!(!cache.reserve(1001, 1000));
        cache.remember("/c", Children::default(), 200, 0);
        assert!(cache.get("/c").is_none());
        assert_eq!(cache.cost, 500);
    }
}
