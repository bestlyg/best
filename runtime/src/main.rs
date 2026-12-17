//! One process per invocation or per explicitly retained Docker session. Stdout is reserved for the SDK's JSON line protocol.
use anyhow::{ensure, Context, Result};
use serde::Deserialize;
use serde_json::{json, Value};
use std::{
    collections::BTreeMap,
    env, fs,
    io::{self, BufRead, Seek, Write},
    path::PathBuf,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    time::{Duration, Instant},
};

#[cfg(unix)]
mod bridge;
mod docker_session;
#[cfg(unix)]
mod fuse;
mod fuse_ops;
mod ipc;
mod launch;
mod limits;
#[cfg(target_os = "linux")]
mod linux;
mod process;
#[cfg(any(windows, test))]
mod projection;
#[cfg(windows)]
mod projfs;
mod reclaim;
mod tree;
#[cfg(target_os = "macos")]
mod webdav;
#[cfg(windows)]
mod windows;
#[cfg(windows)]
mod winfsp;
mod workspace;

type Tree = BTreeMap<String, Option<String>>;
const PROTOCOL: u8 = 9;
const LIMIT: usize = 32 * 1024 * 1024;
#[derive(Deserialize)]
#[serde(tag = "mode", rename_all = "lowercase", deny_unknown_fields)]
enum Mount {
    Sync { files: Tree, writable: bool },
    Bind { source: PathBuf, writable: bool },
    Fuse { writable: bool },
    Webdav { writable: bool },
    Projfs { writable: bool },
}

impl Mount {
    fn writable(&self) -> bool {
        match self {
            Self::Sync { writable, .. }
            | Self::Bind { writable, .. }
            | Self::Fuse { writable }
            | Self::Webdav { writable }
            | Self::Projfs { writable } => *writable,
        }
    }
    fn source(&self) -> Option<&PathBuf> {
        match self {
            Self::Bind { source, .. } => Some(source),
            _ => None,
        }
    }
    fn files(&self) -> Option<&Tree> {
        match self {
            Self::Sync { files, .. } => Some(files),
            _ => None,
        }
    }
    fn live(&self) -> bool {
        matches!(
            self,
            Self::Fuse { .. } | Self::Webdav { .. } | Self::Projfs { .. }
        )
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Frame {
    protocol: u8,
    kind: String,
    backend: String,
    code: String,
    entry: Option<String>,
    cwd: Option<String>,
    stdin: Option<String>,
    #[serde(default)]
    argv: Vec<String>,
    #[serde(default)]
    command_files: BTreeMap<String, [String; 2]>,
    timeout: f64,
    max_output: usize,
    #[serde(default = "default_workspace_path")]
    workspace_path: String,
    #[serde(default = "default_temp_path")]
    temp_path: String,
    workspace_cache: Option<String>,
    #[serde(default)]
    purge_cache: bool,
    #[serde(default)]
    collect_on_failure: bool,
    #[serde(default)]
    limits: limits::Limits,
    #[serde(default)]
    env: BTreeMap<String, String>,
    mounts: BTreeMap<String, Mount>,
    commands: Vec<String>,
    deny_write: Vec<String>,
    #[serde(default)]
    runtime_paths: Vec<PathBuf>,
    image: Option<String>,
    python: Option<String>,
}

fn default_workspace_path() -> String {
    "/workspace".into()
}
fn default_temp_path() -> String {
    "/tmp".into()
}

fn valid_root(name: &str) -> bool {
    name.len() <= 255
        && tree::simple(name)
        && tree::windows_component(name).is_ok()
        && !"etc bin sbin usr lib lib64 var dev tmp proc home root opt sys run"
            .split_whitespace()
            .any(|x| x == name)
}

fn validate_env(vars: &BTreeMap<String, String>) -> Result<()> {
    const RESERVED: &str = "PATH HOME TMPDIR TEMP TMP LANG ENV BASH_ENV NODE_OPTIONS NODE_PATH
        NODE_EXTRA_CA_CERTS NODE_V8_COVERAGE NODE_COMPILE_CACHE NODE_REDIRECT_WARNINGS
        BASHOPTS SHELLOPTS IFS CDPATH GLOBIGNORE PWD OLDPWD SHLVL _";
    let mut size = 0;
    for (key, val) in vars {
        ensure!(
            key.starts_with(|c: char| c.is_ascii_alphabetic() || c == '_')
                && key.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'_')
                && !RESERVED.split_whitespace().any(|r| r == key)
                && !["BEST_SANDBOX_", "LD_", "DYLD_", "PYTHON"]
                    .iter()
                    .any(|p| key.starts_with(p))
                && !val.contains('\0'),
            "Invalid or reserved environment variable"
        );
        size += key.len() + val.len() + 2;
    }
    ensure!(size <= 65536, "Guest environment exceeds 64 KiB");
    Ok(())
}

impl Frame {
    fn workspace_name(&self) -> &str {
        self.workspace_path.trim_start_matches('/')
    }

