//! Load the FUSE 2 high-level ABI only in a dedicated, single-threaded mount
//! process. Staged execution needs neither a FUSE installation nor a Python VM.
use crate::{bridge, line};
use anyhow::{ensure, Context, Result};
use base64::{engine::general_purpose::STANDARD as BASE64, Engine};
use libc::{c_char, c_int, c_void, mode_t, off_t, stat};
use serde_json::{json, Value};
use std::{
    env,
    ffi::{CStr, CString},
    io::{BufReader, Write},
    os::unix::fs::MetadataExt,
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        OnceLock,
    },
    thread,
    time::{Duration, Instant},
};

pub struct Mount {
    path: PathBuf,
    worker: Child,
    device: u64,
}
impl Mount {
    pub fn start(
        path: &Path,
        writable: bool,
        deadline: Instant,
        stop: &AtomicBool,
    ) -> Result<Self> {
        let device = path.metadata()?.dev();
        let mut worker = Command::new(env::current_exe()?)
            .arg("--mount")
            .arg(path)
            .arg(if writable { "rw" } else { "ro" })
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        let mut rx = BufReader::new(worker.stdout.take().unwrap());
        let mut tx = worker.stdin.take().unwrap();
        thread::spawn(move || {
            while let Ok(frame) = line(&mut rx, 4 * 1024 * 1024) {
                let Ok(reply) = bridge::request(&frame) else {
                    break;
                };
                if writeln!(tx, "{reply}").is_err() {
                    break;
                }
            }
        });
        let mut mount = Self {
            path: path.to_owned(),
            worker,
            device,
        };
        let until = deadline.min(Instant::now() + Duration::from_secs(8));
        loop {
            ensure!(mount.worker.try_wait()?.is_none(), "FUSE unavailable");
            if path.metadata()?.dev() != device {
                return Ok(mount);
            }
            ensure!(
                !stop.load(Ordering::Relaxed) && Instant::now() < until,
                "FUSE mount timeout"
            );
            thread::sleep(Duration::from_millis(30));
        }
    }
    pub fn close(&mut self) -> Result<()> {
        if self.path.metadata().is_ok_and(|x| x.dev() != self.device) {
            let status = if cfg!(target_os = "macos") {
                Command::new("/sbin/umount").arg(&self.path).status()?
            } else {
                Command::new("fusermount")
                    .arg("-u")
                    .arg(&self.path)
                    .status()
                    .or_else(|_| {
                        Command::new("fusermount3")
                            .arg("-u")
                            .arg(&self.path)
                            .status()
                    })?
            };
            ensure!(status.success(), "Could not unmount FUSE volume");
        }
        if self.worker.try_wait()?.is_none() {
            let _ = self.worker.kill();
        }
        self.worker.wait()?;
        Ok(())
    }
}
impl Drop for Mount {
    fn drop(&mut self) {
        if self.close().is_err() {
            let _ = self.worker.kill();
            let _ = self.worker.wait();
        }
    }
}

type PathPtr = *const c_char;
type Handle = *mut c_void;
type Fill = unsafe extern "C" fn(Handle, PathPtr, *const stat, off_t) -> c_int;
// Prefix of libfuse 2.9 struct fuse_operations through create. The ABI accepts
// a size argument so no assumptions about platform-specific trailing fields
// are needed. Unused function slots are null.
type Empty = Option<extern "C" fn()>;
#[repr(C)]
struct Operations {
    getattr: extern "C" fn(PathPtr, *mut stat) -> c_int,
    readlink_getdir_mknod: [Empty; 3],
    mkdir: extern "C" fn(PathPtr, mode_t) -> c_int,
    unlink: extern "C" fn(PathPtr) -> c_int,
    rmdir: extern "C" fn(PathPtr) -> c_int,
    symlink: Empty,
    rename: extern "C" fn(PathPtr, PathPtr) -> c_int,
    link_chmod_chown: [Empty; 3],
    truncate: extern "C" fn(PathPtr, off_t) -> c_int,
    utime_open: [Empty; 2],
    read: extern "C" fn(PathPtr, *mut u8, usize, off_t, Handle) -> c_int,
    write: extern "C" fn(PathPtr, *const u8, usize, off_t, Handle) -> c_int,
    statfs_through_opendir: [Empty; 9],
    readdir: extern "C" fn(PathPtr, Handle, Fill, off_t, Handle) -> c_int,
    releasedir_through_access: [Empty; 5],
    create: extern "C" fn(PathPtr, mode_t, Handle) -> c_int,
}

