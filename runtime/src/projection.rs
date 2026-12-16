//! Validation and data transfer shared by the ProjFS callbacks. All names
//! entering the SDK must be names returned by the authorized parent listing.
use crate::tree;
use anyhow::{ensure, Context, Result};
use base64::{engine::general_purpose::STANDARD, Engine};
use serde_json::Value;
use std::cmp::Ordering;

pub struct Entry {
    pub name: String,
    pub directory: bool,
    pub size: i64,
}

pub type Compare = fn(&str, &str) -> Ordering;

fn component(name: &str) -> Result<()> {
    tree::windows_component(name)?;
    ensure!(name.encode_utf16().count() <= 255, "Component too long");
    Ok(())
}

pub fn listing(value: &Value, compare: Compare) -> Result<Vec<Entry>> {
    let items = value.as_array().context("Expected a directory listing")?;
    ensure!(items.len() <= 4096, "Too many directory entries");
    let mut entries = Vec::with_capacity(items.len());
    for item in items {
        let (name, directory, size) = tree::volume_entry(item)?;
        component(name)?;
        entries.push(Entry {
            name: name.to_owned(),
            directory,
            size: size.unwrap_or_default(),
        });
    }
    entries.sort_unstable_by(|a, b| compare(&a.name, &b.name));
    ensure!(
        entries
            .windows(2)
            .all(|w| !compare(&w[0].name, &w[1].name).is_eq()),
        "Ambiguous Windows names"
    );
    Ok(entries)
}

// Resolve case before checking the next level. Never send a caller-supplied
// alias, stream, device name, or path outside this mount to a host provider.
pub fn resolve(
    path: &str,
    compare: Compare,
    mut list: impl FnMut(&str) -> Result<Value>,
) -> Result<(String, bool)> {
    let mut rel = String::new();
    let mut directory = true;
    if !path.is_empty() {
        ensure!(
            path.len() <= 4096 && path.split('\\').count() <= 128,
            "Path too deep"
        );
        for part in path.split('\\') {
            component(part)?;
            ensure!(directory, "Not a directory");
            let entries = listing(&list(&rel)?, compare)?;
            let entry = entries
                .iter()
                .find(|e| compare(&e.name, part).is_eq())
                .context("Not found")?;
            if !rel.is_empty() {
                rel.push('/');
            }
            rel.push_str(&entry.name);
            directory = entry.directory;
        }
    }
    Ok((rel, directory))
}

// Keep each base64 response below the SDK frame limit. Every transfer except
// the final one ends at a device-aligned offset.
pub const CHUNK: u32 = 256 * 1024;
pub fn transfer(
    mut offset: u64,
    mut remaining: u32,
    alignment: u32,
    chunk: usize,
    mut read: impl FnMut(u64, u32) -> Result<Value>,
    mut write: impl FnMut(u64, &[u8]) -> Result<()>,
) -> Result<()> {
    ensure!(
        chunk > 0 && alignment.is_power_of_two() && alignment <= CHUNK,
        "Invalid alignment"
    );
    ensure!(
        offset.checked_add(remaining.into()).is_some(),
        "Invalid range"
    );
    while remaining > 0 {
        let len = if remaining > CHUNK {
            CHUNK - (offset % u64::from(alignment)) as u32
        } else {
            remaining
        };
        let mut bytes = Vec::with_capacity(len as usize);
        while bytes.len() < len as usize {
            let n = chunk.min(len as usize - bytes.len());
            let data = read(offset + bytes.len() as u64, n as u32)?;
            let block = STANDARD.decode(data.as_str().context("Invalid read")?)?;
            ensure!(block.len() == n, "Unexpected read length");
            bytes.extend(block);
        }
        write(offset, &bytes)?;
        offset += u64::from(len);
        remaining -= len;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn cmp(a: &str, b: &str) -> Ordering {
        a.to_uppercase().cmp(&b.to_uppercase())
    }

    #[test]
    fn canonical_paths_and_listing() {
        let mut visited = Vec::new();
        let resolved = resolve(r"DATA\报告.txt", cmp, |parent| {
            visited.push(parent.to_owned());
            Ok(if parent.is_empty() {
                json!([{"name":"Data","type":"directory"}])
            } else {
                json!([{"name":"报告.TXT","type":"file"}])
            })
        })
        .unwrap();
        assert_eq!(resolved, ("Data/报告.TXT".into(), false));
        assert_eq!(visited, ["", "Data"]);
        let entries = listing(
            &json!([{"name":"b","type":"directory"},{"name":"A","type":"file","size":42}]),
            cmp,
        )
        .unwrap();
        assert_eq!(entries[0].size, 42);
        assert!(entries[1].directory);
        for path in ["..", "x:ads", r"\x", "CON", "a/b", "file.", "x "] {
            assert!(resolve(path, cmp, |_| panic!("invalid component")).is_err());
        }
        for bad in [
            json!([{"name":"X","type":"file"},{"name":"x","type":"directory"}]),
            json!([{"name":"a/","type":"file"}]),
            json!(["x/../b"]),
            json!([{"name":"file","type":"file","size":-1}]),
        ] {
            assert!(listing(&bad, cmp).is_err());
        }
        assert!(resolve(r"file\other", cmp, |_| Ok(
            json!([{"name":"file","type":"file"}])
        ))
        .is_err());
    }

    #[test]
    fn transfers_are_aligned_and_exact() {
        let mut parts = vec![];
        transfer(
            7,
            CHUNK + 10,
            4096,
            1024,
            |_, n| {
                assert!(n <= 1024);
                Ok(json!(STANDARD.encode(vec![42; n as usize])))
            },
            |offset, bytes| {
                assert!(bytes.iter().all(|x| *x == 42));
                parts.push((offset, bytes.len()));
                Ok(())
            },
        )
        .unwrap();
        assert_eq!(parts, [(7, CHUNK as usize - 7), (u64::from(CHUNK), 17)]);
        for bytes in ["", "YXNk", "?"] {
            assert!(transfer(
                0,
                2,
                1,
                8,
                |_, _| Ok(json!(bytes)),
                |_, _| panic!("bad data")
            )
            .is_err());
        }
        assert!(transfer(
            u64::MAX,
            2,
            1,
            8,
            |_, _| unreachable!(),
            |_, _| unreachable!()
        )
        .is_err());
    }
}
