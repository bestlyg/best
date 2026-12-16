//! One Windows Projected File System instance per read-only service volume.
//! The SDK alone owns the backing store and its credentials.
use crate::{
    ipc,
    projection::{self, Entry},
    windows::wide,
};
use anyhow::{ensure, Context, Result};
use libloading::os::windows::{Library, LOAD_LIBRARY_SEARCH_SYSTEM32};
use serde_json::{json, Value};
use std::{
    collections::{BTreeMap, BTreeSet},
    ffi::c_void,
    mem::{size_of, zeroed},
    path::{Path, PathBuf},
    ptr::{null, null_mut},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex, OnceLock,
    },
    time::Instant,
};
use windows_sys::{
    core::{GUID, HRESULT, PCWSTR},
    Win32::{
        Foundation::{ERROR_FILE_NOT_FOUND, ERROR_INSUFFICIENT_BUFFER, E_FAIL, S_OK},
        Storage::{
            FileSystem::{FILE_ATTRIBUTE_DIRECTORY, FILE_ATTRIBUTE_NORMAL},
            ProjectedFileSystem::*,
        },
        System::Com::CoCreateGuid,
    },
};

type ContextHandle = PRJ_NAMESPACE_VIRTUALIZATION_CONTEXT;
type Data = PRJ_CALLBACK_DATA;
type Buffer = PRJ_DIR_ENTRY_BUFFER_HANDLE;
const NOT_FOUND: HRESULT = (0x80070000 | ERROR_FILE_NOT_FOUND) as i32;
const FULL: HRESULT = (0x80070000 | ERROR_INSUFFICIENT_BUFFER) as i32;

// Only the ABI types come from windows-sys. A static import would prevent
// even sync, Docker and WinFsp from starting on a machine without ProjFS.
struct Api {
    _library: Library,
    mark: unsafe extern "system" fn(
        PCWSTR,
        PCWSTR,
        *const PRJ_PLACEHOLDER_VERSION_INFO,
        *const GUID,
    ) -> HRESULT,
    start: unsafe extern "system" fn(
        PCWSTR,
        *const PRJ_CALLBACKS,
        *const c_void,
        *const PRJ_STARTVIRTUALIZING_OPTIONS,
        *mut ContextHandle,
    ) -> HRESULT,
    stop: unsafe extern "system" fn(ContextHandle),
    delete: unsafe extern "system" fn(
        ContextHandle,
        PCWSTR,
        PRJ_UPDATE_TYPES,
        *mut PRJ_UPDATE_FAILURE_CAUSES,
    ) -> HRESULT,
    compare: unsafe extern "system" fn(PCWSTR, PCWSTR) -> i32,
    matches: unsafe extern "system" fn(PCWSTR, PCWSTR) -> u8,
    fill: unsafe extern "system" fn(PCWSTR, *const PRJ_FILE_BASIC_INFO, Buffer) -> HRESULT,
    placeholder: unsafe extern "system" fn(
        ContextHandle,
        PCWSTR,
        *const PRJ_PLACEHOLDER_INFO,
        u32,
    ) -> HRESULT,
    info:
        unsafe extern "system" fn(ContextHandle, *mut PRJ_VIRTUALIZATION_INSTANCE_INFO) -> HRESULT,
    allocate: unsafe extern "system" fn(ContextHandle, usize) -> *mut c_void,
    free: unsafe extern "system" fn(*const c_void),
    write:
        unsafe extern "system" fn(ContextHandle, *const GUID, *const c_void, u64, u32) -> HRESULT,
}
static API: OnceLock<Api> = OnceLock::new();

fn api() -> &'static Api {
    API.get().expect("ProjFS callbacks require a loaded API")
}