static VOLUME: OnceLock<(String, bool)> = OnceLock::new();
fn full(path: PathPtr) -> Result<String> {
    // libfuse supplies a NUL-terminated path valid for this callback.
    let p = unsafe { CStr::from_ptr(path) }.to_str()?;
    Ok(format!("{}{p}", VOLUME.get().unwrap().0))
}
fn rpc(method: &str, path: PathPtr, mut data: Value) -> Result<Value> {
    data["op"] = json!("volume");
    data["method"] = json!(method);
    data["path"] = json!(full(path)?);
    let mut reply = bridge::request(&data)?;
    ensure!(reply.get("value").is_some(), "Volume request refused");
    Ok(reply["value"].take())
}
fn guarded(f: impl FnOnce() -> Result<c_int>) -> c_int {
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(f))
        .ok()
        .and_then(Result::ok)
        .unwrap_or(-libc::ENOENT)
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
            s.st_uid = libc::getuid();
            s.st_gid = libc::getgid();
            s.st_nlink = 1;
            s.st_mode = if info["dir"] == true {
                libc::S_IFDIR | 0o555
            } else {
                libc::S_IFREG | 0o444
            };
            if VOLUME.get().unwrap().1 {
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

pub fn serve() -> Result<()> {
    let path = env::args().nth(2).context("Missing mount")?;
    let mode = env::args().nth(3).context("Missing mount mode")?;
    let name = Path::new(&path)
        .file_name()
        .and_then(|s| s.to_str())
        .context("Invalid mount")?;
    VOLUME.set((format!("/{name}"), mode == "rw")).unwrap();
    let mut opts = format!("{mode},attr_timeout=0,entry_timeout=0");
    let library = if cfg!(target_os = "macos") {
        opts += ",backend=fskit,local,nobrowse";
        "/usr/local/lib/libfuse.2.dylib"
    } else {
        "libfuse.so.2"
    };
    let args = ["best-sandbox-runner", "-f", "-s", "-o", &opts, &path]
        .into_iter()
        .map(CString::new)
        .collect::<std::result::Result<Vec<_>, _>>()?;
    let mut argv: Vec<_> = args.iter().map(|s| s.as_ptr() as *mut c_char).collect();
    argv.push(std::ptr::null_mut());
    let ops = Operations {
        getattr,
        readlink_getdir_mknod: [None; 3],
        mkdir,
        unlink,
        rmdir,
        symlink: None,
        rename,
        link_chmod_chown: [None; 3],
        truncate,
        utime_open: [None; 2],
        read,
        write,
        statfs_through_opendir: [None; 9],
        readdir,
        releasedir_through_access: [None; 5],
        create,
    };
    type Main =
        unsafe extern "C" fn(c_int, *mut *mut c_char, *const Operations, usize, Handle) -> c_int;
    // The library and argv strings outlive the blocking FUSE main loop.
    unsafe {
        let lib = libloading::Library::new(library)?;
        let start = lib.get::<Main>(b"fuse_main_real\0")?;
        ensure!(
            start(
                args.len() as c_int,
                argv.as_mut_ptr(),
                &ops,
                std::mem::size_of::<Operations>(),
                std::ptr::null_mut()
            ) == 0,
            "FUSE mount failed"
        );
    }
    Ok(())
}
