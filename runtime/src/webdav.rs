//! Per-execution read-only WebDAV bridge for the macOS system client.
//! Only the SDK resolves logical paths. No source URLs or credentials enter the mount.
use crate::{ipc, tree};
use anyhow::{bail, ensure, Context, Result};
use base64::{
    engine::general_purpose::{STANDARD, URL_SAFE_NO_PAD},
    Engine,
};
use percent_encoding::{percent_decode_str, utf8_percent_encode, AsciiSet, NON_ALPHANUMERIC};
use serde_json::{json, Value};
use std::{
    ffi::CString,
    io::{self, Read, Write},
    net::{TcpListener, TcpStream},
    os::unix::{ffi::OsStrExt, fs::MetadataExt},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant, SystemTime},
};

const CHUNK: usize = 256 * 1024;
const SEGMENT: &AsciiSet = &NON_ALPHANUMERIC
    .remove(b'-')
    .remove(b'.')
    .remove(b'_')
    .remove(b'~');

fn decode(target: &str, prefix: &str) -> Result<String> {
    let (base, rest) = target
        .split_at_checked(prefix.len())
        .context("Missing token")?;
    ensure!(
        base == prefix && (rest.is_empty() || rest.starts_with('/')),
        "Unknown mount"
    );
    let rest = rest.strip_prefix('/').unwrap_or(rest);
    if rest.is_empty() {
        return Ok(String::new());
    }
    ensure!(!rest.contains(['?', '#']), "Unexpected query");
    let mut parts = Vec::new();
    for segment in rest.strip_suffix('/').unwrap_or(rest).split('/') {
        let part = percent_decode_str(segment).decode_utf8()?;
        ensure!(!part.contains('/'), "Encoded separator");
        tree::relative(&part)?;
        parts.push(part);
    }
    Ok(parts.join("/"))
}

fn xml(text: &str) -> String {
    text.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
}

// One inclusive HTTP byte range, converted to a half-open interval.
fn bounds(range: &str, size: u64) -> Option<(u64, u64)> {
    let (a, b) = range.strip_prefix("bytes=")?.split_once('-')?;
    let start = if a.is_empty() {
        size.saturating_sub(b.parse().ok()?)
    } else {
        a.parse().ok()?
    };
    let end = if a.is_empty() || b.is_empty() {
        size
    } else {
        size.min(b.parse::<u64>().ok()?.saturating_add(1))
    };
    (start < end).then_some((start, end))
}

struct Request {
    cookie: Option<String>,
    method: String,
    path: String,
    depth: String,
    range: Option<String>,
}

fn receive(socket: &mut TcpStream, host: &str, prefix: &str) -> Result<Request> {
    let mut data = [0; 16384];
    let mut n = 0;
    let until = Instant::now() + Duration::from_secs(2);
    loop {
        ensure!(Instant::now() < until && n < data.len(), "Invalid header");
        let got = socket.read(&mut data[n..])?;
        ensure!(got != 0, "Closed");
        n += got;
        let mut headers = [httparse::EMPTY_HEADER; 48];
        let mut req = httparse::Request::new(&mut headers);
        let httparse::Status::Complete(offset) = req.parse(&data[..n])? else {
            continue;
        };
        let header = |key: &str| -> Result<Option<&str>> {
            let mut values = req
                .headers
                .iter()
                .filter(|h| h.name.eq_ignore_ascii_case(key));
            let value = values
                .next()
                .map(|h| std::str::from_utf8(h.value))
                .transpose()?;
            ensure!(values.next().is_none(), "Duplicate header");
            Ok(value)
        };
        ensure!(
            header("Host")? == Some(host) && header("Transfer-Encoding")?.is_none(),
            "Invalid host or transfer"
        );
        let body: usize = header("Content-Length")?.unwrap_or("0").parse()?;
        ensure!(body <= data.len(), "Oversized body");
        let request = Request {
            cookie: header("Cookie")?.map(str::to_owned),
            method: req.method.context("Missing method")?.to_owned(),
            path: decode(req.path.context("Missing path")?, prefix)?,
            depth: header("Depth")?.unwrap_or("0").to_owned(),
            range: header("Range")?.map(str::to_owned),
        };
        // The Apple client requests specific properties with a short XML body.
        // Return the supported properties without interpreting client XML.
        let mut remaining = body.saturating_sub(n - offset);
        if remaining > 0 {
            if header("Expect")? == Some("100-continue") {
                socket.write_all(b"HTTP/1.1 100 Continue\r\n\r\n")?;
            }
            while remaining > 0 {
                ensure!(Instant::now() < until, "Body timed out");
                let got = socket.read(&mut data[..remaining])?;
                ensure!(got != 0, "Missing body");
                remaining -= got;
            }
        }
        return Ok(request);
    }
}

