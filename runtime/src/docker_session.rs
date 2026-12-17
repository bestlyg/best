//! One private container per open SDK handle. Only tmpfs and explicit bind
//! mounts can retain changes. The SDK remains authoritative for staged data.
use crate::{execute, ipc, launch, limits::Limits, send, temporary, Frame};
use anyhow::{ensure, Context, Result};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    path::{Path, PathBuf},
    process::Stdio,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
};

#[derive(PartialEq)]
struct Settings {
    image: String,
    workspace_path: String,
    temp_path: String,
    limits: Limits,
    mounts: BTreeMap<String, (bool, [u8; 32])>,
    cache: Option<String>,
}

// Hash the protocol tree, not host files. On macOS VM shares a host-side
// unlink/recreate can leave the container using a stale directory entry.
fn digest(tree: &impl serde::Serialize) -> Result<[u8; 32]> {
    let mut hash = Sha256::new();
    serde_json::to_writer(&mut hash, tree)?;
    Ok(hash.finalize().into())
}

impl Settings {
    fn new(frame: &Frame) -> Result<Self> {
        let mut mounts = BTreeMap::new();
        for (name, mount) in &frame.mounts {
            let fingerprint = match mount {
                crate::Mount::Sync { files, .. } => digest(files)?,
                crate::Mount::Bind { source, .. } => {
                    #[cfg(unix)]
                    let identity = {
                        use std::os::unix::fs::MetadataExt;
                        let stat = source.metadata()?;
                        (stat.dev(), stat.ino())
                    };
                    #[cfg(not(unix))]
                    let identity = ();
                    digest(&(source, identity))?
                }
                _ => anyhow::bail!("Unsupported Docker mount"),
            };
            mounts.insert(name.clone(), (mount.writable(), fingerprint));
        }
        Ok(Self {
            workspace_path: frame.workspace_path.clone(),
            temp_path: frame.temp_path.clone(),
            image: frame.image.clone().context("Missing image")?,
            limits: frame.limits.clone(),
            mounts,
            cache: frame.workspace_cache.clone(),
        })
    }
}

#[derive(Default)]
pub struct Session {
    id: Option<String>,
    view: Option<(Settings, tempfile::TempDir)>,
}

impl Session {
    fn remove(&mut self) -> Result<()> {
        if let Some(id) = &self.id {
            let result = launch::docker_cli()
                .args(["rm", "-f", id])
                .stdin(Stdio::null())
                .output()?;
            ensure!(
                result.status.success()
                    || String::from_utf8_lossy(&result.stderr).contains("No such container"),
                "Docker cleanup failed"
            );
            self.id = None;
        }
        Ok(())
    }

    pub fn prepare(&mut self, frame: &Frame) -> Result<(PathBuf, bool)> {
        let settings = Settings::new(frame)?;
        if self.id.is_none()
            || self
                .view
                .as_ref()
                .is_none_or(|(current, _)| *current != settings)
        {
            self.remove()?;
            self.view = Some((settings, temporary(frame)?));
        }
        let root = self.view.as_ref().unwrap().1.path().canonicalize()?;
        Ok((root, self.id.is_some()))
    }

    pub fn record(&mut self, result: &Value) -> Result<()> {
        if self.id.is_none() {
            self.view = None;
            return Ok(());
        }
        if let Some((settings, _)) = &mut self.view {
            for (name, tree) in result["trees"]
                .as_object()
                .context("Missing output trees")?
            {
                settings
                    .mounts
                    .get_mut(name)
                    .context("Unknown output mount")?
                    .1 = digest(tree)?;
            }
        }
        Ok(())
    }

    pub fn start(&mut self, frame: &Frame, root: &Path) -> Result<&str> {
        if self.id.is_none() {
            let name = launch::docker_name(root);
            let output = launch::docker(frame, root, &name, true)?
                .args([
                    "--entrypoint",
                    "/bin/sleep",
                    frame.image.as_ref().unwrap(),
                    "86400",
                ])
                .stdin(Stdio::null())
                .output()?;
            ensure!(
                output.status.success(),
                "Cannot start Docker session: {}",
                String::from_utf8_lossy(&output.stderr)
                    .chars()
                    .take(300)
                    .collect::<String>()
            );
            let id = String::from_utf8(output.stdout)?.trim().to_owned();
            ensure!(
                id.len() == 64 && id.bytes().all(|b| b.is_ascii_hexdigit()),
                "Invalid Docker container ID"
            );
            self.id = Some(id);
        }
        Ok(self.id.as_deref().unwrap())
    }

    pub fn after_command(&mut self, output: &Value) -> Result<()> {
        // Killing the local exec CLI does not stop processes inside Docker.
        // Do not collect a view until only our idle PID 1 remains, or rm -f
        // confirms the entire container is gone.
        if output["exitCode"] == 0 {
            let top = launch::docker_cli()
                .args(["top", self.id.as_ref().unwrap(), "-eo", "pid"])
                .stdin(Stdio::null())
                .output()?;
            if top.status.success() && String::from_utf8_lossy(&top.stdout).lines().count() == 2 {
                return Ok(());
            }
        }
        self.remove()
    }
}
impl Drop for Session {
    fn drop(&mut self) {
        let _ = self.remove();
    }
}

pub fn serve(stop: Arc<AtomicBool>) -> Result<()> {
    let mut state = Session::default();
    ipc::watch_frames(stop.clone(), 64 * 1024 * 1024);
    while let Some(message) = ipc::next_frame() {
        let frame: Frame = serde_json::from_value(message)?;
        ensure!(frame.backend == "docker", "Expected a Docker frame");
        if stop.load(Ordering::Relaxed) {
            break;
        }
        let output = execute(frame, stop.clone(), Some(&mut state))?;
        send(&json!({"result":output}))?;
    }
    state.remove()
}
