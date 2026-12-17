//! Native Windows execution. ProjFS and WinFsp supply files only. AppContainer and
//! an atomic job assignment are mandatory even when there are no live mounts.
use crate::{launch, process, projfs, tree, winfsp, Frame};
use anyhow::{ensure, Context, Result};
use serde_json::Value;
use std::{
    collections::BTreeMap,
    env,
    ffi::OsStr,
    fs::{self, File},
    io::{self, Seek, Write},
    mem::{size_of, zeroed},
    os::windows::{
        ffi::OsStrExt,
        fs::MetadataExt,
        io::{AsRawHandle, FromRawHandle, OwnedHandle},
    },
    path::{Path, PathBuf},
    process::Command,
    ptr::{null, null_mut},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    thread,
    time::{Duration, Instant},
};
use windows_sys::Win32::{
    Foundation::*,
    Security::{Authorization::*, Isolation::*, *},
    Storage::FileSystem::{
        GetFileInformationByHandle, BY_HANDLE_FILE_INFORMATION, FILE_ATTRIBUTE_REPARSE_POINT,
    },
    System::{JobObjects::*, Pipes::CreatePipe, Threading::*},
};

pub(crate) fn wide(text: impl AsRef<OsStr>) -> Vec<u16> {
    text.as_ref().encode_wide().chain([0]).collect()
}
fn check(result: BOOL) -> io::Result<()> {
    if result != 0 {
        Ok(())
    } else {
        Err(io::Error::last_os_error())
    }
}
pub fn no_reparse(path: &Path) -> Result<()> {
    ensure!(
        path.symlink_metadata()?.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT == 0,
        "Reparse points are not supported"
    );
    Ok(())
}
pub fn single_link(file: &File) -> Result<()> {
    unsafe {
        let mut info: BY_HANDLE_FILE_INFORMATION = zeroed();
        check(GetFileInformationByHandle(file.as_raw_handle(), &mut info))?;
        ensure!(
            info.nNumberOfLinks == 1 && info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT == 0,
            "Links are not supported"
        );
    }
    Ok(())
}
pub fn validate(frame: &Frame) -> Result<()> {
    let mut env = BTreeMap::new();
    for (key, value) in &frame.env {
        let name = key.to_ascii_uppercase();
        ensure!(
            !matches!(
                name.as_str(),
                "SYSTEMROOT"
                    | "WINDIR"
                    | "COMSPEC"
                    | "TEMP"
                    | "TMP"
                    | "USERPROFILE"
                    | "APPDATA"
                    | "LOCALAPPDATA"
                    | "PATHEXT"
            ) && env.insert(name, value.clone()).is_none(),
            "Reserved or duplicate Windows environment key"
        );
    }
    crate::validate_env(&env)?;
    for (name, mount) in &frame.mounts {
        tree::windows_component(name)?;
        let Some(tree) = mount.files() else { continue };
        let mut seen = BTreeMap::new();
        for rel in tree.keys() {
            tree::relative(rel)?;
            ensure!(
                rel.len() <= 4096 && rel.split('/').count() <= 128,
                "Windows path too deep"
            );
            let mut prefix = String::new();
            for part in rel.split('/') {
                prefix.push('/');
                prefix.push_str(part);
                if let Some(previous) = seen.insert(prefix.to_uppercase(), prefix.clone()) {
                    ensure!(previous == prefix, "Ambiguous Windows file names");
                }
            }
        }
    }
    Ok(())
}

