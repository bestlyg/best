//! WinFsp 2.x high-level FUSE ABI. One runner invocation owns all its mounts.
//! The SDK ships no driver or DLL. Only load the machine-wide installation.
use crate::fuse_ops::{operations, Operations};
use anyhow::{ensure, Context, Result};
use libloading::Library;
use std::{
    ffi::{c_char, c_void, CString, OsString},
    fs::OpenOptions,
    mem::size_of,
    os::windows::{ffi::OsStringExt, fs::OpenOptionsExt},
    path::{Path, PathBuf},
    ptr::null_mut,
    sync::{
        atomic::{AtomicBool, Ordering},
        OnceLock,
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use windows_sys::{
    core::w,
    Win32::{Storage::FileSystem::FILE_FLAG_BACKUP_SEMANTICS, System::Registry::*},
};

pub const S_IFDIR: u32 = 0o040000;
pub const S_IFREG: u32 = 0o100000;
pub const ENOENT: i32 = 2;

// WinFsp inc/fuse/winfsp_fuse.h uses Cygwin-compatible types even on MSVC.
#[repr(C)]
pub struct Stat {
    dev: u32,
    ino: u64,
    pub st_mode: u32,
    pub st_nlink: u16,
    uid: u32,
    gid: u32,
    rdev: u32,
    pub st_size: i64,
    times: [[i64; 2]; 3],
    blksize: i32,
    blocks: i64,
    birth: [i64; 2],
}
const _: () = assert!(size_of::<Stat>() == 128 && std::mem::offset_of!(Stat, st_size) == 40);

type Ptr = *mut c_void;
#[repr(C)]
struct Args {
    argc: i32,
    argv: *mut *mut c_char,
    allocated: i32,
}
#[repr(C)]
struct FuseContext {
    fuse: Ptr,
    uid: u32,
    gid: u32,
    pid: i32,
    private_data: Ptr,
    umask: u32,
}
#[repr(C)]
struct Env {
    platform: u32,
    alloc: unsafe extern "C" fn(usize) -> Ptr,
    free: unsafe extern "C" fn(Ptr),
    daemonize: extern "C" fn(i32) -> i32,
    signals: extern "C" fn(Ptr) -> i32,
    unused: [usize; 4],
}
extern "C" {
    fn malloc(size: usize) -> Ptr;
    fn free(ptr: Ptr);
}
extern "C" fn foreground(_: i32) -> i32 {
    0
}
extern "C" fn signals(_: Ptr) -> i32 {
    0
}
static ENV: Env = Env {
    platform: b'W' as u32,
    alloc: malloc,
    free,
    daemonize: foreground,
    signals,
    unused: [0; 4],
};
type EnvPtr = *const Env;
struct Api {
    _lib: Library,
    mount: unsafe extern "C" fn(EnvPtr, *const c_char, *mut Args) -> Ptr,
    unmount: unsafe extern "C" fn(EnvPtr, *const c_char, Ptr),
    create: unsafe extern "C" fn(EnvPtr, Ptr, *mut Args, *const Operations, usize, Ptr) -> Ptr,
    destroy: unsafe extern "C" fn(EnvPtr, Ptr),
    run: unsafe extern "C" fn(EnvPtr, Ptr) -> i32,
    exit: unsafe extern "C" fn(EnvPtr, Ptr),
    context: unsafe extern "C" fn(EnvPtr) -> *const FuseContext,
    free_args: unsafe extern "C" fn(EnvPtr, *mut Args),
}
static API: OnceLock<Api> = OnceLock::new();
static VOLUMES: OnceLock<Vec<(String, bool)>> = OnceLock::new();

pub fn initialize(volumes: Vec<(String, bool)>) -> Result<()> {
    if volumes.is_empty() {
        return Ok(());
    }
    let mut dir = [0u16; 1024];
    let mut length = size_of::<[u16; 1024]>() as u32;
    // The official installer writes the 32-bit machine registry view.
    let status = unsafe {
        RegGetValueW(
            HKEY_LOCAL_MACHINE,
            w!("SOFTWARE\\WinFsp"),
            w!("InstallDir"),
            RRF_RT_REG_SZ | RRF_SUBKEY_WOW6432KEY,
            null_mut(),
            dir.as_mut_ptr().cast(),
            &mut length,
        )
    };
    ensure!(
        status == 0 && length > 2,
        "Install WinFsp 2.x to use live Windows volumes"
    );
    let base = PathBuf::from(OsString::from_wide(&dir[..length as usize / 2 - 1]));
    ensure!(base.is_absolute(), "Invalid WinFsp installation directory");
    let file = match std::env::consts::ARCH {
        "x86_64" => "winfsp-x64.dll",
        "aarch64" => "winfsp-a64.dll",
        _ => anyhow::bail!("WinFsp requires 64-bit Windows"),
    };
    // Function pointers use the published FSP_FUSE_API signatures. API keeps
    // the module loaded until every callback and dispatcher has terminated.
    let api = unsafe {
        let lib = Library::new(base.join("bin").join(file)).context("Cannot load WinFsp")?;
        Api {
            mount: *lib.get(b"fsp_fuse_mount\0")?,
            unmount: *lib.get(b"fsp_fuse_unmount\0")?,
            create: *lib.get(b"fsp_fuse_new\0")?,
            destroy: *lib.get(b"fsp_fuse_destroy\0")?,
            run: *lib.get(b"fsp_fuse_loop\0")?,
            exit: *lib.get(b"fsp_fuse_exit\0")?,
            context: *lib.get(b"fsp_fuse_get_context\0")?,
            free_args: *lib.get(b"fsp_fuse_opt_free_args\0")?,
            _lib: lib,
        }
    };
    ensure!(
        API.set(api).is_ok() && VOLUMES.set(volumes).is_ok(),
        "WinFsp already initialized"
    );
    Ok(())
}

pub fn volume() -> &'static (String, bool) {
    // WinFsp sets a thread-local context during each operation. The nonzero
    // private_data value is a one-based index, never a dereferenced pointer.
    let ctx = unsafe { (API.get().unwrap().context)(&ENV).as_ref() }.expect("No FUSE context");
    &VOLUMES.get().unwrap()[(ctx.private_data as usize) - 1]
}

pub struct Mount {
    channel: Ptr,
    handle: Ptr,
    path: CString,
    worker: Option<JoinHandle<i32>>,
}
impl Mount {
    pub fn start(
        path: &Path,
        index: usize,
        security: &str,
        deadline: Instant,
        stop: &AtomicBool,
    ) -> Result<Self> {
        let api = API.get().unwrap();
        let target = CString::new(path.to_str().context("Invalid WinFsp mount path")?)?;
        let options = format!("uid=-1,gid=-1,FileInfoTimeout=0,FileSecurity={security}");
        let args = ["best-sandbox", "-o", &options].map(|s| CString::new(s).unwrap());
        let mut argv = args
            .iter()
            .map(|a| a.as_ptr().cast_mut())
            .collect::<Vec<_>>();
        argv.push(null_mut());
        let mut params = Args {
            argc: 3,
            argv: argv.as_mut_ptr(),
            allocated: 0,
        };
        // The library copies the operation table and settings during new().
        // Channel and filesystem stay alive until the dispatcher has joined.
        let (channel, handle) = unsafe {
            let ch = (api.mount)(&ENV, target.as_ptr(), &mut params);
            ensure!(!ch.is_null(), "Cannot create WinFsp channel");
            let fs = (api.create)(
                &ENV,
                ch,
                &mut params,
                &operations(),
                size_of::<Operations>(),
                (index + 1) as Ptr,
            );
            (api.free_args)(&ENV, &mut params);
            if fs.is_null() {
                (api.unmount)(&ENV, target.as_ptr(), ch);
                anyhow::bail!("WinFsp rejected the mount. Check the driver and NTFS directory")
            }
            (ch, fs)
        };
        let mut mount = Self {
            channel,
            handle,
            path: target,
            worker: None,
        };
        let address = handle as usize;
        mount.worker =
            Some(thread::Builder::new().spawn(move || unsafe { (api.run)(&ENV, address as Ptr) })?);
        let until = deadline.min(Instant::now() + Duration::from_secs(8));
        loop {
            ensure!(
                !mount.worker.as_ref().unwrap().is_finished(),
                "WinFsp dispatcher stopped"
            );
            ensure!(
                !stop.load(Ordering::Relaxed) && Instant::now() < until,
                "WinFsp mount cancelled or timed out"
            );
            // A mount-point directory may exist before its reparse point is ready.
            if path.symlink_metadata().is_ok_and(|m| {
                use std::os::windows::fs::MetadataExt;
                m.file_attributes()
                    & windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_REPARSE_POINT
                    != 0
            }) && OpenOptions::new()
                .read(true)
                .custom_flags(FILE_FLAG_BACKUP_SEMANTICS)
                .open(path)
                .is_ok()
            {
                return Ok(mount);
            }
            thread::sleep(Duration::from_millis(30));
        }
    }

    pub fn close(&mut self) -> Result<()> {
        if let Some(worker) = self.worker.take() {
            let api = API.get().unwrap();
            let failed = worker.is_finished();
            unsafe { (api.exit)(&ENV, self.handle) };
            ensure!(
                worker.join().ok() == Some(0) && !failed,
                "WinFsp dispatcher failed"
            );
        }
        Ok(())
    }
}
impl Drop for Mount {
    fn drop(&mut self) {
        let _ = self.close();
        let api = API.get().unwrap();
        unsafe {
            (api.destroy)(&ENV, self.handle);
            (api.unmount)(&ENV, self.path.as_ptr(), self.channel);
        }
    }
}
