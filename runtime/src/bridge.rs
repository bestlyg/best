//! Serialize request/reply pairs on the runner's single connection to its SDK.
use crate::{ipc::request, line};
use anyhow::{ensure, Context, Result};
use base64::{engine::general_purpose::STANDARD as BASE64, Engine};
use serde_json::{json, Value};
use std::{collections::BTreeMap, io::Read};
use std::{
    env, fs,
    io::{self, BufReader, Write},
    os::unix::{
        fs::PermissionsExt,
        net::{UnixListener, UnixStream},
    },
    path::Path,
    thread,
    time::Duration,
};
// One JSON line in each direction. Do not rely on a half-close to signal
// end-of-message: both peers must be able to keep the socket open for replies.
fn write_message(mut socket: &UnixStream, message: &Value) -> Result<()> {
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
    let socket = UnixStream::connect(args.next().context("Missing socket")?)?;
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
    write_message(&socket, &json!([name, args, file]))?;
    let result = line(BufReader::new(socket), 52 * 1024 * 1024)?;
    let data = result["stdout"].as_str().unwrap_or("").as_bytes();
    if let (Some(path), Some(0)) = (destination, result["exitCode"].as_i64()) {
        let path = Path::new(path);
        let mut temp = tempfile::NamedTempFile::new_in(path.parent().context("Invalid output")?)?;
        temp.write_all(data)?;
        temp.persist(path)?;
    } else {
        io::stdout().write_all(data)?;
    }
    io::stderr().write_all(result["stderr"].as_str().unwrap_or("").as_bytes())?;
    std::process::exit(result["exitCode"].as_i64().unwrap_or(1) as i32)
}
fn forward(socket: &UnixStream, names: &[String]) -> Result<Value> {
    socket.set_read_timeout(Some(Duration::from_secs(30)))?;
    let message = line(BufReader::new(socket), 4 << 20)?;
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
    let mut reply = request(&message)?["value"].take();
    ensure!(reply.is_object(), "Command failed");
    if let Some(n) = reply["bytes"].as_u64() {
        ensure!(n <= 8 << 20, "Command output too large");
        let mut data = Vec::new();
        while data.len() < n as usize {
            let part = request(&json!({"op":"commandChunk","offset":data.len()}))?;
            let buf = BASE64.decode(part["value"].as_str().context("Missing command block")?)?;
            ensure!(
                !buf.is_empty() && buf.len() <= 256 << 10 && buf.len() + data.len() <= n as usize,
                "Invalid command block"
            );
            data.extend(buf);
        }
        reply["stdout"] = json!(String::from_utf8(data)?);
    }
    Ok(reply)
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
        let dir = dir.to_str().context("Invalid path")?;
        fs::write(
            &path,
            format!(
                "#!/bin/bash\nexec '{dir}/.client' --client '{dir}/host.sock' '{name}' '{input}' '{output}' \"$@\"\n"
            ),
        )?;
        fs::set_permissions(path, fs::Permissions::from_mode(0o555))?;
    }
    let server = UnixListener::bind(bin.join("host.sock"))?;
    let allowed = names.to_owned();
    thread::spawn(move || {
        for socket in server.incoming().map_while(Result::ok) {
            let result = forward(&socket, &allowed)
                .unwrap_or_else(|_| json!({"stdout":"","stderr":"Command failed\n","exitCode":1}));
            let _ = write_message(&socket, &result);
        }
    });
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