struct Server {
    cookie: String,
    issued: AtomicBool,
    mounted: AtomicBool,
    prefix: String,
    host: String,
    root: String,
    date: String,
    deadline: Instant,
    stop: Arc<AtomicBool>,
    closing: AtomicBool,
}

impl Server {
    fn done(&self) -> bool {
        self.closing.load(Ordering::Relaxed)
            || self.stop.load(Ordering::Relaxed)
            || Instant::now() >= self.deadline
    }
    fn call(&self, method: &str, rel: &str, mut msg: Value) -> Result<Value> {
        msg["op"] = json!("volume");
        msg["method"] = json!(method);
        msg["path"] = json!(format!("{}/{rel}", self.root));
        let mut reply = ipc::request_until(&msg, || self.done())?;
        ensure!(reply.get("value").is_some(), "Volume refused operation");
        Ok(reply["value"].take())
    }
    fn stat(&self, rel: &str) -> Result<Option<u64>> {
        if rel.is_empty() {
            return Ok(None);
        }
        let info = self.call("stat", rel, json!({}))?;
        if info["dir"] == true {
            return Ok(None);
        }
        Ok(Some(info["size"].as_u64().context("Missing file length")?))
    }
    fn prop(&self, path: &str, directory: bool, size: Option<u64>) -> String {
        let mut href = self.prefix.clone();
        for segment in path.split('/').filter(|s| !s.is_empty()) {
            href.push('/');
            href.push_str(&utf8_percent_encode(segment, SEGMENT).to_string());
        }
        if directory {
            href.push('/')
        }
        let name = xml(path.rsplit('/').next().unwrap_or_default());
        let resource = if directory { "<D:collection/>" } else { "" };
        let length = size
            .map(|s| format!("<D:getcontentlength>{s}</D:getcontentlength>"))
            .unwrap_or_default();
        let date = &self.date;
        format!("<D:response><D:href>{href}</D:href><D:propstat><D:prop><D:displayname>{name}</D:displayname><D:resourcetype>{resource}</D:resourcetype>{length}<D:getlastmodified>{date}</D:getlastmodified></D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat></D:response>")
    }
    fn properties(&self, path: &str, size: Option<u64>, list: bool) -> Result<String> {
        let mut body = String::from(
            "<?xml version=\"1.0\" encoding=\"utf-8\"?><D:multistatus xmlns:D=\"DAV:\">",
        );
        body += &self.prop(path, size.is_none(), size);
        if list && size.is_none() {
            // Directory enumeration must never fetch the contents of every child.
            let children = self.call("list", path, json!({"details":true}))?;
            for entry in children.as_array().context("Invalid list")? {
                let name = entry["name"].as_str().context("Invalid child")?;
                let child = name.strip_suffix('/').unwrap_or(name);
                ensure!(!child.contains('/'), "Invalid child");
                tree::relative(child)?;
                let rel = if path.is_empty() {
                    child.to_owned()
                } else {
                    format!("{path}/{child}")
                };
                body += &self.prop(&rel, name.ends_with('/'), entry["size"].as_u64());
                ensure!(body.len() <= crate::LIMIT, "Oversized directory");
            }
        }
        body += "</D:multistatus>";
        Ok(body)
    }
    fn headers(&self, s: &mut TcpStream, status: &str, len: u64, extra: &str) -> Result<()> {
        write!(s,"HTTP/1.1 {status}\r\nConnection: close\r\nDAV: 1\r\nAllow: OPTIONS, PROPFIND, HEAD, GET\r\nAccept-Ranges: bytes\r\nCache-Control: private, no-store\r\nLast-Modified: {}\r\nContent-Length: {len}\r\n{extra}\r\n",self.date)?;
        Ok(())
    }
    fn handle(&self, s: &mut TcpStream) -> Result<()> {
        let Ok(req) = receive(s, &self.host, &self.prefix) else {
            return self.headers(s, "404 Not Found", 0, "");
        };
        // The system exposes the URL in its mount table. Only issue a cookie
        // once, during the system client's initial OPTIONS handshake.
        if req.method == "OPTIONS"
            && req.path.is_empty()
            && !self.mounted.load(Ordering::Acquire)
            && !self.issued.swap(true, Ordering::AcqRel)
        {
            return self.headers(
                s,
                "200 OK",
                0,
                &format!("Set-Cookie: {}; Path={}/\r\n", self.cookie, self.prefix),
            );
        }
        if req.cookie.as_ref() != Some(&self.cookie)
            || !(self.mounted.load(Ordering::Acquire) || req.path.is_empty() && req.depth == "0")
        {
            return self.headers(s, "403 Forbidden", 0, "");
        }
        match req.method.as_str() {
            "OPTIONS" => return self.headers(s, "200 OK", 0, ""),
            "PROPFIND" if !matches!(req.depth.as_str(), "0" | "1") => {
                return self.headers(s, "403 Forbidden", 0, "")
            }
            "GET" | "HEAD" | "PROPFIND" => {}
            _ => return self.headers(s, "405 Method Not Allowed", 0, ""),
        }
        let path = &req.path;
        let Ok(size) = self.stat(path) else {
            return self.headers(s, "404 Not Found", 0, "");
        };
        if req.method == "PROPFIND" {
            let Ok(body) = self.properties(path, size, req.depth == "1") else {
                return self.headers(s, "403 Forbidden", 0, "");
            };
            self.headers(
                s,
                "207 Multi-Status",
                body.len() as u64,
                "Content-Type: text/xml; charset=utf-8\r\n",
            )?;
            s.write_all(body.as_bytes())?;
            return Ok(());
        }
        if req.method == "HEAD" {
            return self.headers(s, "200 OK", size.unwrap_or(0), "");
        }
        let Some(size) = size else {
            return self.headers(s, "405 Method Not Allowed", 0, "");
        };
        let (start, end) = if let Some(range) = req.range {
            let Some((a, b)) = bounds(&range, size) else {
                return self.headers(
                    s,
                    "416 Range Not Satisfiable",
                    0,
                    &format!("Content-Range: bytes */{size}\r\n"),
                );
            };
            self.headers(
                s,
                "206 Partial Content",
                b - a,
                &format!("Content-Range: bytes {a}-{}/{size}\r\n", b - 1),
            )?;
            (a, b)
        } else {
            self.headers(s, "200 OK", size, "")?;
            (0, size)
        };
        let mut offset = start;
        while offset < end {
            let len = (end - offset).min(CHUNK as u64);
            let data = self.call("read", path, json!({"offset":offset,"length":len}))?;
            let bytes = STANDARD.decode(data.as_str().context("Invalid read")?)?;
            ensure!(
                !bytes.is_empty() && bytes.len() as u64 <= len,
                "Invalid read size"
            );
            s.write_all(&bytes)?;
            offset += bytes.len() as u64;
        }
        Ok(())
    }
    fn serve(&self, listener: TcpListener) {
        while !self.closing.load(Ordering::Acquire) {
            match listener.accept() {
                Ok((mut s, _)) => {
                    let timeout = Some(Duration::from_secs(2));
                    // Darwin inherits O_NONBLOCK from the listener. The HTTP
                    // request can arrive after accept, especially under load.
                    if s.set_nonblocking(false).is_ok()
                        && s.set_read_timeout(timeout).is_ok()
                        && s.set_write_timeout(timeout).is_ok()
                    {
                        // A cancelled or partial read simply closes this connection.
                        let _ = self.handle(&mut s);
                    }
                }
                Err(e) if e.kind() == io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(4))
                }
                Err(_) => break,
            }
        }
    }
}

