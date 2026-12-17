//! Serialize request/reply pairs on the runner's single connection to its SDK.
use crate::{ipc::request, line};
use anyhow::{ensure, Context, Result};
use base64::{engine::general_purpose::STANDARD as BASE64, Engine};
use serde_json::{json, Value};
use std::{collections::BTreeMap, io::Read};
use std::{
    env, fs,
    io::{self, BufReader, Write},
    os::unix::fs::PermissionsExt,
    path::Path,
    thread,
};
#[cfg(all(test, target_os = "linux"))]
use std::{os::unix::net::UnixStream, time::Duration};
#[cfg(not(target_os = "linux"))]
use std::{
    os::unix::net::{UnixListener, UnixStream},
    time::Duration,
};
// One JSON line in each direction. Do not rely on a half-close to signal
// end-of-message: both peers must be able to keep the socket open for replies.
fn write_message(mut socket: impl Write, message: &Value) -> Result<()> {
    let mut bytes = serde_json::to_vec(message)?;
    bytes.push(b'\n');
    socket.write_all(&bytes)?;
    Ok(())
}

// Only the guest client opens caller-supplied paths, under the script's
// namespace, current directory, and file permissions.
fn file_arg<'a>(args: &'a [String], option: &str) -> Result<Option<&'a str>> {
    if option.is_empty() {
        return Ok(None);
    }
    let key = format!("--{option}");
    let mut found = None;
    for (index, arg) in args.iter().enumerate() {
        let path = if arg == &key {
            args.get(index + 1)
                .context("Missing file argument")?
                .as_str()
        } else if let Some(value) = arg.strip_prefix(&format!("{key}=")) {
            value
        } else {
            continue;
        };
        ensure!(found.is_none() && !path.is_empty(), "Invalid file argument");
        found = Some(path);
    }
    Ok(found)
}

pub fn client() -> Result<()> {
    let mut args = env::args().skip(2);
    let endpoint = args.next().context("Missing endpoint")?;
    let name = args.next().context("Missing command")?;
    let input = args.next().context("Missing input spec")?;
    let output = args.next().context("Missing output spec")?;
    let args = args.collect::<Vec<_>>();
    let mut file = None;
    if let Some(path) = file_arg(&args, &input)? {
        let mut buf = Vec::new();
        fs::File::open(path)?
            .take((2 << 20) + 1)
            .read_to_end(&mut buf)?;
        ensure!(buf.len() <= 2 << 20, "Command file exceeds limit");
        file = Some(BASE64.encode(buf));
    }
    let destination = file_arg(&args, &output)?;
    let result = exchange(Path::new(&endpoint), &json!([name, args, file]))?;
    if let (Some(path), Some(0)) = (destination, result["exitCode"].as_i64()) {
        let path = Path::new(path);
        let mut temp = tempfile::NamedTempFile::new_in(path.parent().context("Invalid output")?)?;
        temp.write_all(
            result["file"]
                .as_str()
                .context("Missing file result")?
                .as_bytes(),
        )?;
        temp.persist(path)?;
    }
    io::stdout().write_all(result["stdout"].as_str().unwrap_or("").as_bytes())?;
    io::stderr().write_all(result["stderr"].as_str().unwrap_or("").as_bytes())?;
    std::process::exit(result["exitCode"].as_i64().unwrap_or(1) as i32)
}
#[cfg(not(target_os = "linux"))]
fn exchange(dir: &Path, message: &Value) -> Result<Value> {
    let socket = UnixStream::connect(dir.join("host.sock"))?;
    write_message(&socket, message)?;
    read_reply(socket)
}

// Linux denies connect() even for filesystem sockets. A private FIFO pair
// keeps command traffic scoped to this run without a socket exception.
#[cfg(target_os = "linux")]
fn exchange(dir: &Path, message: &Value) -> Result<Value> {
    use std::os::fd::AsRawFd;
    let lock = fs::File::open(dir.join(".client"))?;
    if unsafe { libc::flock(lock.as_raw_fd(), libc::LOCK_EX) } != 0 {
        return Err(io::Error::last_os_error().into());
    }
    write_message(
        fs::OpenOptions::new().write(true).open(dir.join(".in"))?,
        message,
    )?;
    read_reply(fs::File::open(dir.join(".out"))?)
}

// Large responses have one header followed by exact UTF-8 byte lengths in
// stdout, stderr, file order. No JSON escaping or Base64 on the local pipe.
fn sizes(header: &Value) -> Result<Vec<usize>> {
    let Some(bytes) = header.get("bytes") else {
        return Ok(Vec::new());
    };
    let sizes: Vec<usize> = serde_json::from_value(bytes.clone())?;
    ensure!(
        (2..=3).contains(&sizes.len())
            && sizes[0] <= 32 << 20
            && sizes[1] <= 32 << 20
            && sizes.get(2).is_none_or(|n| *n <= 8 << 20),
        "Invalid command lengths"
    );
    Ok(sizes)
}

fn read_reply(input: impl Read) -> Result<Value> {
    let mut input = BufReader::new(input);
    let mut header = line(&mut input, 4 << 20)?;
    for (key, size) in ["stdout", "stderr", "file"]
        .into_iter()
        .zip(sizes(&header)?)
    {
        let mut bytes = vec![0; size];
        input.read_exact(&mut bytes)?;
        header[key] = Value::String(String::from_utf8(bytes)?);
    }
    Ok(header)
}

