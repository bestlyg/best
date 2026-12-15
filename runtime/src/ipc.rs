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
};

static CHANNEL: Mutex<Option<Receiver<Value>>> = Mutex::new(None);

// Windows doesn't deliver Unix termination signals. On both Windows transports
// the SDK closes stdin on cancellation, even when no callback is in flight.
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
    let channel = CHANNEL.lock().unwrap();
    send(message)?;
    if let Some(rx) = channel.as_ref() {
        let value = rx.recv()?;
        ensure!(value.is_object(), "Invalid callback response");
        Ok(value)
    } else {
        line(io::stdin().lock(), 4 * 1024 * 1024)
    }
}