fn load() -> Result<()> {
    if API.get().is_some() {
        return Ok(());
    }
    // Load from the OS directory only. Keep the DLL alive for all mount
    // lifetimes, including callbacks on the system thread pool.
    let api = unsafe {
        let lib = Library::load_with_flags("ProjectedFSLib.dll", LOAD_LIBRARY_SEARCH_SYSTEM32)
            .context("ProjFS unavailable. Enable Client-ProjFS on Windows or select sync")?;
        Api {
            mark: *lib.get(b"PrjMarkDirectoryAsPlaceholder\0")?,
            start: *lib.get(b"PrjStartVirtualizing\0")?,
            stop: *lib.get(b"PrjStopVirtualizing\0")?,
            delete: *lib.get(b"PrjDeleteFile\0")?,
            compare: *lib.get(b"PrjFileNameCompare\0")?,
            matches: *lib.get(b"PrjFileNameMatch\0")?,
            fill: *lib.get(b"PrjFillDirEntryBuffer\0")?,
            placeholder: *lib.get(b"PrjWritePlaceholderInfo\0")?,
            info: *lib.get(b"PrjGetVirtualizationInstanceInfo\0")?,
            allocate: *lib.get(b"PrjAllocateAlignedBuffer\0")?,
            free: *lib.get(b"PrjFreeAlignedBuffer\0")?,
            write: *lib.get(b"PrjWriteFileData\0")?,
            _library: lib,
        }
    };
    API.get_or_init(|| api);
    Ok(())
}

fn check(hr: HRESULT) -> Result<()> {
    ensure!(hr >= 0, "ProjFS error {hr:#x}");
    Ok(())
}

fn compare(a: &str, b: &str) -> std::cmp::Ordering {
    unsafe { (api().compare)(wide(a).as_ptr(), wide(b).as_ptr()).cmp(&0) }
}

fn basic(directory: bool, size: i64) -> PRJ_FILE_BASIC_INFO {
    // Zero timestamps ask ProjFS to supply its defaults. The parent DACL
    // grants only read/execute to the per-invocation AppContainer.
    PRJ_FILE_BASIC_INFO {
        IsDirectory: directory.into(),
        FileSize: size,
        FileAttributes: if directory {
            FILE_ATTRIBUTE_DIRECTORY
        } else {
            FILE_ATTRIBUTE_NORMAL
        },
        ..unsafe { zeroed() }
    }
}

struct Scan {
    entries: Vec<Entry>,
    index: usize,
}

struct Provider {
    name: String,
    deadline: Instant,
    stop: Arc<AtomicBool>,
    closing: AtomicBool,
    placeholders: Mutex<BTreeSet<String>>,
    scans: Mutex<BTreeMap<[u8; 16], Option<Scan>>>,
}

impl Provider {
    fn done(&self) -> bool {
        self.closing.load(Ordering::Relaxed)
            || self.stop.load(Ordering::Relaxed)
            || Instant::now() >= self.deadline
    }
    fn call(&self, method: &str, rel: &str, mut args: Value) -> Result<Value> {
        args["op"] = json!("volume");
        args["path"] = json!(format!("/{}/{rel}", self.name));
        args["method"] = json!(method);
        let mut reply = ipc::request_until(&args, || self.done())?;
        ensure!(reply.get("value").is_some(), "Volume request refused");
        Ok(reply["value"].take())
    }
    fn list(&self, path: &str, details: bool) -> Result<Value> {
        let mut items = Vec::new();
        ipc::pages(
            0,
            |offset| self.call("list", path, json!({"offset":offset, "details":details})),
            |_, item| {
                ensure!(items.len() < 4096, "Too many directory entries");
                items.push(item.clone());
                Ok(true)
            },
        )?;
        Ok(Value::Array(items))
    }

    fn resolve(&self, data: &Data) -> Result<(String, bool)> {
        // ProjFS owns this nul-terminated UTF-16 path for the callback.
        let path = unsafe {
            let p = data.FilePathName;
            ensure!(!p.is_null(), "Missing path");
            let mut len = 0;
            while *p.add(len) != 0 {
                len += 1;
                ensure!(len <= 4096, "Path too long");
            }
            String::from_utf16(std::slice::from_raw_parts(p, len))?
        };
        projection::resolve(&path, compare, |parent| self.list(parent, false))
    }
}

