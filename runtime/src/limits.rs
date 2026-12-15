use crate::Frame;
use anyhow::{ensure, Result};
use serde::Deserialize;

#[derive(Default, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Limits {
    pub cpu_seconds: Option<u64>,
    pub memory_bytes: Option<u64>,
    pub processes: Option<u32>,
    pub file_bytes: Option<u64>,
    pub scratch_bytes: Option<u64>,
    pub workspace_bytes: Option<u64>,
    pub files: Option<usize>,
    timeout: Option<u64>,
    output_bytes: Option<usize>,
    pub stderr_bytes: Option<usize>,
    pub transfer_seconds: Option<u64>,
}

impl Frame {
    pub fn validate_limits(&self) -> Result<()> {
        let x = &self.limits;
        ensure!(
            x.cpu_seconds.is_none_or(|n| (1..=3600).contains(&n))
                && x.memory_bytes.is_none_or(|n| (1..=1 << 40).contains(&n))
                && x.processes.is_none_or(|n| (1..=65535).contains(&n))
                && x.scratch_bytes.is_none_or(|n| (1..=1 << 40).contains(&n))
                && x.file_bytes.is_none_or(|n| (1..=1 << 40).contains(&n))
                && x.files.is_none_or(|n| (1..=4096).contains(&n))
                && x.workspace_bytes
                    .is_none_or(|n| (1..=256 << 20).contains(&n))
                && x.timeout
                    .is_none_or(|n| (1..=3600).contains(&n) && self.timeout <= n as f64)
                && x.stderr_bytes.is_none_or(|n| (1..=32 << 20).contains(&n))
                && x.transfer_seconds.is_none_or(|n| (1..=3600).contains(&n))
                && x.output_bytes
                    .is_none_or(|n| (1..=32 << 20).contains(&n) && self.max_output <= n),
            "Invalid resource limits"
        );
        ensure!(
            self.backend != "macos" || (x.memory_bytes.is_none() && x.processes.is_none()),
            "macOS cannot enforce memory or process limits"
        );
        ensure!(
            x.scratch_bytes.is_none() || matches!(self.backend.as_str(), "docker" | "linux"),
            "Backend cannot enforce scratch limit"
        );
        ensure!(
            !self.native_windows() || x.file_bytes.is_none(),
            "Native Windows cannot enforce a per-file limit"
        );
        Ok(())
    }
    pub fn max_files(&self) -> usize {
        self.limits.files.unwrap_or(4096)
    }
    pub fn max_file_bytes(&self) -> u64 {
        self.limits.file_bytes.unwrap_or(64 << 20).min(64 << 20)
    }
    pub fn max_workspace_bytes(&self) -> u64 {
        self.limits.workspace_bytes.unwrap_or(256 << 20)
    }
}

#[cfg(unix)]
pub fn apply(cmd: &mut std::process::Command, frame: &Frame) {
    use std::os::unix::process::CommandExt;
    if frame.backend == "docker" {
        return;
    }
    let x = &frame.limits;
    let limits = [
        (libc::RLIMIT_CPU, x.cpu_seconds),
        (libc::RLIMIT_FSIZE, x.file_bytes),
        (libc::RLIMIT_AS, x.memory_bytes),
        (libc::RLIMIT_NPROC, x.processes.map(u64::from)),
    ];
    // No allocation, locks or other non-async-signal-safe operations after fork.
    unsafe {
        cmd.pre_exec(move || {
            for (kind, value) in limits {
                if let Some(n) = value {
                    let mut cap = libc::rlimit {
                        rlim_cur: n,
                        rlim_max: n,
                    };
                    if libc::getrlimit(kind, &mut cap) != 0 {
                        return Err(std::io::Error::last_os_error());
                    }
                    cap.rlim_cur = cap.rlim_cur.min(n);
                    cap.rlim_max = cap.rlim_max.min(n);
                    if libc::setrlimit(kind, &cap) != 0 {
                        return Err(std::io::Error::last_os_error());
                    }
                }
            }
            Ok(())
        });
    }
}