fn forward(message: Value, names: &[String]) -> Result<(Value, Vec<u8>)> {
    let (name, args, file): (String, Vec<String>, Option<String>) =
        serde_json::from_value(message)?;
    ensure!(
        args.len() <= 256
            && args.iter().map(String::len).sum::<usize>() <= 262144
            && file.as_ref().is_none_or(|s| s.len() <= 2796204),
        "Command request too large"
    );
    ensure!(names.contains(&name), "Unknown command");
    let mut message = json!({"op":"command","name":name,"args":args});
    if let Some(data) = file {
        message["file"] = json!(data);
    }
    let header = request(&message)?["value"].take();
    ensure!(header.is_object(), "Command failed");
    let n = sizes(&header)?.iter().sum::<usize>();
    let mut data = Vec::with_capacity(n);
    while data.len() < n {
        let part = request(&json!({"op":"commandChunk","offset":data.len()}))?;
        let buf = BASE64.decode(part["value"].as_str().context("Missing command block")?)?;
        ensure!(
            !buf.is_empty() && buf.len() <= 256 << 10 && buf.len() + data.len() <= n,
            "Invalid command block"
        );
        data.extend(buf);
    }
    Ok((header, data))
}
pub fn commands(
    root: &Path,
    names: &[String],
    files: &BTreeMap<String, [String; 2]>,
) -> Result<()> {
    let bin = root.join("bin");
    fs::create_dir(&bin)?;
    let client = bin.join(".client");
    fs::copy(env::current_exe()?, &client)?;
    fs::set_permissions(&client, fs::Permissions::from_mode(0o555))?;
    let dir = if cfg!(target_os = "linux") {
        Path::new("/run/best/bin")
    } else {
        &bin
    };
    for name in names {
        // Only validated command identifiers and runner-owned paths appear here.
        let path = bin.join(name);
        let [input, output] = files.get(name).cloned().unwrap_or_default();
        let dir = dir.to_str().context("Invalid path")?.replace('\'', "'\\''");
        fs::write(
            &path,
            format!(
                "#!/bin/bash\nexec '{dir}/.client' --client '{dir}' '{name}' '{input}' '{output}' \"$@\"\n"
            ),
        )?;
        fs::set_permissions(path, fs::Permissions::from_mode(0o555))?;
    }
    serve(&bin, names.to_owned())
}

fn reply(reader: impl Read, mut writer: impl Write, allowed: &[String]) -> Result<()> {
    // Finish fetching the entire response before publishing a success header.
    let (header, body) = line(BufReader::new(reader), 4 << 20)
        .and_then(|value| forward(value, allowed))
        .unwrap_or_else(|_| {
            (
                json!({"stdout":"","stderr":"Command failed\n","exitCode":1}),
                Vec::new(),
            )
        });
    write_message(&mut writer, &header)?;
    writer.write_all(&body)?;
    Ok(())
}

#[cfg(not(target_os = "linux"))]
fn serve(bin: &Path, allowed: Vec<String>) -> Result<()> {
    let server = UnixListener::bind(bin.join("host.sock"))
        .context("Cannot bind command socket. Use a shorter host TMPDIR if the path is too long")?;
    thread::spawn(move || {
        for socket in server.incoming().map_while(Result::ok) {
            if socket
                .set_read_timeout(Some(Duration::from_secs(30)))
                .is_ok()
            {
                let _ = reply(&socket, &socket, &allowed);
            }
        }
    });
    Ok(())
}

#[cfg(target_os = "linux")]
fn serve(bin: &Path, allowed: Vec<String>) -> Result<()> {
    use std::{ffi::CString, os::unix::ffi::OsStrExt};
    let pipe = |name: &str| -> Result<fs::File> {
        let path = bin.join(name);
        let c = CString::new(path.as_os_str().as_bytes())?;
        if unsafe { libc::mkfifo(c.as_ptr(), 0o600) } != 0 {
            return Err(io::Error::last_os_error().into());
        }
        Ok(fs::OpenOptions::new().read(true).write(true).open(path)?)
    };
    let input = pipe(".in")?;
    let output = pipe(".out")?;
    thread::spawn(move || while reply(&input, &output, &allowed).is_ok() {});
    Ok(())
}

#[test]
fn command_messages_complete_while_both_sockets_are_open() -> Result<()> {
    let (client, server) = UnixStream::pair()?;
    for socket in [&server, &client] {
        socket.set_read_timeout(Some(Duration::from_secs(1)))?;
    }
    let command = json!(["show", ["two\nlines", "中文"]]);
    write_message(&client, &command)?;
    assert_eq!(line(BufReader::new(&server), 262145)?, command);
    let reply = json!({"exitCode":0,"stdout":"first\nsecond\n"});
    write_message(&server, &reply)?;
    assert_eq!(line(BufReader::new(&client), 4 * 1024 * 1024)?, reply);
    Ok(())
}

#[test]
fn command_parts_have_independent_byte_lengths() -> Result<()> {
    let mut input = Vec::new();
    write_message(&mut input, &json!({"exitCode":0, "bytes":[3,2,0]}))?;
    input.extend_from_slice("好a\n".as_bytes());
    let reply = read_reply(input.as_slice())?;
    assert_eq!(reply["stdout"], "好");
    assert_eq!(reply["stderr"], "a\n");
    assert_eq!(reply["file"], "");
    assert!(read_reply(&input[..input.len() - 1]).is_err());
    for lengths in [
        json!([0]),
        json!([0, 0, 8388609]),
        json!([0, 33554433]),
        json!(1),
    ] {
        assert!(sizes(&json!({"bytes":lengths})).is_err());
    }
    Ok(())
}