pub struct Mount {
    path: PathBuf,
    device: u64,
    server: Arc<Server>,
    workers: Vec<JoinHandle<()>>,
}

impl Mount {
    pub fn start(
        path: &Path,
        name: &str,
        deadline: Instant,
        stop: Arc<AtomicBool>,
    ) -> Result<Self> {
        let listener = TcpListener::bind(("127.0.0.1", 0))?;
        listener.set_nonblocking(true)?;
        let host = listener.local_addr()?.to_string();
        let mut token = [0u8; 64];
        // macOS supplies the randomness, independent of PID and temporary path.
        unsafe { libc::arc4random_buf(token.as_mut_ptr().cast(), token.len()) };
        let server = Arc::new(Server {
            prefix: format!("/{}", URL_SAFE_NO_PAD.encode(&token[..32])),
            cookie: format!("bs={}", URL_SAFE_NO_PAD.encode(&token[32..])),
            issued: AtomicBool::new(false),
            mounted: AtomicBool::new(false),
            host,
            root: format!("/{name}"),
            date: httpdate::fmt_http_date(SystemTime::now()),
            deadline,
            stop,
            closing: AtomicBool::new(false),
        });
        let mut mount = Self {
            path: path.to_owned(),
            device: path.metadata()?.dev(),
            server: server.clone(),
            workers: Vec::new(),
        };
        // A range request can arrive while the client is still reading a full GET.
        for _ in 0..2 {
            let worker = server.clone();
            let socket = listener.try_clone()?;
            mount
                .workers
                .push(thread::Builder::new().spawn(move || worker.serve(socket))?);
        }
        let mut helper = Command::new("/sbin/mount_webdav")
            .args(["-S", "-o", "rdonly,nosuid,nodev,noexec,nobrowse"])
            .arg(format!("http://{}{}/", server.host, server.prefix))
            .arg(path)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .env_clear()
            .env("NO_PROXY", "127.0.0.1")
            .spawn()
            .context("Cannot start macOS mount_webdav. For staged files select sync")?;
        let until = deadline.min(Instant::now() + Duration::from_secs(8));
        loop {
            if let Some(status) = helper.try_wait()? {
                ensure!(
                    status.success() && path.metadata()?.dev() != mount.device,
                    "macOS WebDAV mount failed ({status}). For staged files select sync"
                );
                server.mounted.store(true, Ordering::Release);
                return Ok(mount);
            }
            if server.done() || Instant::now() >= until {
                let _ = helper.kill();
                let _ = helper.wait();
                bail!("WebDAV mount cancelled or timed out")
            }
            thread::sleep(Duration::from_millis(10))
        }
    }
    pub fn close(&mut self) -> Result<()> {
        if self.workers.is_empty() {
            return Ok(());
        }
        if self.server.mounted.load(Ordering::Acquire) || self.path.metadata()?.dev() != self.device
        {
            let path = CString::new(self.path.as_os_str().as_bytes())?;
            // The helper is per invocation. Never unmount a parent filesystem.
            unsafe {
                if libc::unmount(path.as_ptr(), 0) != 0
                    && libc::unmount(path.as_ptr(), libc::MNT_FORCE) != 0
                {
                    return Err(io::Error::last_os_error()).context("Cannot unmount WebDAV");
                }
            }
        }
        self.server.closing.store(true, Ordering::Relaxed);
        for worker in self.workers.drain(..) {
            let _ = worker.join();
        }
        Ok(())
    }
}
impl Drop for Mount {
    fn drop(&mut self) {
        let _ = self.close();
        self.server.closing.store(true, Ordering::Relaxed);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_valid_utf8_paths_under_the_mount_are_accepted() {
        assert_eq!(
            decode("/secret/hello%20%26/%E4%B8%AD/", "/secret").unwrap(),
            "hello &/中"
        );
        for p in [
            "/secret2/x",
            "/x",
            "/secret/../x",
            "/secret/%2e%2e",
            "/secret/a%2fb",
            "/secret/x%5cy",
            "/secret/x%00",
            "/secret/%ff",
            "/secret//",
        ] {
            assert!(decode(p, "/secret").is_err(), "{p}");
        }
    }
    #[test]
    fn only_single_satisfiable_ranges() {
        assert_eq!(bounds("bytes=4-6", 8), Some((4, 7)));
        assert_eq!(bounds("bytes=3-", 8), Some((3, 8)));
        assert_eq!(bounds("bytes=-3", 8), Some((5, 8)));
        for r in ["bytes=8-", "bytes=-0", "bytes=7-2", "bytes=1-2,4-5", "no"] {
            assert!(bounds(r, 8).is_none());
        }
    }
}
