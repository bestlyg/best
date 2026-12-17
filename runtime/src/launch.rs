use crate::{Frame, WORKSPACE};
use anyhow::{ensure, Context, Result};
#[cfg(unix)]
use std::fs;
use std::{
    env,
    path::{Path, PathBuf},
    process::{Command, Stdio},
};

// Linux namespaces and containers have a private filesystem root.
const GUEST_TMP: &str = "/tmp";

pub struct Launch {
    pub command: Command,
    container: Option<String>,
}
impl Drop for Launch {
    fn drop(&mut self) {
        if let Some(name) = &self.container {
            let _ = Command::new("docker")
                .args(["rm", "-f", name])
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .status();
        }
    }
}

pub(crate) fn resolve(program: &str) -> Option<PathBuf> {
    let path = Path::new(program);
    if path.is_absolute() {
        return path.canonicalize().ok();
    }
    env::split_paths(&env::var_os("PATH")?)
        .filter(|p| p.is_absolute())
        .map(|p| p.join(program))
        .find(|p| p.is_file())?
        .canonicalize()
        .ok()
}
fn macos(
    frame: &Frame,
    root: &Path,
    node: Option<&Path>,
    python: Option<&Path>,
) -> Result<Command> {
    let view = root.join("view");
    let tmp = root.join("tmp");
    let bin = root.join("bin");
    let q = |p: &Path| serde_json::to_string(p).unwrap();
    let mut profile = String::from(
        r#"(version 1)
(deny default)
(allow file-read* (literal "/"))
(allow process-exec process-fork sysctl-read file-read-metadata)
(allow signal (target same-sandbox))
(allow file-write* (literal "/dev/null"))
"#,
    );
    for folder in [
        "/bin",
        "/sbin",
        "/usr/bin",
        "/usr/lib",
        "/usr/share",
        "/System",
        "/Library/Apple",
        "/dev/null",
        "/dev/random",
        "/dev/urandom",
        "/private/etc",
        "/private/var/db/timezone",
    ] {
        profile += &format!("(allow file-read* (subpath {}))\n", q(Path::new(folder)));
    }
    for path in &frame.runtime_paths {
        ensure!(path.is_absolute(), "Expected absolute runtime path");
        let canonical = path
            .canonicalize()
            .context("Runtime dependency unavailable")?;
        ensure!(
            canonical.parent().is_some() && (canonical.is_file() || canonical.is_dir()),
            "Expected a runtime file or directory"
        );
        let kind = if canonical.is_dir() {
            "subpath"
        } else {
            "literal"
        };
        profile += &format!("(allow file-read* ({kind} {}))\n", q(&canonical));
    }
    for p in [&view, &tmp, &bin] {
        profile += &format!("(allow file-read* (subpath {}))\n", q(p));
    }
    let mut search = vec![bin.clone()];
    if let Some(exe) = python {
        let dir = exe.parent().context("Invalid Python interpreter")?;
        // Grant only the interpreter's installation, never a project or home directory.
        ensure!(
            dir.ends_with("bin"),
            "Expected a Python installation bin directory"
        );
        let prefix = dir.parent().context("Invalid Python installation")?;
        if prefix != Path::new("/") && prefix != Path::new("/usr") {
            // Do not expose an entire prefix such as /usr/local or $HOME.
            for path in [dir.to_owned(), prefix.join("lib")] {
                profile += &format!("(allow file-read* (subpath {}))\n", q(&path));
            }
            // Framework builds load libpython from the version directory.
            if prefix
                .parent()
                .is_some_and(|p| p.ends_with("Python.framework/Versions"))
            {
                profile += &format!(
                    "(allow file-read* (literal {}))\n",
                    q(&prefix.join("Python"))
                );
                profile += &format!(
                    "(allow file-read* (subpath {}))\n",
                    q(&prefix.join("Resources"))
                );
            }
        }
        search.push(dir.to_owned());
    }
    if let Some(exe) = node {
        profile += &format!("(allow file-read* (literal {}))\n", q(exe));
    }
    if !frame.commands.is_empty() {
        profile += &format!(
            "(allow network-outbound (remote unix-socket (path {})))\n",
            q(&bin.join("host.sock"))
        );
    }
    profile += &format!("(allow file-write* (subpath {}))\n", q(&tmp));
    for (name, _) in frame.mounts.iter().filter(|(_, m)| m.writable()) {
        profile += &format!("(allow file-write* (subpath {}))\n", q(&view.join(name)));
    }
    for path in &frame.deny_write {
        profile += &format!(
            "(deny file-write* (subpath {}))\n",
            q(&view.join(&path[1..]))
        );
    }
    search.extend([PathBuf::from("/usr/bin"), PathBuf::from("/bin")]);
    let mut cmd = Command::new("/usr/bin/sandbox-exec");
    cmd.env_clear()
        .current_dir(view.join(frame.cwd.as_deref().unwrap_or("/").trim_start_matches('/')))
        .env("LANG", "C.UTF-8")
        .env("HOME", &tmp)
        .env("TMPDIR", &tmp)
        .env("TEMP", &tmp)
        .env("TMP", &tmp)
        .env("PATH", env::join_paths(search)?)
        .env("BEST_SANDBOX_WORKSPACE", view.join(WORKSPACE))
        .arg("-p")
        .arg(profile);
    if !frame.env.is_empty() {
        cmd.arg("/usr/bin/env");
        for (k, v) in &frame.env {
            cmd.arg(format!("{k}={v}"));
        }
    }
    Ok(cmd)
}

