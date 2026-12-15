//! Serialize request/reply pairs on the runner's single connection to its SDK.
use crate::{line, send};
use anyhow::{ensure, Context, Result};
use serde_json::{json, Value};
use std::{
    env, fs,
    io::{self, BufReader, Write},
    os::unix::{
        fs::PermissionsExt,
        net::{UnixListener, UnixStream},
    },
    path::Path,
    sync::Mutex,
    thread,
    time::Duration,
};
static CHANNEL: Mutex<()> = Mutex::new(());
pub fn request(message: &Value) -> Result<Value> {
    let _lock = CHANNEL.lock().unwrap();
    send(message)?;
    line(io::stdin().lock(), 4 * 1024 * 1024)
}

// One JSON line in each direction. Do not rely on a half-close to signal
// end-of-message: both peers must be able to keep the socket open for replies.
fn write_message(mut socket: &UnixStream, message: &Value) -> Result<()> {
    let mut bytes = serde_json::to_vec(message)?;
    bytes.push(b'\n');
    socket.write_all(&bytes)?;
    Ok(())
}

pub fn client() -> Result<()> {
    let mut args = env::args().skip(2);
    let socket = UnixStream::connect(args.next().context("Missing socket")?)?;
    let name = args.next().context("Missing command")?;
    write_message(&socket, &json!([name, args.collect::<Vec<_>>()]))?;
    let result = line(BufReader::new(socket), 4 * 1024 * 1024)?;
    io::stdout().write_all(result["stdout"].as_str().unwrap_or("").as_bytes())?;
    io::stderr().write_all(result["stderr"].as_str().unwrap_or("").as_bytes())?;
    std::process::exit(result["exitCode"].as_i64().unwrap_or(1) as i32)
}
fn forward(socket: &UnixStream, names: &[String]) -> Result<Value> {
    socket.set_read_timeout(Some(Duration::from_secs(30)))?;
    let message = line(BufReader::new(socket), 262145)?;
    let (name, args): (String, Vec<String>) = serde_json::from_value(message)?;
    ensure!(names.contains(&name), "Unknown command");
    let mut reply = request(&json!({"op":"command","name":name,"args":args}))?;
    ensure!(reply["value"].is_object(), "Command failed");
    Ok(reply["value"].take())
}
pub fn commands(root: &Path, names: &[String]) -> Result<()> {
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
        let dir = dir.to_str().context("Invalid path")?;
        fs::write(
            &path,
            format!(
                "#!/bin/bash\nexec '{dir}/.client' --client '{dir}/host.sock' '{name}' \"$@\"\n"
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