// Only pointers obtained from the Windows SID APIs enter this helper.
fn sid_text(sid: PSID) -> Result<String> {
    unsafe {
        let mut ptr = null_mut();
        check(ConvertSidToStringSidW(sid, &mut ptr))?;
        let mut n = 0;
        while *ptr.add(n) != 0 {
            n += 1
        }
        let text = String::from_utf16_lossy(std::slice::from_raw_parts(ptr, n));
        LocalFree(ptr.cast());
        Ok(text)
    }
}
fn user_sid() -> Result<String> {
    unsafe {
        let mut token = null_mut();
        check(OpenProcessToken(
            GetCurrentProcess(),
            TOKEN_QUERY,
            &mut token,
        ))?;
        let token = OwnedHandle::from_raw_handle(token);
        let mut info = [0usize; 128];
        let mut length = 0;
        check(GetTokenInformation(
            token.as_raw_handle(),
            TokenUser,
            info.as_mut_ptr().cast(),
            size_of_val(&info) as u32,
            &mut length,
        ))?;
        sid_text((*info.as_ptr().cast::<TOKEN_USER>()).User.Sid)
    }
}
struct Profile {
    name: Vec<u16>,
    sid: PSID,
    user: String,
    package: String,
}
impl Profile {
    fn new(root: &Path) -> Result<Self> {
        let name = wide(format!(
            "BestSandbox.{}.{}",
            std::process::id(),
            root.file_name().unwrap().to_string_lossy()
        ));
        let user = user_sid()?;
        let mut sid = null_mut();
        // Unique profile per invocation. Never reuse an existing profile.
        let hr = unsafe {
            CreateAppContainerProfile(
                name.as_ptr(),
                name.as_ptr(),
                name.as_ptr(),
                null(),
                0,
                &mut sid,
            )
        };
        ensure!(
            hr == 0,
            "Cannot create isolated AppContainer profile: {hr:#x}"
        );
        let mut p = Self {
            name,
            sid,
            user,
            package: String::new(),
        };
        p.package = sid_text(sid)?;
        Ok(p)
    }
    fn security(&self, write: bool, inherit: bool) -> String {
        let flags = if inherit { "OICI" } else { "" };
        let access = if write { "0x1301bf" } else { "FRFX" };
        format!(
            "D:P(A;{flags};FA;;;SY)(A;{flags};FA;;;{})(A;{flags};{access};;;{})",
            self.user, self.package
        )
    }
    fn grant(&self, path: &Path, write: bool, inherit: bool) -> Result<()> {
        let mut acl = self.security(write, inherit);
        let mut flags = DACL_SECURITY_INFORMATION | PROTECTED_DACL_SECURITY_INFORMATION;
        if write {
            // Let low-integrity processes update these private directories.
            acl.push_str("S:(ML;OICI;NW;;;LW)");
            flags |= LABEL_SECURITY_INFORMATION;
        }
        unsafe {
            let mut sd = null_mut();
            check(ConvertStringSecurityDescriptorToSecurityDescriptorW(
                wide(acl).as_ptr(),
                SDDL_REVISION_1,
                &mut sd,
                null_mut(),
            ))?;
            let result = check(SetFileSecurityW(wide(path).as_ptr(), flags, sd));
            LocalFree(sd);
            result.context("Cannot grant AppContainer access to the temporary view")
        }
    }
}
impl Drop for Profile {
    fn drop(&mut self) {
        unsafe {
            FreeSid(self.sid);
            DeleteAppContainerProfile(self.name.as_ptr());
        }
    }
}

fn job(frame: &Frame) -> Result<OwnedHandle> {
    unsafe {
        let raw = CreateJobObjectW(null(), null());
        if raw.is_null() {
            return Err(io::Error::last_os_error().into());
        }
        let job = OwnedHandle::from_raw_handle(raw);
        let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = zeroed();
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_ACTIVE_PROCESS
            | JOB_OBJECT_LIMIT_JOB_MEMORY
            | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        limits.BasicLimitInformation.ActiveProcessLimit = frame.limits.processes.unwrap_or(96);
        if let Some(seconds) = frame.limits.cpu_seconds {
            limits.BasicLimitInformation.LimitFlags |= JOB_OBJECT_LIMIT_PROCESS_TIME;
            limits.BasicLimitInformation.PerProcessUserTimeLimit = seconds as i64 * 10_000_000;
        }
        limits.JobMemoryLimit = frame.limits.memory_bytes.unwrap_or(1 << 30) as usize;
        check(SetInformationJobObject(
            raw,
            JobObjectExtendedLimitInformation,
            (&limits as *const JOBOBJECT_EXTENDED_LIMIT_INFORMATION).cast(),
            size_of_val(&limits) as u32,
        ))?;
        Ok(job)
    }
}

fn pipe() -> Result<(File, File)> {
    unsafe {
        let (mut a, mut b) = (null_mut(), null_mut());
        check(CreatePipe(&mut a, &mut b, null(), 0))?;
        Ok((File::from_raw_handle(a), File::from_raw_handle(b)))
    }
}
struct Attributes(Vec<usize>);
impl Attributes {
    fn new() -> Result<Self> {
        unsafe {
            let mut len = 0;
            InitializeProcThreadAttributeList(null_mut(), 3, 0, &mut len);
            ensure!(len > 0, "Missing Windows process attribute support");
            let mut data = vec![0usize; len.div_ceil(size_of::<usize>())];
            check(InitializeProcThreadAttributeList(
                data.as_mut_ptr().cast(),
                3,
                0,
                &mut len,
            ))?;
            Ok(Self(data))
        }
    }
    // Each value must remain alive until after CreateProcessW returns.
    unsafe fn set<T>(&mut self, key: u32, value: &T) -> io::Result<()> {
        check(UpdateProcThreadAttribute(
            self.0.as_mut_ptr().cast(),
            0,
            key as usize,
            (value as *const T).cast(),
            size_of::<T>(),
            null_mut(),
            null(),
        ))
    }
}
impl Drop for Attributes {
    fn drop(&mut self) {
        unsafe { DeleteProcThreadAttributeList(self.0.as_mut_ptr().cast()) }
    }
}

