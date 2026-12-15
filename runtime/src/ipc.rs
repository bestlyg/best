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

// EOF cancels live mounts even when no callback is in flight.
pub fn watch(stop: Arc<AtomicBool>) {
    let (tx, rx) = sync_channel(1);
    *CHANNEL.lock().unwrap() = Some(rx);
    thread::spawn(move || {
        let mut input = io::stdin().lock();
        while let Ok(value) = line(&mut input, 4 * 1024 * 1024) {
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
