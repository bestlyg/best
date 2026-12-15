use anyhow::{ensure, Result};
use serde_json::{json, Value};
use std::{
    io::{self, Read},
    process::{Child, Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc::{sync_channel, RecvTimeoutError, SyncSender},
    },
    thread,
    time::{Duration, Instant},
};

// A bounded channel prevents fast producers from allocating beyond the output
// budget while the main loop is checking the deadline or cancellation flag.
type Chunk = (usize, io::Result<Vec<u8>>);
fn drain(mut stream: impl Read + Send + 'static, index: usize, tx: SyncSender<Chunk>) {
    thread::spawn(move || loop {
        let mut buf = vec![0; 16384];
        let read = match stream.read(&mut buf) {
            #[cfg(windows)]
            Err(e) if e.kind() == io::ErrorKind::BrokenPipe => Ok(0),
            other => other,
        };
        let done = !matches!(read,Ok(n) if n>0);
        if tx
            .send((
                index,
                read.map(|n| {
                    buf.truncate(n);
                    buf
                }),
            ))
            .is_err()
            || done
        {
            break;
        }
    });
}

struct Guest(Child);
impl Drop for Guest {
    fn drop(&mut self) {
        #[cfg(unix)]
        // The executable starts in its own process group. Reap descendants too
        // when the interpreter exits without waiting for them.
        unsafe {
            libc::kill(-(self.0.id() as i32), libc::SIGKILL);
        }
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

pub fn run(
    cmd: &mut Command,
    limit: usize,
    stderr_limit: Option<usize>,
    deadline: Instant,
    stop: &AtomicBool,
) -> Result<Value> {
    #[cfg(unix)]
    {
        use std::os::unix::process::CommandExt;
        cmd.process_group(0);
    }
    let mut guest = Guest(cmd.stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()?);
    let out = guest.0.stdout.take().unwrap();
    let err = guest.0.stderr.take().unwrap();
    capture(out, err, limit, stderr_limit, deadline, stop, || {
        let Some(s) = guest.0.try_wait()? else {
            return Ok(None);
        };
        #[cfg(unix)]
        {
            use std::os::unix::process::ExitStatusExt;
            Ok(Some(s.code().unwrap_or_else(|| -s.signal().unwrap_or(1))))
        }
        #[cfg(not(unix))]
        Ok(Some(s.code().unwrap_or(1)))
    })
}

pub fn capture(
    out: impl Read + Send + 'static,
    err: impl Read + Send + 'static,
    mut limit: usize,
    mut stderr_limit: Option<usize>,
    deadline: Instant,
    stop: &AtomicBool,
    mut poll: impl FnMut() -> Result<Option<i32>>,
) -> Result<Value> {
    let (tx, rx) = sync_channel(4);
    drain(out, 0, tx.clone());
    drain(err, 1, tx);
    let mut buffers = [vec![], vec![]];
    let mut closed = 0;
    let mut timeout = false;
    let mut overflow = false;
    let status = loop {
        ensure!(!stop.load(Ordering::Relaxed), "Cancelled");
        let remaining = deadline.saturating_duration_since(Instant::now());
        if remaining.is_zero() {
            buffers[1] = b"Timeout".to_vec();
            timeout = true;
            break 124;
        }
        let wait = remaining.min(Duration::from_millis(10));
        if closed == 2 {
            if let Some(code) = poll()? {
                break code;
            }
            thread::sleep(wait);
            continue;
        }
        match rx.recv_timeout(wait) {
            Ok((index, result)) => {
                let bytes = result?;
                if bytes.is_empty() {
                    closed += 1;
                }
                let budget = if index == 1 {
                    stderr_limit.as_mut().unwrap_or(&mut limit)
                } else {
                    &mut limit
                };
                if bytes.len() > *budget {
                    buffers[1] = b"Output limit exceeded".to_vec();
                    overflow = true;
                    break 1;
                }
                *budget -= bytes.len();
                buffers[index].extend(bytes);
            }
            Err(RecvTimeoutError::Timeout) => continue,
            Err(RecvTimeoutError::Disconnected) => anyhow::bail!("Output pipe disconnected"),
        }
    };
    Ok(
        json!({"stdout":String::from_utf8_lossy(&buffers[0]),"stderr":String::from_utf8_lossy(&buffers[1]),"exitCode":status,"timedOut":timeout,"outputLimited":overflow}),
    )
}