fn linux(frame: &Frame, root: &Path, node: Option<&Path>) -> Result<Command> {
    let mut cmd = Command::new(resolve("bwrap").context("Bubblewrap required")?);
    cmd.env_clear()
        .current_dir(root.join("view"))
        .env("HOME", GUEST_TMP)
        .env("TMPDIR", GUEST_TMP)
        .env("TMP", GUEST_TMP)
        .env("TEMP", GUEST_TMP)
        .env("LANG", "C.UTF-8")
        .env("PATH", "/run/best/bin:/usr/local/bin:/usr/bin:/bin")
        .env("BEST_SANDBOX_WORKSPACE", format!("/{WORKSPACE}"))
        .args([
            "--unshare-all",
            "--die-with-parent",
            "--new-session",
            "--cap-drop",
            "ALL",
            "--dev",
            "/dev",
            "--proc",
            "/proc",
            "--remount-ro",
            "/proc",
        ]);
    if let Some(n) = frame.limits.scratch_bytes {
        cmd.arg("--size").arg(n.to_string());
    }
    cmd.arg("--tmpfs").arg(GUEST_TMP);
    // The external owner is unchanged, including for FUSE mounted by the runner.
    cmd.args(["--unshare-user", "--uid", "65534", "--gid", "65534"]);
    #[cfg(target_os = "linux")]
    crate::linux::restrict(&mut cmd)?;
    for p in [
        "/usr",
        "/bin",
        "/lib",
        "/lib64",
        "/sbin",
        "/etc/ld.so.cache",
        "/etc/alternatives",
        "/etc/fonts",
        "/etc/libreoffice",
    ] {
        if Path::new(p).exists() {
            cmd.args(["--ro-bind", p, p]);
        }
    }
    for (name, mount) in &frame.mounts {
        cmd.arg(if mount.writable() {
            "--bind"
        } else {
            "--ro-bind"
        })
        .arg(
            mount
                .source()
                .cloned()
                .unwrap_or_else(|| root.join("view").join(name)),
        )
        .arg(format!("/{name}"));
    }
    if let Some(exe) = node {
        cmd.arg("--ro-bind").arg(exe).arg("/run/best/node");
    }
    if !frame.commands.is_empty() {
        cmd.arg("--ro-bind")
            .arg(root.join("bin"))
            .arg("/run/best/bin");
    }
    for (k, v) in &frame.env {
        cmd.args(["--setenv", k, v]);
    }
    cmd.args([
        "--remount-ro",
        "/",
        "--chdir",
        frame.cwd.as_deref().unwrap_or("/"),
        "--",
    ]);
    Ok(cmd)
}

