//! Serialize callback round trips on the single connection to the host.
use crate::{line, send};
use anyhow::{ensure, Result};
use serde_json::Value;
use std::{
    io,
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc::{sync_channel, Receiver},
        Arc, Mutex,
    },
    thread,
    time::Duration,
};

static CHANNEL: Mutex<Option<Receiver<Value>>> = Mutex::new(None);

/// Request one bounded page at a time. Never accept a skipped or repeated cursor.
pub fn pages(
    offset: usize,
    fetch: impl FnMut(usize) -> Result<Value>,
    visit: impl FnMut(usize, &Value) -> Result<bool>,
) -> Result<bool> {
    read_pages(crate::limits::volume(), offset, fetch, visit)
}

fn read_pages(
    limits: crate::limits::VolumePolicy,
    mut offset: usize,
    mut fetch: impl FnMut(usize) -> Result<Value>,
    mut visit: impl FnMut(usize, &Value) -> Result<bool>,
) -> Result<bool> {
    loop {
        let reply = fetch(offset)?;
        let items = reply["entries"]
            .as_array()
            .ok_or_else(|| anyhow::anyhow!("Invalid directory page"))?;
        ensure!(
            items.len() <= limits.page && offset.saturating_add(items.len()) <= limits.entries,
            "Oversized directory"
        );
        for item in items {
            if !visit(offset, item)? {
                return Ok(false);
            }
            offset += 1;
        }
        match reply.get("next") {
            Some(Value::Null) => return Ok(true),
            Some(n) if !items.is_empty() && n.as_u64() == Some(offset as u64) => (),
            _ => anyhow::bail!("Invalid directory cursor"),
        }
    }
}

#[test]
fn full_directory_buffer_stops_before_the_next_page() {
    let mut policy = crate::limits::Limits::default().volume_policy(1);
    policy.page = 2;
    let complete = read_pages(
        policy,
        0,
        |offset| {
            assert_eq!(offset, 0);
            Ok(serde_json::json!({"entries":[1,2],"next":2}))
        },
        |i, _| Ok(i == 0),
    )
    .unwrap();
    assert!(!complete);
}

#[test]
fn page_cursor_accepts_only_exact_forward_progress() {
    use serde_json::json;
    let mut policy = crate::limits::Limits::default().volume_policy(1);
    policy.page = 2;
    policy.entries = 3;
    let mut seen = vec![];
    let completed = read_pages(
        policy,
        0,
        |offset| {
            Ok(match offset {
                0 => json!({"entries":[1,2],"next":2}),
                2 => json!({"entries":[3],"next":null}),
                _ => panic!(),
            })
        },
        |i, item| {
            seen.push((i, item.as_u64().unwrap()));
            Ok(true)
        },
    )
    .unwrap();
    assert!(completed);
    assert_eq!(seen, [(0, 1), (1, 2), (2, 3)]);
    for bad in [
        json!({"entries":[1],"next":0}),
        json!({"entries":[1],"next":2}),
        json!({"entries":[],"next":0}),
        json!({"entries":[1,2,3],"next":null}),
        json!({"entries":[]}),
    ] {
        assert!(read_pages(policy, 0, |_| Ok(bad.clone()), |_, _| Ok(true)).is_err());
    }
}

// EOF cancels live mounts even when no callback is in flight.
pub fn watch(stop: Arc<AtomicBool>) {
    watch_frames(stop, 4 * 1024 * 1024);
}

pub fn next_frame() -> Option<Value> {
    CHANNEL.lock().ok()?.as_ref()?.recv().ok()
}

pub fn watch_frames(stop: Arc<AtomicBool>, max: u64) {
    let (tx, rx) = sync_channel(1);
    *CHANNEL.lock().unwrap() = Some(rx);
    thread::spawn(move || {
        let mut input = io::stdin().lock();
        while let Ok(value) = line(&mut input, max) {
            if tx.send(value).is_err() {
                break;
            }
        }
        stop.store(true, Ordering::Relaxed);
    });
}

pub fn request(message: &Value) -> Result<Value> {
    request_until(message, || false)
}

// A cancelled transport is never reused after abandoning a reply.
pub fn request_until(message: &Value, cancelled: impl Fn() -> bool) -> Result<Value> {
    let channel = loop {
        ensure!(!cancelled(), "Cancelled");
        match CHANNEL.try_lock() {
            Ok(lock) => break lock,
            Err(std::sync::TryLockError::WouldBlock) => thread::sleep(Duration::from_millis(2)),
            Err(_) => anyhow::bail!("Callback channel unavailable"),
        }
    };
    ensure!(!cancelled(), "Cancelled");
    send(message)?;
    if let Some(rx) = channel.as_ref() {
        let value = loop {
            match rx.recv_timeout(Duration::from_millis(50)) {
                Err(std::sync::mpsc::RecvTimeoutError::Timeout) => {
                    ensure!(!cancelled(), "Cancelled");
                }
                result => break result?,
            }
        };
        ensure!(value.is_object(), "Invalid callback response");
        Ok(value)
    } else {
        line(io::stdin().lock(), 4 * 1024 * 1024)
    }
}