fn plain(path: &Path) -> Result<&str> {
    let text = path.to_str().context("Invalid Windows path")?;
    let text = text.strip_prefix(r"\\?\").unwrap_or(text);
    ensure!(
        text.as_bytes().get(1) == Some(&b':') && !text.contains('"'),
        "Expected a local Windows drive"
    );
    Ok(text)
}

fn command(frame: &Frame) -> Result<(PathBuf, Vec<u16>)> {
    let (exe, flags): (PathBuf, &[&str]) = match frame.kind.as_str() {
        "bash" => (
            PathBuf::from(env::var_os("ProgramFiles").context("Missing ProgramFiles")?)
                .join(r"Git\usr\bin\bash.exe"),
            &["--noprofile", "--norc", "-s"],
        ),
        "python" => (
            launch::resolve(frame.python.as_deref().unwrap_or("python.exe"))
                .context("Install a system-wide Python interpreter")?,
            &["-I", "-B", "-"],
        ),
        "js" | "ts" => (
            launch::resolve("node.exe").context("Install Node.js on PATH")?,
            if frame.kind == "ts" {
                &[
                    "--no-global-search-paths",
                    "--experimental-strip-types",
                    "--input-type=module-typescript",
                    "-",
                ]
            } else {
                &["--no-global-search-paths", "--input-type=module", "-"]
            },
        ),
        _ => anyhow::bail!("Unknown runtime"),
    };
    ensure!(
        exe.is_file()
            && exe
                .extension()
                .is_some_and(|v| v.eq_ignore_ascii_case("exe")),
        "Missing native .exe interpreter (Bash requires Git for Windows)"
    );
    let mut cmd = Command::new(&exe);
    // Node's default realpath walks the drive root, outside the AppContainer
    // grants. Resolve the main file and its imports by their in-view paths.
    if matches!(frame.kind.as_str(), "ts" | "js") {
        cmd.args(["--preserve-symlinks-main", "--preserve-symlinks"]);
    }
    launch::script_args(&mut cmd, frame, flags)?;
    // Quote each argument with the Windows C runtime backslash rules.
    let mut line = format!("\"{}\"", plain(&exe)?);
    for arg in cmd.get_args() {
        let text = arg.to_str().context("Invalid Windows argument")?;
        line.push_str(" \"");
        let mut slashes = 0;
        for ch in text.chars() {
            if ch == '\\' {
                slashes += 1;
                continue;
            }
            line.push_str(&"\\".repeat(if ch == '"' { slashes * 2 + 1 } else { slashes }));
            slashes = 0;
            line.push(ch);
        }
        line.push_str(&"\\".repeat(slashes * 2));
        line.push('"');
    }
    ensure!(
        line.encode_utf16().count() < 32767,
        "Windows command line too long"
    );
    Ok((exe, wide(line)))
}
fn environment(frame: &Frame, root: &Path, exe: &Path) -> Result<Vec<u16>> {
    let system = PathBuf::from(env::var_os("SystemRoot").context("Missing SystemRoot")?);
    let tmp = plain(&frame.private_tmp(root))?.to_owned();
    let path = env::join_paths([
        PathBuf::from(plain(exe.parent().unwrap())?),
        system.join("System32"),
        system.clone(),
    ])?;
    let mut vars = BTreeMap::new();
    for (key, value) in &frame.env {
        vars.insert(key.to_ascii_uppercase(), format!("{key}={value}"));
    }
    for (key, value) in [
        ("SystemRoot", plain(&system)?),
        ("WINDIR", plain(&system)?),
        ("HOME", &tmp),
        ("TMP", &tmp),
        ("TEMP", &tmp),
        ("TMPDIR", &tmp),
        ("USERPROFILE", &tmp),
        // AppContainer startup resolves these paths from the supplied environment.
        // Keep the profile local to this run, including on hosted Windows workers.
        ("APPDATA", &tmp),
        ("LOCALAPPDATA", &tmp),
        ("LANG", "C.UTF-8"),
        ("PATH", path.to_str().context("Invalid Windows PATH")?),
        (
            "BEST_SANDBOX_WORKSPACE",
            plain(&root.join("view").join(frame.workspace_name()))?,
        ),
    ] {
        vars.insert(key.to_ascii_uppercase(), format!("{key}={value}"));
    }
    let mut block: Vec<u16> = vars.values().flat_map(wide).collect();
    block.push(0);
    Ok(block)
}

fn run(
    frame: &Frame,
    root: &Path,
    profile: &Profile,
    program: (PathBuf, Vec<u16>),
    deadline: Instant,
    stop: &AtomicBool,
) -> Result<Value> {
    let job = job(frame)?;
    let (exe, mut args) = program;
    let env = environment(frame, root, &exe)?;
    let cwd = root
        .join("view")
        .join(frame.cwd.as_deref().unwrap_or("/").trim_start_matches('/'));
    let mut input = tempfile::tempfile_in(root)?;
    input.write_all(frame.stdin.as_ref().unwrap_or(&frame.code).as_bytes())?;
    input.rewind()?;
    let (stdout, out) = pipe()?;
    let (stderr, err) = pipe()?;
    let handles = [
        input.as_raw_handle(),
        out.as_raw_handle(),
        err.as_raw_handle(),
    ];
    let jobs = [job.as_raw_handle()];
    let caps = SECURITY_CAPABILITIES {
        AppContainerSid: profile.sid,
        Capabilities: null_mut(),
        CapabilityCount: 0,
        Reserved: 0,
    };
    // Install the isolated token, job and the exact inherited handle set in
    // the same creation call. No unsandboxed child ever starts executing.
    let child = unsafe {
        for h in handles {
            check(SetHandleInformation(
                h,
                HANDLE_FLAG_INHERIT,
                HANDLE_FLAG_INHERIT,
            ))?;
        }
        let mut attrs = Attributes::new()?;
        attrs.set(PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES, &caps)?;
        attrs.set(PROC_THREAD_ATTRIBUTE_HANDLE_LIST, &handles)?;
        attrs.set(PROC_THREAD_ATTRIBUTE_JOB_LIST, &jobs)?;
        let mut si: STARTUPINFOEXW = zeroed();
        si.StartupInfo.cb = size_of_val(&si) as u32;
        si.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
        si.StartupInfo.hStdInput = handles[0];
        si.StartupInfo.hStdOutput = handles[1];
        si.StartupInfo.hStdError = handles[2];
        si.lpAttributeList = attrs.0.as_mut_ptr().cast();
        let mut pi: PROCESS_INFORMATION = zeroed();
        ensure!(
            !stop.load(Ordering::Relaxed) && Instant::now() < deadline,
            "Cancelled before execution"
        );
        let created = CreateProcessW(
            wide(plain(&exe)?).as_ptr(),
            args.as_mut_ptr(),
            null(),
            null(),
            1,
            EXTENDED_STARTUPINFO_PRESENT | CREATE_UNICODE_ENVIRONMENT | CREATE_NO_WINDOW,
            env.as_ptr().cast(),
            wide(plain(&cwd)?).as_ptr(),
            &si.StartupInfo,
            &mut pi,
        );
        check(created).context("Cannot start interpreter in AppContainer. Check the system-wide installation and permissions")?;
        CloseHandle(pi.hThread);
        OwnedHandle::from_raw_handle(pi.hProcess)
    };
    drop((input, out, err));
    let result = process::capture(
        stdout,
        stderr,
        frame.max_output,
        frame.limits.stderr_bytes,
        deadline,
        stop,
        || unsafe {
            match WaitForSingleObject(child.as_raw_handle(), 0) {
                WAIT_TIMEOUT => Ok(None),
                WAIT_OBJECT_0 => {
                    let mut code = 0;
                    check(GetExitCodeProcess(child.as_raw_handle(), &mut code))?;
                    Ok(Some(code as i32))
                }
                _ => Err(io::Error::last_os_error().into()),
            }
        },
    );
    // Wait for all writers to exit before traversing any staged tree.
    unsafe {
        check(TerminateJobObject(job.as_raw_handle(), 1))?;
        let until = Instant::now() + Duration::from_secs(2);
        loop {
            let mut info: JOBOBJECT_BASIC_ACCOUNTING_INFORMATION = zeroed();
            check(QueryInformationJobObject(
                job.as_raw_handle(),
                JobObjectBasicAccountingInformation,
                (&mut info as *mut JOBOBJECT_BASIC_ACCOUNTING_INFORMATION).cast(),
                size_of_val(&info) as u32,
                null_mut(),
            ))?;
            if info.ActiveProcesses == 0 {
                break;
            }
            ensure!(Instant::now() < until, "Cannot drain Windows job");
            thread::sleep(Duration::from_millis(10));
        }
    }
    result
}

pub fn execute(
    frame: &Frame,
    root: &Path,
    deadline: Instant,
    stop: &Arc<AtomicBool>,
) -> Result<Value> {
    if frame.backend == "winfsp" {
        winfsp::initialize(
            frame
                .live()
                .map(|(k, m)| (format!("/{k}"), m.writable()))
                .collect(),
        )?;
    }
    let profile = Profile::new(root)?;
    let view = root.join("view");
    let tmp = frame.private_tmp(root);
    fs::create_dir(&view)?;
    fs::create_dir_all(&tmp)?;
    profile.grant(root, false, false)?;
    profile.grant(&view, false, false)?;
    profile.grant(&root.join("scratch"), false, false)?;
    profile.grant(&tmp, true, true)?;
    for (name, mount) in &frame.mounts {
        if let Some(files) = mount.files() {
            let path = view.join(name);
            fs::create_dir(&path)?;
            profile.grant(&path, mount.writable(), true)?;
            frame.stage(name, &path, files)?;
        }
    }
    let mut mounts = Vec::new();
    let mut projections = Vec::new();
    for (index, (name, mount)) in frame.live().enumerate() {
        if frame.backend == "projfs" {
            let path = view.join(name);
            fs::create_dir(&path)?;
            // The read-only AppContainer ACL is inherited by hydrated files.
            profile.grant(&path, false, true)?;
            projections.push(projfs::Mount::start(&path, name, deadline, stop.clone())?);
            continue;
        }
        let acl = profile.security(mount.writable(), false);
        mounts.push(winfsp::Mount::start(
            &view.join(name),
            index,
            &acl,
            deadline,
            stop,
        )?);
    }
    let output = run(
        frame,
        root,
        &profile,
        command(frame)?,
        frame.start_script()?,
        stop,
    )?;
    frame.phase("collect")?;
    drop(projections);
    for mount in mounts.iter_mut().rev() {
        mount.close()?;
    }
    frame.finish(&view, output)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn frame() -> Frame {
        serde_json::from_value(json!({
            "backend":"winfsp","protocol":crate::PROTOCOL,"kind":"bash","code":"","timeout":10,
            "maxOutput":4096,"mounts":{"workspace":{"mode":"sync","files":{},"writable":true}},
            "commands":[],"denyWrite":[],"env":{"LABEL":"isolated"}
        }))
        .unwrap()
    }

    #[test]
    fn reject_ambiguous_names_and_environment() {
        let mut f = frame();
        f.validate().unwrap();
        for key in [
            "Path",
            "lAbEl",
            "WINDIR",
            "Tmp",
            "pythonPath",
            "AppData",
            "LocalAppData",
        ] {
            f.env.insert(key.into(), "invalid".into());
            assert!(f.validate().is_err());
            f.env.remove(key);
        }
        f.mounts.insert(
            "workspace".into(),
            crate::Mount::Sync {
                files: crate::Tree::from([("X/a".to_string(), None), ("x/b".to_string(), None)]),
                writable: true,
            },
        );
        assert!(f.validate().is_err());
    }

    // Exercises the real restricted token and handle list without depending
    // on a third-party interpreter, a FUSE driver or a WSL distribution.
    #[test]
    fn appcontainer_can_only_write_the_granted_workspace() -> Result<()> {
        let dir = tempfile::Builder::new().prefix("bs-").tempdir()?;
        let root = dir.path().canonicalize()?;
        let profile = Profile::new(&root)?;
        let view = root.join("view");
        let workspace = view.join("workspace");
        fs::create_dir_all(&workspace)?;
        let tmp = frame().private_tmp(&root);
        fs::create_dir_all(&tmp)?;
        profile.grant(&root, false, false)?;
        profile.grant(&view, false, false)?;
        profile.grant(&workspace, true, true)?;
        profile.grant(&root.join("scratch"), false, false)?;
        profile.grant(&tmp, true, true)?;
        let exe = PathBuf::from(env::var_os("SystemRoot").unwrap()).join(r"System32\cmd.exe");
        let args = wide(
            r#"cmd.exe /D /Q /C "echo %LABEL%>workspace\result.txt && (echo denied>blocked.txt & exit /b 0)""#,
        );
        let output = run(
            &frame(),
            &root,
            &profile,
            (exe, args),
            Instant::now() + Duration::from_secs(10),
            &AtomicBool::new(false),
        )?;
        assert_eq!(output["exitCode"], 0, "{output}");
        assert_eq!(
            fs::read_to_string(workspace.join("result.txt"))?.trim(),
            "isolated"
        );
        assert!(!view.join("blocked.txt").exists());
        Ok(())
    }
}
