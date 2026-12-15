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
extern "C" fn getattr(p: PathPtr, out: *mut stat) -> c_int {
    guarded(|| {
        let info = if unsafe { CStr::from_ptr(p) }.to_bytes() == b"/" {
            json!({"dir":true})
        } else {
            rpc("stat", p, json!({}))?
        };
        // FUSE owns out and expects a fully initialized native struct stat.
        unsafe {
            let mut s: stat = std::mem::zeroed();
            #[cfg(unix)]
            {
                s.st_uid = libc::getuid();
                s.st_gid = libc::getgid();
            }
            s.st_nlink = 1;
            s.st_mode = if info["dir"] == true {
                S_IFDIR | 0o555
            } else {
                S_IFREG | 0o444
            };
            if volume().1 {
                s.st_mode |= 0o222;
            }
            s.st_size = info["size"].as_i64().unwrap_or(0);
            out.write(s);
        }
        Ok(0)
    })
}
extern "C" fn readdir(p: PathPtr, buf: Handle, fill: Fill, _offset: off_t, _fi: Handle) -> c_int {
    guarded(|| {
        let names: Vec<String> = serde_json::from_value(rpc("list", p, json!({}))?)?;
        #[cfg(windows)]
        for name in &names {
            crate::tree::windows_component(name.trim_end_matches('/'))?;
        }
        for name in [".", ".."]
            .into_iter()
            .chain(names.iter().map(|s| s.trim_end_matches('/')))
        {
            let c = CString::new(name)?;
            if unsafe { fill(buf, c.as_ptr(), std::ptr::null(), 0) } != 0 {
                break;
            }
        }
        Ok(0)
    })
}
extern "C" fn read(p: PathPtr, buf: *mut u8, n: usize, offset: off_t, _fi: Handle) -> c_int {
    guarded(|| {
        let result = rpc("read", p, json!({"length":n,"offset":offset}))?;
        let bytes = BASE64.decode(result.as_str().context("Invalid read response")?)?;
        ensure!(bytes.len() <= n, "Oversized read");
        // buf has n writable bytes for the lifetime of the call.
        unsafe {
            std::ptr::copy_nonoverlapping(bytes.as_ptr(), buf, bytes.len());
        }
        Ok(bytes.len() as c_int)
    })
}
extern "C" fn write(p: PathPtr, buf: *const u8, n: usize, offset: off_t, _fi: Handle) -> c_int {
    guarded(|| {
        let bytes = unsafe { std::slice::from_raw_parts(buf, n) };
        rpc(
            "write",
            p,
            json!({"data":BASE64.encode(bytes),"offset":offset}),
        )?;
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