    fn temp_name(&self) -> &str {
        self.temp_path.trim_start_matches('/')
    }

    // Native sandboxes do not virtualize the filesystem root. Only use the
    // validated single component under a Runner-owned, per-invocation parent.
    fn private_tmp(&self, root: &std::path::Path) -> PathBuf {
        root.join("scratch").join(self.temp_name())
    }

    fn binds(&self) -> impl Iterator<Item = (&String, &PathBuf)> {
        self.mounts
            .iter()
            .filter_map(|(k, v)| v.source().map(|source| (k, source)))
    }

    fn live(&self) -> impl Iterator<Item = (&String, &Mount)> {
        self.mounts.iter().filter(|(_, mount)| mount.live())
    }

    fn native_windows(&self) -> bool {
        matches!(self.backend.as_str(), "winfsp" | "projfs")
    }

    fn validate(&self) -> Result<()> {
        ensure!(self.protocol == PROTOCOL, "Unsupported Runner protocol");
        ensure!(
            self.workspace_path
                .strip_prefix('/')
                .is_some_and(valid_root)
                && (self.temp_path == "/tmp"
                    || self.temp_path.strip_prefix('/').is_some_and(valid_root))
                && self.workspace_path != self.temp_path,
            "Invalid workspace or temporary path"
        );
        ensure!(
            matches!(self.kind.as_str(), "bash" | "python" | "js" | "ts"),
            "Unknown runtime"
        );
        ensure!(
            self.timeout > 0.0 && self.timeout <= 3600.0 && (1..=LIMIT).contains(&self.max_output),
            "Invalid limits"
        );
        self.validate_limits()?;
        ensure!(
            self.runtime_paths.is_empty()
                || (self.backend == "macos" && self.runtime_paths.len() <= 32),
            "Unexpected runtime paths"
        );
        validate_env(&self.env)?;
        ensure!(
            self.argv.len() <= 256
                && self
                    .argv
                    .iter()
                    .all(|s| s.len() <= 8192 && !s.contains('\0'))
                && self.argv.iter().map(|s| s.len() + 1).sum::<usize>() <= 65536,
            "Invalid arguments"
        );
        if let Some(input) = &self.stdin {
            ensure!(input.len() <= 8 << 20, "Input too large");
            if self.entry.is_none() {
                ensure!(
                    self.code.len() <= 96 << 10 && !self.code.contains('\0'),
                    "Invalid inline script"
                );
            }
        }
        if let Some(path) = &self.cwd {
            let path = path.strip_prefix('/').context("Expected absolute cwd")?;
            tree::relative(path)?;
            let (mount, rel) = path.split_once('/').unwrap_or((path, ""));
            let directory = self
                .mounts
                .get(mount)
                .context("Unknown working directory")?;
            ensure!(
                rel.is_empty()
                    || directory
                        .files()
                        .is_none_or(|files| matches!(files.get(rel), Some(None))),
                "Expected directory"
            );
        }
        for (cmd, fields) in &self.command_files {
            ensure!(
                self.commands.contains(cmd)
                    && fields.iter().all(|s| s
                        .bytes()
                        .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-'))),
                "Invalid command file options"
            );
        }
        if let Some(entry) = &self.entry {
            ensure!(self.code.is_empty(), "File execution requires empty code");
            let path = entry.strip_prefix('/').context("Expected absolute entry")?;
            tree::relative(path)?;
            let (mount, rel) = path.split_once('/').context("Missing filename")?;
            let entry_mount = self.mounts.get(mount).context("Unknown entry mount")?;
            ensure!(
                entry_mount
                    .files()
                    .is_none_or(|files| matches!(files.get(rel), Some(Some(_)))),
                "Missing entry file"
            );
            let ext = rel.rsplit_once('.').context("Missing extension")?.1;
            ensure!(
                matches!(
                    (self.kind.as_str(), ext),
                    ("bash", "sh" | "bash")
                        | ("python", "py")
                        | ("js", "js" | "mjs" | "cjs")
                        | ("ts", "ts" | "mts" | "cts")
                ),
                "Incompatible entry extension"
            );
        }
        for (name, mount) in &self.mounts {
            ensure!(
                valid_root(name) && name != self.temp_name(),
                "Invalid mount"
            );
            ensure!(
                name != self.workspace_name() || mount.files().is_some(),
                "Workspace must use sync"
            );
            let source = match mount {
                Mount::Sync { .. } => continue,
                Mount::Webdav { writable } => {
                    ensure!(
                        self.backend == "macos" && !writable,
                        "WebDAV requires a read-only macOS volume"
                    );
                    continue;
                }
                Mount::Projfs { writable } => {
                    ensure!(
                        self.backend == "projfs" && !writable,
                        "ProjFS requires a read-only volume"
                    );
                    continue;
                }
                Mount::Fuse { writable } => {
                    ensure!(
                        matches!(self.backend.as_str(), "macos" | "linux" | "winfsp"),
                        "FUSE unavailable"
                    );
                    ensure!(
                        self.backend != "macos" || !writable,
                        "Writable service volumes require sync"
                    );
                    continue;
                }
                Mount::Bind { source, .. } => source,
            };
            ensure!(
                matches!(self.backend.as_str(), "linux" | "docker")
                    && source.is_absolute()
                    && source.parent().is_some()
                    && source.is_dir()
                    && source.canonicalize()? == *source,
                "Invalid local bind directory"
            );
            ensure!(
                !self
                    .deny_write
                    .iter()
                    .any(|p| p.starts_with(&format!("/{name}/"))
                        || (p == &format!("/{name}") && mount.writable())),
                "bind cannot filter paths"
            );
            for (other, path) in self.binds() {
                ensure!(
                    other == name || !path.starts_with(source),
                    "Overlapping bind directories"
                );
            }
            // Do not follow guest-controlled links when validating an entry on the host.
            for (path, directory) in [(&self.cwd, true), (&self.entry, false)] {
                if let Some(rel) = path
                    .as_ref()
                    .and_then(|p| p.strip_prefix(&format!("/{name}/")))
                {
                    let mut file = source.clone();
                    for part in rel.split('/') {
                        file.push(part);
                        ensure!(
                            !file.symlink_metadata()?.is_symlink(),
                            "Symlink in bind entry"
                        );
                    }
                    ensure!(
                        if directory {
                            file.is_dir()
                        } else {
                            file.is_file()
                        },
                        "Invalid bind entry"
                    );
                }
            }
        }
        for path in &self.deny_write {
            tree::relative(path.strip_prefix('/').context("Expected absolute path")?)?;
        }
        for name in &self.commands {
            ensure!(tree::simple(name) && name.len() <= 64, "Invalid command");
        }
        if self.backend == "docker" {
            ensure!(
                self.commands.is_empty(),
                "Docker does not support live callbacks"
            );
            let image = self.image.as_deref().context("Missing image")?;
            ensure!(
                image.starts_with(|c: char| c.is_ascii_alphanumeric())
                    && image
                        .bytes()
                        .all(|c| c.is_ascii_alphanumeric() || b"./_:@-".contains(&c)),
                "Invalid image"
            );
        } else if self.native_windows() {
            ensure!(
                self.commands.is_empty(),
                "Native Windows does not support host commands"
            );
            ensure!(
                cfg!(windows),
                "Native Windows backend requires a Windows host"
            );
            #[cfg(windows)]
            windows::validate(self)?;
        } else {
            ensure!(
                self.backend == env::consts::OS
                    && matches!(self.backend.as_str(), "macos" | "linux"),
                "Wrong host platform"
            );
        }
        Ok(())
    }
}

fn line(reader: impl BufRead, limit: u64) -> Result<Value> {
    let mut buf = Vec::new();
    reader.take(limit + 1).read_until(b'\n', &mut buf)?;
    ensure!(
        buf.len() <= limit as usize && buf.last() == Some(&b'\n'),
        "Invalid or oversized protocol frame"
    );
    Ok(serde_json::from_slice(&buf)?)
}
fn send(value: &Value) -> Result<()> {
    let mut out = io::stdout().lock();
    serde_json::to_writer(&mut out, value)?;
    out.write_all(b"\n")?;
    out.flush()?;
    Ok(())
}

impl Frame {
    // The script clock starts only after staging and mount setup. An
    // incremental transport receives phase boundaries before moving bodies.
    fn phase(&self, stage: &str) -> Result<()> {
        if self.workspace_cache.is_some() {
            ensure!(
                ipc::request(&json!({"op":"phase","stage":stage}))?["value"] == true,
                "Transfer phase rejected"
            );
        }
        Ok(())
    }
    fn start_script(&self) -> Result<Instant> {
        self.phase("execute")?;
        Ok(Instant::now() + Duration::from_secs_f64(self.timeout))
    }
}

fn execute(
    frame: Frame,
    stop: Arc<AtomicBool>,
    mut session: Option<&mut docker_session::Session>,
) -> Result<Value> {
    frame.validate()?;
    if session.is_none() {
        ensure!(
            limits::VOLUME_POLICY
                .set(frame.limits.volume_policy(frame.live().count()))
                .is_ok(),
            "Duplicate volume policy"
        );
    }
    // Serialize cache use and deletion, including against other Runner processes.
    let _cache_lease = frame
        .workspace_cache
        .as_deref()
        .map(workspace::lease)
        .transpose()?;
    if frame.purge_cache {
        return workspace::purge(frame.workspace_cache.as_deref().context("No cache id")?);
    }
    let deadline = Instant::now()
        + Duration::from_secs_f64(frame.timeout)
        + Duration::from_secs(frame.limits.transfer_seconds.unwrap_or(120));
    let _view_lease;
    let mut temporary_dir = None;
    let (root, reused) = if let Some(state) = session.as_deref_mut() {
        state.prepare(&frame)?
    } else {
        (
            temporary_dir
                .insert(temporary(&frame)?)
                .path()
                .canonicalize()?,
            false,
        )
    };
    // An external mount or Docker daemon can outlive a killed Runner. Never
    // recursively sweep such a directory on the strength of our lock alone.
    _view_lease = if frame.backend != "docker" && frame.live().next().is_none() {
        Some(reclaim::hold(&root)?)
    } else {
        None
    };
    ensure!(
        !frame.binds().any(|(_, p)| root.starts_with(p)),
        "bind would expose Runner files"
    );
    #[cfg(windows)]
    if frame.native_windows() {
        let result = windows::execute(&frame, &root, deadline, &stop);
        if frame.backend == "projfs" {
            // Hydrated contents are cached on NTFS. Do not report success
            // if the private view could not be removed after stopping ProjFS.
            temporary_dir
                .unwrap()
                .close()
                .context("Cannot clean up the ProjFS execution directory")?;
        }
        return result;
    }
    let view = root.join("view");
    fs::create_dir_all(&view)?;
    if frame.backend == "macos" {
        fs::create_dir_all(frame.private_tmp(&root))?;
    }
    for (name, mount) in &frame.mounts {
        if reused || mount.source().is_some() {
            continue;
        }
        let dest = view.join(name);
        fs::create_dir_all(&dest)?;
        if let Some(files) = mount.files() {
            frame.stage(name, &dest, files)?;
        }
    }
    #[cfg(unix)]
    let mut mounts = Vec::new();
    #[cfg(target_os = "macos")]
    let mut dav_mounts = Vec::new();
    #[cfg(unix)]
    {
        if !frame.commands.is_empty() {
            bridge::commands(&root, &frame.commands, &frame.command_files)?;
        }
        for (name, mount) in frame.live() {
            #[cfg(target_os = "macos")]
            if matches!(mount, Mount::Webdav { .. }) {
                dav_mounts.push(webdav::Mount::start(
                    &view.join(name),
                    name,
                    deadline,
                    stop.clone(),
                )?);
                continue;
            }
            mounts.push(fuse::Mount::start(
                &view.join(name),
                mount.writable(),
                deadline,
                &stop,
            )?);
        }
    }
    let input = if frame.entry.is_some() && frame.stdin.is_none() {
        std::process::Stdio::null()
    } else {
        let mut code = tempfile::tempfile()?;
        code.write_all(frame.stdin.as_ref().unwrap_or(&frame.code).as_bytes())?;
        code.rewind()?;
        code.into()
    };
    let id = session
        .as_deref_mut()
        .map(|state| state.start(&frame, &root))
        .transpose()?;
    let mut launch = launch::prepare(&frame, &root, id)?;
    #[cfg(unix)]
    limits::apply(&mut launch.command, &frame);
    ensure!(!stop.load(Ordering::Relaxed), "Cancelled");
    let output = process::run(
        launch.command.stdin(input),
        frame.max_output,
        frame.limits.stderr_bytes,
        frame.start_script()?,
        &stop,
    )?;
    if let Some(state) = session.as_deref_mut() {
        state.after_command(&output)?;
    }
    frame.phase("collect")?;
    #[cfg(unix)]
    for mount in mounts.iter_mut().rev() {
        mount.close()?;
    }
    #[cfg(target_os = "macos")]
    for mount in dav_mounts.iter_mut().rev() {
        mount.close()?;
    }
    let result = frame.finish(&view, output)?;
    if let Some(state) = session {
        state.record(&result)?;
    }
    Ok(result)
}

fn temporary(frame: &Frame) -> Result<tempfile::TempDir> {
    let mut temp = tempfile::Builder::new();
    temp.prefix("bs-");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        temp.permissions(fs::Permissions::from_mode(0o700));
    }
    let parent = if cfg!(target_os = "macos") && frame.backend == "docker" {
        PathBuf::from(env::var_os("HOME").context("Missing HOME")?)
    } else {
        env::temp_dir()
    };
    let root = if frame.backend == "docker" || frame.live().next().is_some() {
        parent
    } else {
        reclaim::root(&parent)?
    };
    Ok(temp.tempdir_in(root)?)
}

fn check_wsl2(release: &str, backend: &str) -> Result<()> {
    let name = release.trim().to_ascii_lowercase();
    ensure!(
        backend == "linux" && name.contains("microsoft") && name.contains("wsl2"),
        "Expected a WSL2 distribution with the Microsoft WSL2 kernel"
    );
    Ok(())
}

fn main() -> Result<()> {
    #[cfg(unix)]
    match env::args().nth(1).as_deref() {
        Some("--client") => return bridge::client(),
        Some("--mount") => return fuse::serve(),
        _ => {}
    }
    if env::args_os().nth(1).as_deref() == Some(std::ffi::OsStr::new("--version")) {
        println!("best-sandbox-runner {}", env!("CARGO_PKG_VERSION"));
        return Ok(());
    }
    let stop = Arc::new(AtomicBool::new(false));
    #[cfg(unix)]
    for sig in [libc::SIGTERM, libc::SIGINT, libc::SIGHUP] {
        signal_hook::flag::register(sig, stop.clone())?;
    }
    if env::args().nth(1).as_deref() == Some("--docker-session") {
        return docker_session::serve(stop);
    }
    let wsl = env::args_os().nth(1).as_deref() == Some(std::ffi::OsStr::new("--wsl2"));
    let frame: Frame = serde_json::from_value(line(io::stdin().lock(), 64 * 1024 * 1024)?)?;
    ensure!(
        frame.binds().next().is_none() || env::args().nth(1).as_deref() == Some("--local-bind"),
        "Local bind transport required"
    );
    if wsl {
        check_wsl2(
            &fs::read_to_string("/proc/sys/kernel/osrelease").context("WSL2 kernel required")?,
            &frame.backend,
        )?;
    }
    if wsl || frame.native_windows() || frame.live().any(|(_, m)| matches!(m, Mount::Webdav { .. }))
    {
        ipc::watch(stop.clone());
    }
    let output = execute(frame, stop, None)?;
    send(&json!({"result":output}))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn frame(kind: &str) -> Frame {
        serde_json::from_value(json!({
            "protocol":PROTOCOL,"kind":kind,"backend":"docker","image":"local",
            "code":"","timeout":1,"maxOutput":32,"commands":[],
            "mounts":{"workspace":{"mode":"sync","files":{},"writable":true}},"denyWrite":[]
        }))
        .unwrap()
    }

    #[test]
    fn bind_checks_whole_directory_authority_and_entry_paths() {
        let temp = tempfile::tempdir().unwrap();
        let source = temp.path().canonicalize().unwrap();
        fs::write(source.join("main.sh"), "true").unwrap();
        let mut f = frame("bash");
        f.mounts.insert(
            "project".into(),
            Mount::Bind {
                source: source.clone(),
                writable: false,
            },
        );
        f.entry = Some("/project/main.sh".into());
        f.validate().unwrap();
        f.deny_write.push("/project/private".into());
        assert!(f.validate().is_err());
        f.deny_write.clear();
        f.mounts.insert(
            "workspace".into(),
            Mount::Bind {
                source: source.clone(),
                writable: false,
            },
        );
        assert!(f.validate().is_err());
        f.mounts.remove("workspace");
        f.cwd = Some("/project/main.sh".into());
        assert!(f.validate().is_err());
        #[cfg(unix)]
        {
            f.cwd = None;
            std::os::unix::fs::symlink("main.sh", source.join("linked.sh")).unwrap();
            f.entry = Some("/project/linked.sh".into());
            assert!(f.validate().is_err());
        }
    }

    #[test]
    fn wsl_requires_a_linux_frame_and_wsl2_kernel() {
        let release = "6.6.87.2-microsoft-standard-WSL2\n";
        assert!(check_wsl2(release, "linux").is_ok());
        assert!(check_wsl2(release, "docker").is_err());
        assert!(check_wsl2("4.4.0-19041-Microsoft", "linux").is_err());
        assert!(check_wsl2("6.8.0-generic", "linux").is_err());
    }

    #[test]
    fn reject_inconsistent_mounts_before_launch() {
        for bad in [
            json!({"mode":"sync","writable":true}),
            json!({"mode":"sync","writable":false,"files":{},"source":"/tmp"}),
            json!({"mode":"bind","files":{},"source":"/tmp","writable":true}),
            json!({"mode":"projfs","writable":false,"files":{}}),
            json!({"mode":"unknown","writable":true}),
        ] {
            assert!(serde_json::from_value::<Mount>(bad).is_err());
        }
        let mut f = frame("bash");
        for mode in ["webdav", "projfs", "fuse"] {
            f.mounts.insert(
                "input".into(),
                serde_json::from_value(json!({"mode":mode,"writable":false})).unwrap(),
            );
            assert!(f.validate().is_err());
        }
        f.backend = "projfs".into();
        f.mounts
            .insert("input".into(), Mount::Projfs { writable: true });
        assert!(f.validate().unwrap_err().to_string().contains("read-only"));
        f.mounts
            .insert("input".into(), Mount::Projfs { writable: false });
        assert_eq!(f.validate().is_ok(), cfg!(windows));
        f.commands.push("demo".into());
        assert!(f
            .validate()
            .unwrap_err()
            .to_string()
            .contains("host commands"));
    }

    #[test]
    fn configured_roots_are_disjoint_and_never_host_paths() {
        let mut f = frame("bash");
        f.workspace_path = "/project".into();
        f.temp_path = "/scratch".into();
        let data = f.mounts.remove("workspace").unwrap();
        f.mounts.insert("project".into(), data);
        f.validate().unwrap();
        let dir = tempfile::tempdir().unwrap();
        assert!(f.private_tmp(dir.path()).starts_with(dir.path()));
        fs::create_dir_all(dir.path().join("view/project")).unwrap();
        let command = launch::docker(&f, dir.path(), "test", true).unwrap();
        let args: Vec<_> = command.get_args().map(|s| s.to_str().unwrap()).collect();
        assert!(args.contains(&"TMPDIR=/scratch"));
        assert!(args.contains(&"BEST_SANDBOX_WORKSPACE=/project"));
        assert!(args
            .iter()
            .any(|s| s.starts_with("/scratch:rw,nosuid,nodev,size=")));
        for path in [
            "", "/", "local", "/a/b", "//etc", "/var", "/nul", "/../x", "/A", "/project",
        ] {
            f.temp_path = path.into();
            assert!(f.validate().is_err(), "{path}");
        }
        f.temp_path = "/scratch".into();
        f.workspace_path = "/tmp".into();
        assert!(f.validate().is_err());
        f.workspace_path = "/data".into();
        f.temp_path = "/project".into();
        assert!(f.validate().is_err());
    }

    #[test]
    fn one_protocol_for_all_runtimes() {
        for kind in ["bash", "python", "js", "ts"] {
            let mut f = frame(kind);
            f.validate().unwrap();
            for version in [PROTOCOL - 1, PROTOCOL + 1] {
                f.protocol = version;
                assert!(f.validate().is_err());
            }
        }
        assert!(frame("unknown").validate().is_err());
    }

    #[test]
    fn file_protocol_requires_a_matching_visible_file() {
        let mut f = frame("ts");
        f.mounts.insert(
            "workspace".into(),
            Mount::Sync {
                files: Tree::from([("my main.ts".into(), Some(String::new()))]),
                writable: true,
            },
        );
        for path in [
            "workspace/main.ts",
            "/workspace/../main.ts",
            "/missing/a.ts",
            "/workspace/a.ts",
        ] {
            f.entry = Some(path.to_owned());
            assert!(f.validate().is_err());
        }
        f.entry = Some("/workspace/my main.ts".into());
        f.validate().unwrap();
        f.kind = "js".into();
        assert!(f.validate().is_err());
        f.kind = "ts".into();
        f.protocol = PROTOCOL - 1;
        assert!(f.validate().is_err());
    }

    #[test]
    fn validate_frame_before_staging() {
        let mut cfg = frame("bash");
        cfg.mounts
            .insert("../bad".into(), Mount::Fuse { writable: false });
        assert!(cfg.validate().is_err());
        for name in [
            "PATH",
            "NODE_OPTIONS",
            "PYTHONHOME",
            "BEST_SANDBOX_X",
            "LD_PRELOAD",
            "7abc",
            "A=B",
        ] {
            assert!(validate_env(&BTreeMap::from([(name.to_owned(), "x".into())])).is_err());
        }
        assert!(validate_env(&BTreeMap::from([("LABEL".into(), "数".repeat(22000))])).is_err());
        assert!(line(&b"{}\n"[..], 2).is_err());
        assert!(line(&b"{}"[..], 10).is_err());
    }

    #[test]
    fn staging_round_trip_and_unsafe_names() {
        let dir = tempfile::tempdir().unwrap();
        let tree = Tree::from([
            ("sub".into(), None),
            ("sub/data".into(), Some("AP8=".into())),
            ("empty".into(), Some("".into())),
        ]);
        tree::stage(dir.path(), &tree).unwrap();
        assert_eq!(tree::collect(dir.path()).unwrap(), tree);
        for name in ["../x", "/x", "dir/./x", "a//b", "dir\\x", "hidden\0file"] {
            assert!(tree::relative(name).is_err());
        }
        #[cfg(unix)]
        {
            fs::hard_link(dir.path().join("empty"), dir.path().join("alias")).unwrap();
            assert!(tree::collect(dir.path()).is_err());
        }
    }

    #[cfg(unix)]
    #[test]
    fn collect_rejects_links() {
        let dir = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink("missing", dir.path().join("link")).unwrap();
        assert!(tree::collect(dir.path()).is_err());
    }
}
