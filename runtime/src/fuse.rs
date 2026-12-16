//! Load the FUSE 2 high-level ABI only in a dedicated, single-threaded mount
//! process. Staged execution needs neither a FUSE installation nor a Python VM.
use crate::{
    fuse_ops::{operations, Operations, VOLUME},
    ipc, line,
};
use anyhow::{ensure, Context, Result};
use libc::{c_char, c_int, c_void};
use std::{
    env,
    ffi::CString,
    io::{BufReader, Write},
    os::unix::fs::MetadataExt,
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::atomic::{AtomicBool, Ordering},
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
            .arg(serde_json::to_string(&crate::limits::volume())?)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        let mut rx = BufReader::new(worker.stdout.take().unwrap());
        let mut tx = worker.stdin.take().unwrap();
        thread::spawn(move || {
            while let Ok(frame) = line(&mut rx, 4 * 1024 * 1024) {
                let Ok(reply) = ipc::request(&frame) else {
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

pub fn serve() -> Result<()> {
    let path = env::args().nth(2).context("Missing mount")?;
    let mode = env::args().nth(3).context("Missing mount mode")?;
    let policy = serde_json::from_str(&env::args().nth(4).context("Missing volume policy")?)?;
    ensure!(
        crate::limits::VOLUME_POLICY.set(policy).is_ok(),
        "Duplicate volume policy"
    );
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
    let ops = operations();
    type Main = unsafe extern "C" fn(
        c_int,
        *mut *mut c_char,
        *const Operations,
        usize,
        *mut c_void,
    ) -> c_int;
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
