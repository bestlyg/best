use crate::Frame;
use anyhow::{ensure, Result};
use serde::Deserialize;

#[derive(Default, Deserialize, Clone, PartialEq)]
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
    pub process_cache_bytes: Option<usize>,
    pub execution_cache_bytes: Option<usize>,
    pub runner_cache_bytes: Option<usize>,
    pub cache_ttl_ms: Option<usize>,
    pub io_concurrency: Option<usize>,
    pub io_inflight_bytes: Option<usize>,
    pub io_chunk_bytes: Option<usize>,
    pub volume_fallback_bytes: Option<usize>,
    pub directory_page_entries: Option<usize>,
    pub volume_operations: Option<usize>,
    pub volume_entries: Option<usize>,
}

/// The runner processes one frame. Unix FUSE children inherit their share
/// through the private worker argv, WinFsp has one event loop per mount.
#[derive(Clone, Copy, serde::Serialize, Deserialize)]
pub struct VolumePolicy {
    pub cache: usize,
    pub ttl_ms: usize,
    pub chunk: usize,
    pub page: usize,
    pub entries: usize,
}

pub static VOLUME_POLICY: std::sync::OnceLock<VolumePolicy> = std::sync::OnceLock::new();

pub fn volume() -> VolumePolicy {
    *VOLUME_POLICY.get().expect("Missing volume policy")
}

impl Limits {
    pub fn volume_policy(&self, mounts: usize) -> VolumePolicy {
        VolumePolicy {
            cache: self.runner_cache_bytes.unwrap_or(8 << 20) / mounts.max(1),
            ttl_ms: self.cache_ttl_ms.unwrap_or(2000),
            chunk: self
                .io_chunk_bytes
                .unwrap_or(256 << 10)
                .min(self.io_inflight_bytes.unwrap_or(32 << 20)),
            page: self.directory_page_entries.unwrap_or(256),
            entries: self.volume_entries.unwrap_or(100000),
        }
    }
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
                && x.process_cache_bytes
                    .is_none_or(|n| (1..=1073741824).contains(&n))
                && x.execution_cache_bytes
                    .is_none_or(|n| (1..=1073741824).contains(&n))
                && x.runner_cache_bytes
                    .is_none_or(|n| (1..=268435456).contains(&n))
                && x.cache_ttl_ms.is_none_or(|n| (1..=60000).contains(&n))
                && x.io_concurrency.is_none_or(|n| (1..=128).contains(&n))
                && x.io_inflight_bytes
                    .is_none_or(|n| (1..=1073741824).contains(&n))
                && x.io_chunk_bytes.is_none_or(|n| (1..=1048576).contains(&n))
                && x.volume_fallback_bytes
                    .is_none_or(|n| (1..=67108864).contains(&n))
                && x.directory_page_entries
                    .is_none_or(|n| (1..=4096).contains(&n))
                && x.volume_operations
                    .is_none_or(|n| (1..=10000000).contains(&n))
                && x.volume_entries.is_none_or(|n| (1..=1000000).contains(&n))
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

#[test]
fn live_limits_are_shared_across_mounts() {
    let default = Limits::default().volume_policy(4);
    assert_eq!(
        (
            default.cache,
            default.chunk,
            default.page,
            default.entries,
            default.ttl_ms
        ),
        (2 << 20, 256 << 10, 256, 100000, 2000)
    );
    let custom: Limits = serde_json::from_value(serde_json::json!({
        "runnerCacheBytes": 901,"ioChunkBytes": 4096,"ioInflightBytes": 1024,
        "directoryPageEntries": 13,"volumeEntries": 444, "cacheTtlMs": 120
    }))
    .unwrap();
    let policy = custom.volume_policy(3);
    assert_eq!(
        (
            policy.cache,
            policy.chunk,
            policy.page,
            policy.entries,
            policy.ttl_ms
        ),
        (300, 1024, 13, 444, 120)
    );
}