// ProjFS supplies callback pointers valid until the synchronous return.
// Never unwind through the system ABI or expose SDK errors to the guest.
unsafe fn guarded(
    data: *const Data,
    f: impl FnOnce(&Provider, &Data) -> Result<HRESULT>,
) -> HRESULT {
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        let data = data.as_ref().context("Missing callback data")?;
        let provider = data
            .InstanceContext
            .cast::<Provider>()
            .as_ref()
            .context("Missing instance")?;
        ensure!(!provider.done(), "Cancelled");
        f(provider, data)
    }))
    .ok()
    .and_then(Result::ok)
    .unwrap_or(E_FAIL)
}

unsafe fn scan_id(id: *const GUID) -> [u8; 16] {
    // GUID is a fixed 16-byte structure without padding.
    id.cast::<[u8; 16]>().read()
}

unsafe extern "system" fn begin(data: *const Data, id: *const GUID) -> HRESULT {
    guarded(data, |provider, _| {
        let mut scans = provider.scans.lock().unwrap();
        ensure!(scans.len() < 64, "Too many active enumerations");
        scans.insert(scan_id(id), None);
        Ok(S_OK)
    })
}

unsafe extern "system" fn end(data: *const Data, id: *const GUID) -> HRESULT {
    guarded(data, |provider, _| {
        provider.scans.lock().unwrap().remove(&scan_id(id));
        Ok(S_OK)
    })
}

unsafe extern "system" fn enumerate(
    data: *const Data,
    id: *const GUID,
    pattern: PCWSTR,
    buffer: Buffer,
) -> HRESULT {
    guarded(data, |provider, data| {
        let mut scans = provider.scans.lock().unwrap();
        let scan = scans.get_mut(&scan_id(id)).context("Unknown scan")?;
        if scan.is_none() || data.Flags & PRJ_CB_DATA_FLAG_ENUM_RESTART_SCAN != 0 {
            let (path, directory) = provider.resolve(data)?;
            ensure!(directory, "Not a directory");
            let reply = provider.list(&path, true)?;
            let mut entries = projection::listing(&reply, compare)?;
            if !pattern.is_null() {
                entries.retain(|e| (api().matches)(wide(&e.name).as_ptr(), pattern) != 0);
            }
            *scan = Some(Scan { entries, index: 0 });
        }
        let scan = scan.as_mut().unwrap();
        let first = scan.index;
        while let Some(e) = scan.entries.get(scan.index) {
            let hr = (api().fill)(wide(&e.name).as_ptr(), &basic(e.directory, e.size), buffer);
            if hr == FULL && scan.index > first {
                break; // Resume at this entry on the next callback.
            }
            if hr < 0 {
                return Ok(hr);
            }
            scan.index += 1;
            if data.Flags & PRJ_CB_DATA_FLAG_ENUM_RETURN_SINGLE_ENTRY != 0 {
                break;
            }
        }
        Ok(S_OK)
    })
}

unsafe extern "system" fn placeholder(data: *const Data) -> HRESULT {
    guarded(data, |provider, data| {
        let Ok((path, directory)) = provider.resolve(data) else {
            return Ok(NOT_FOUND);
        };
        let size = if directory {
            0
        } else {
            provider.call("stat", &path, json!({}))?["size"]
                .as_i64()
                .filter(|n| *n >= 0)
                .context("Missing file size")?
        };
        let mut info: PRJ_PLACEHOLDER_INFO = zeroed();
        info.FileBasicInfo = basic(directory, size);
        let mut cached = provider.placeholders.lock().unwrap();
        ensure!(!provider.done(), "Cancelled");
        let path = path.replace('/', "\\");
        let hr = (api().placeholder)(
            data.NamespaceVirtualizationContext,
            wide(&path).as_ptr(),
            &info,
            size_of::<PRJ_PLACEHOLDER_INFO>() as u32,
        );
        if hr >= 0 {
            cached.insert(path);
        }
        Ok(hr)
    })
}

struct Aligned(*mut c_void);
impl Drop for Aligned {
    fn drop(&mut self) {
        unsafe { (api().free)(self.0) }
    }
}