#[cfg(unix)]
fn writable(dir: &Path) -> Result<()> {
    use std::os::unix::fs::PermissionsExt;
    fs::set_permissions(dir, fs::Permissions::from_mode(0o777))?;
    for file in fs::read_dir(dir)? {
        let p = file?.path();
        if p.is_dir() {
            writable(&p)?;
        } else {
            fs::set_permissions(p, fs::Permissions::from_mode(0o666))?;
        }
    }
    Ok(())
}

pub(crate) fn docker_cli() -> Command {
    let mut cmd = Command::new("docker");
    cmd.env_clear();
    for key in [
        "PATH",
        "HOME",
        "DOCKER_HOST",
        "DOCKER_CONTEXT",
        "DOCKER_CONFIG",
        "USERPROFILE",
        "SYSTEMROOT",
    ] {
        if let Some(val) = env::var_os(key) {
            cmd.env(key, val);
        }
    }
    cmd
}

pub(crate) fn docker(frame: &Frame, root: &Path, name: &str, session: bool) -> Result<Command> {
    let mut cmd = docker_cli();
    let user = String::from("65534:65534");
    #[cfg(unix)]
    let user = {
        let (uid, gid) = unsafe { (libc::geteuid(), libc::getegid()) };
        if frame.binds().next().is_some() && uid != 0 && gid != 0 {
            format!("{uid}:{gid}")
        } else {
            user
        }
    };
    cmd.args([
        "run",
        if session { "-d" } else { "-i" },
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--read-only",
        "--network=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        &format!("--pids-limit={}", frame.limits.processes.unwrap_or(96)),
        &format!("--memory={}", frame.limits.memory_bytes.unwrap_or(1 << 30)),
        "--tmpfs",
        &format!(
            "{}:rw,nosuid,nodev,size={}",
            GUEST_TMP,
            frame.limits.scratch_bytes.unwrap_or(64 << 20)
        ),
        "--user",
        &user,
        "-e",
        &format!("BEST_SANDBOX_WORKSPACE=/{WORKSPACE}"),
    ]);
    for key in ["HOME", "TMPDIR", "TMP", "TEMP"] {
        cmd.arg("-e").arg(format!("{key}={GUEST_TMP}"));
    }
    for (name, value) in [
        ("cpu", frame.limits.cpu_seconds),
        ("fsize", frame.limits.file_bytes),
    ] {
        if let Some(n) = value {
            cmd.arg("--ulimit").arg(format!("{name}={n}:{n}"));
        }
    }
    for (key, mount) in &frame.mounts {
        let direct = mount.source();
        let p = direct
            .cloned()
            .unwrap_or_else(|| root.join("view").join(key));
        let write = mount.writable();
        #[cfg(unix)]
        if write && direct.is_none() {
            writable(&p)?;
        }
        let source = p
            .to_str()
            .context("Invalid mount path")?
            .trim_start_matches(r"\\?\");
        ensure!(
            !source.contains([',', '"', '\n', '\r']),
            "Invalid Docker mount path"
        );
        cmd.arg("--mount").arg(format!(
            "type=bind,source={source},target=/{key}{}{}",
            if write { "" } else { ",readonly" },
            if direct.is_some() {
                ",bind-recursive=disabled"
            } else {
                ""
            }
        ));
    }
    Ok(cmd)
}

pub(crate) fn docker_name(root: &Path) -> String {
    format!(
        "best-{}-{}",
        std::process::id(),
        root.file_name().unwrap().to_string_lossy()
    )
}

pub fn prepare(frame: &Frame, root: &Path, session_id: Option<&str>) -> Result<Launch> {
    let container = frame.backend == "docker";
    let mac = frame.backend == "macos";
    let mut node = None;
    let python = if mac && !matches!(frame.kind.as_str(), "ts" | "js") {
        // A Python shim outside an installation's bin directory must not
        // prevent a standalone Bash task from starting.
        resolve(frame.python.as_deref().unwrap_or("python3")).filter(|p| {
            frame.kind == "python" || p.parent().is_some_and(|dir| dir.ends_with("bin"))
        })
    } else {
        None
    };
    let (binary, flags): (PathBuf, &[&str]) = match frame.kind.as_str() {
        "bash" => ("/bin/bash".into(), &["--noprofile", "--norc", "-s"]),
        "python" => {
            let bin = if mac {
                python
                    .clone()
                    .context("Python requires a Python interpreter")?
            } else {
                "python3".into()
            };
            (bin, &["-I", "-B", "-"])
        }
        "js" | "ts" => {
            let bin = if container {
                "node".into()
            } else {
                let exe = resolve("node")
                    .context("JavaScript and TypeScript require node on the runner PATH")?;
                node = Some(exe.clone());
                if mac {
                    exe
                } else {
                    "/run/best/node".into()
                }
            };
            let flags: &[&str] = if frame.kind == "ts" {
                &[
                    "--no-global-search-paths",
                    "--experimental-strip-types",
                    "--input-type=module-typescript",
                    "-",
                ]
            } else {
                &["--no-global-search-paths", "--input-type=module", "-"]
            };
            (bin, flags)
        }
        _ => anyhow::bail!("Unknown runtime"),
    };
    let mut name = None;
    let mut command = match frame.backend.as_str() {
        "macos" => macos(frame, root, node.as_deref(), python.as_deref())?,
        "linux" => linux(frame, root, node.as_deref())?,
        "docker" => {
            let mut cmd = if session_id.is_some() {
                let mut exec = docker_cli();
                exec.args(["exec", "-i"]);
                exec
            } else {
                let id = docker_name(root);
                let run = docker(frame, root, &id, false)?;
                name = Some(id);
                run
            };
            for (k, v) in &frame.env {
                cmd.arg("--env").arg(format!("{k}={v}"));
            }
            cmd.args([
                "--workdir",
                frame.cwd.as_deref().unwrap_or("/"),
                session_id.unwrap_or("--entrypoint"),
            ]);
            cmd
        }
        _ => anyhow::bail!("Unknown platform"),
    };
    command.arg(binary);
    if container && session_id.is_none() {
        command.arg(frame.image.as_ref().unwrap());
    }
    script_args(&mut command, frame, flags)?;
    Ok(Launch {
        command,
        container: name,
    })
}

pub(crate) fn script_args(command: &mut Command, frame: &Frame, flags: &[&str]) -> Result<()> {
    if let Some(entry) = &frame.entry {
        // Always pass the path as a single argument relative to the execution root.
        // Python isolated mode omits the script directory. Add only that directory
        // so sibling imports work without adding the entire working directory.
        let file_flags: &[&str] = match frame.kind.as_str() {
            "bash" => &["--noprofile", "--norc", "--"],
            "python" => &[
                "-I",
                "-B",
                "-c",
                concat!(
                    "import os, runpy, sys\n",
                    "sys.argv.pop(0)\n",
                    "path = os.path.abspath(sys.argv[0])\n",
                    "sys.path.insert(0, os.path.dirname(path))\n",
                    "runpy.run_path(path, run_name='__main__')"
                ),
            ],
            "ts" => &["--no-global-search-paths", "--experimental-strip-types"],
            "js" => &["--no-global-search-paths"],
            _ => anyhow::bail!("Unknown runtime"),
        };
        let depth = frame
            .cwd
            .as_deref()
            .map_or(0, |path| path.matches('/').count());
        command
            .args(file_flags)
            .arg(format!("{}.{entry}", "../".repeat(depth)));
    } else if frame.stdin.is_some() {
        // Keep inline source separate from the program's standard input.
        command.args(&flags[..flags.len() - 1]);
        match frame.kind.as_str() {
            "bash" => {
                command.arg("-c").arg(&frame.code).arg("bash");
            }
            "python" => {
                command.arg("-c").arg(&frame.code);
            }
            _ => {
                command.arg("--eval").arg(&frame.code).arg("--");
            }
        }
    } else {
        command.args(flags);
        if frame.kind == "bash" {
            command.arg("--");
        }
    }
    command.args(&frame.argv);
    Ok(())
}