unsafe extern "system" fn hydrate(data: *const Data, offset: u64, len: u32) -> HRESULT {
    guarded(data, |provider, data| {
        let (path, directory) = provider.resolve(data)?;
        ensure!(!directory, "Expected file");
        let ctx = data.NamespaceVirtualizationContext;
        let mut instance: PRJ_VIRTUALIZATION_INSTANCE_INFO = zeroed();
        check((api().info)(ctx, &mut instance))?;
        let ptr = (api().allocate)(ctx, len.min(projection::CHUNK) as usize);
        ensure!(!ptr.is_null(), "Cannot allocate ProjFS buffer");
        let buffer = Aligned(ptr);
        projection::transfer(
            offset,
            len,
            instance.WriteAlignment,
            crate::limits::volume().chunk,
            |position, length| {
                provider.call("read", &path, json!({"offset":position,"length":length}))
            },
            |position, bytes| {
                // Each validated chunk fits in the aligned allocation. ProjFS
                // consumes it synchronously before the next chunk is requested.
                std::ptr::copy_nonoverlapping(bytes.as_ptr(), buffer.0.cast(), bytes.len());
                check((api().write)(
                    ctx,
                    &data.DataStreamId,
                    buffer.0,
                    position,
                    bytes.len() as u32,
                ))
            },
        )?;
        Ok(S_OK)
    })
}

const CALLBACKS: PRJ_CALLBACKS = PRJ_CALLBACKS {
    StartDirectoryEnumerationCallback: Some(begin),
    EndDirectoryEnumerationCallback: Some(end),
    GetDirectoryEnumerationCallback: Some(enumerate),
    GetPlaceholderInfoCallback: Some(placeholder),
    GetFileDataCallback: Some(hydrate),
    QueryFileNameCallback: None,
    NotificationCallback: None,
    CancelCommandCallback: None,
};

pub struct Mount {
    path: PathBuf,
    handle: ContextHandle,
    provider: Box<Provider>,
}

impl Mount {
    pub fn start(
        path: &Path,
        name: &str,
        deadline: Instant,
        stop: Arc<AtomicBool>,
    ) -> Result<Self> {
        load()?;
        let root = wide(path);
        let provider = Box::new(Provider {
            name: name.into(),
            deadline,
            stop,
            closing: AtomicBool::new(false),
            placeholders: Mutex::default(),
            scans: Mutex::new(BTreeMap::new()),
        });
        let mut handle = null_mut();
        // Only a freshly created private directory is ever marked. The boxed
        // instance context remains stable until PrjStopVirtualizing returns.
        unsafe {
            let mut id = zeroed();
            check(CoCreateGuid(&mut id))?;
            check((api().mark)(root.as_ptr(), null(), null(), &id)).context(
                "Cannot mark ProjFS root. Enable Client-ProjFS and use local NTFS, or select sync",
            )?;
            let start = (api().start)(
                root.as_ptr(),
                &CALLBACKS,
                (&*provider as *const Provider).cast(),
                null(),
                &mut handle,
            );
            if start < 0 {
                let _ = std::fs::remove_dir(path);
                check(start).context("Cannot start ProjFS. Enable Client-ProjFS or select sync")?;
            }
        }
        Ok(Self {
            path: path.to_owned(),
            handle,
            provider,
        })
    }
}

impl Drop for Mount {
    fn drop(&mut self) {
        self.provider.closing.store(true, Ordering::Relaxed);
        // NTFS cannot enumerate an offline projection. Evict only placeholders
        // we created, children first, while the namespace handle is valid.
        let paths = std::mem::take(
            &mut *self
                .provider
                .placeholders
                .lock()
                .unwrap_or_else(|e| e.into_inner()),
        );
        for path in paths.iter().rev() {
            let hr = unsafe {
                (api().delete)(
                    self.handle,
                    wide(path).as_ptr(),
                    PRJ_UPDATE_ALLOW_DIRTY_METADATA | PRJ_UPDATE_ALLOW_READ_ONLY,
                    null_mut(),
                )
            };
            if hr < 0 && hr != NOT_FOUND {
                eprintln!("Cannot evict ProjFS placeholder: {hr:#x}");
            }
        }
        unsafe { (api().stop)(self.handle) }
        // Remove the empty marked root without walking it. The outer
        // TempDir::close still verifies that the entire private view is gone.
        if let Err(err) = std::fs::remove_dir(&self.path) {
            eprintln!("Cannot remove ProjFS root: {err}");
        }
    }
}
