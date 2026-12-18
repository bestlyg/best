"""Windows x64/arm64 AppContainer and Projected File System bindings."""

import base64
import contextlib
import ctypes as c
import functools
import msvcrt
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path

P = c.c_void_p
W = c.c_wchar_p
U = c.c_uint32
I = c.c_int32
Q = c.c_uint64
B = c.create_string_buffer
ref = c.byref
kernel = c.WinDLL("kernel32", use_last_error=True)
adv = c.WinDLL("advapi32", use_last_error=True)
user = c.WinDLL("userenv", use_last_error=True)


def call(lib, key, result, *types):
    func = getattr(lib, key)
    func.restype = result
    func.argtypes = types
    return func


def require(ok, message="Windows isolation failed"):
    if not ok:
        raise RuntimeError(f"{message} ({c.get_last_error()})")


def component(name):
    require(
        name
        and len(name.encode("utf-16-le")) <= 510
        and name[-1] not in ". "
        and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
        and not re.fullmatch(
            r"CON|AUX|PRN|NUL|(?:COM|LPT)[0-9¹²³]", name.split(".")[0].rstrip().upper()
        ),
        "Invalid Windows name",
    )
    return name


def safe(path):
    require(not path.lstat().st_file_attributes & 0x400, "Windows reparse point")


def validate(cfg, native):
    require(c.sizeof(P) == 8 and not cfg["commands"])
    env = set()
    for k in cfg["env"]:
        key = k.upper()
        require(
            key not in env
            and key
            not in [
                "SYSTEMROOT",
                "WINDIR",
                "COMSPEC",
                "TEMP",
                "TMP",
                "USERPROFILE",
                "APPDATA",
                "LOCALAPPDATA",
                "PATHEXT",
                "HOME",
                "PATH",
                "LANG",
                "TMPDIR",
            ]
            and not key.startswith(
                ("BEST_SANDBOX_", "NODE_", "PYTHON", "DYLD_", "LD_")
            ),
            "Reserved environment key",
        )
        env.add(key)
    require(
        not native
        or (
            not cfg["limits"].get("scratchBytes") and not cfg["limits"].get("fileBytes")
        ),
        "Windows cannot enforce requested limits",
    )
    for name, m in cfg["mounts"].items():
        component(name)
        seen = {}
        for path in m.get("files", {}):
            prefix = ""
            for part in path.split("/"):
                prefix += "/" + component(part)
                require(
                    seen.setdefault(prefix.upper(), prefix) == prefix, "Ambiguous names"
                )


def text_sid(sid):
    out = P()
    require(call(adv, "ConvertSidToStringSidW", I, P, P)(sid, ref(out)))
    try:
        return c.wstring_at(out)
    finally:
        kernel.LocalFree(out)


@contextlib.contextmanager
def profile(root):
    name = "BestSandbox." + uuid.uuid4().hex
    sid = P()
    require(
        call(user, "CreateAppContainerProfile", I, W, W, W, P, U, P)(
            name, name, name, None, 0, ref(sid)
        )
        == 0,
        "CreateAppContainerProfile failed",
    )
    try:
        token = P()
        require(call(adv, "OpenProcessToken", I, P, U, P)(-1, 8, ref(token)))
        try:
            info = B(512)
            require(
                call(adv, "GetTokenInformation", I, P, U, P, U, P)(
                    token, 1, info, len(info), ref(U())
                )
            )
            account = text_sid(P.from_buffer(info))
        finally:
            kernel.CloseHandle(token)
        package = text_sid(sid)

        def grant(p, writable=False, inherit=False, descriptor_only=False):
            flags = "OICI" if inherit else ""
            mask = "0x1301bf" if writable else "FRFX"
            sddl = f"D:P(A;{flags};FA;;;SY)(A;{flags};FA;;;{account})(A;{flags};{mask};;;{package})"
            if descriptor_only:
                return sddl
            descriptor = P()
            require(
                call(
                    adv,
                    "ConvertStringSecurityDescriptorToSecurityDescriptorW",
                    I,
                    W,
                    U,
                    P,
                    P,
                )(sddl, 1, ref(descriptor), None)
            )
            try:
                require(
                    call(adv, "SetFileSecurityW", I, W, U, P)(
                        str(p), 0x80000004, descriptor
                    )
                )
            finally:
                kernel.LocalFree(descriptor)

        grant(root)
        # WinFsp's private links inherit traversal rights, never writes.
        grant(root / "view", inherit=True)
        grant(root / "tmp", True, True)
        yield sid, grant
    finally:
        call(adv, "FreeSid", P, P)(sid)
        require(
            call(user, "DeleteAppContainerProfile", I, W)(name) == 0,
            "AppContainer cleanup failed",
        )


def launch(root, cfg, sid, script, stopped):
    system = Path(os.environ["SystemRoot"])
    args = script(cfg, cfg.get("python") or "python.exe", "node.exe")
    if cfg["kind"] == "bash":
        args[0] = str(Path(os.environ["ProgramFiles"]) / "Git/usr/bin/bash.exe")
    if cfg["kind"] in ("js", "ts"):
        # AppContainer rewrites TEMP and TMP during CreateProcess. Restore the
        # ACL-protected scratch directory before any Node entry point runs.
        args[1:1] = [
            "--preserve-symlinks",
            "--preserve-symlinks-main",
            "--import=data:text/javascript,process.env.TEMP=process.env.TMP=process.env.TMPDIR",
        ]
    exe = shutil.which(args[0])
    require(
        exe and exe.lower().endswith(".exe") and os.path.isabs(exe),
        "Missing Windows interpreter",
    )
    args[0] = exe
    env = dict(
        cfg["env"],
        SystemRoot=str(system),
        WINDIR=str(system),
        LANG="C.UTF-8",
        BEST_SANDBOX_WORKSPACE=str(root / "view/workspace"),
        PATH=os.pathsep.join(
            (str(Path(exe).parent), str(system / "System32"), str(system))
        ),
    )
    env.update(
        dict.fromkeys(
            ["HOME", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA"],
            str(root / "tmp"),
        )
    )
    block = c.create_unicode_buffer(
        "".join(f"{k}={env[k]}\0" for k in sorted(env, key=str.upper)) + "\0"
    )
    limits = cfg["limits"]
    with contextlib.ExitStack() as stack:
        job = call(kernel, "CreateJobObjectW", P, P, W)(None, None)
        require(job)
        stack.callback(kernel.CloseHandle, P(job))
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION on 64-bit Windows.
        policy = B(144)
        struct.pack_into("Q", policy, 0, limits.get("cpuSeconds", 0) * 10000000)
        struct.pack_into(
            "I", policy, 16, 0x2208 | (2 if limits.get("cpuSeconds") else 0)
        )
        struct.pack_into("I", policy, 40, limits.get("processes", 96))
        struct.pack_into("Q", policy, 120, limits.get("memoryBytes", 1 << 30))
        require(
            call(kernel, "SetInformationJobObject", I, P, U, P, U)(
                job, 9, policy, len(policy)
            )
        )
        src = stack.enter_context(tempfile.TemporaryFile(dir=root))
        src.write(cfg.get("stdin", "" if cfg.get("entry") else cfg["code"]).encode())
        src.seek(0)
        handles = (P * 3)(msvcrt.get_osfhandle(src.fileno()), 0, 0)
        readers = []
        for i in (1, 2):
            reader, writer = P(), P()
            require(
                call(kernel, "CreatePipe", I, P, P, P, U)(
                    ref(reader), ref(writer), None, 0
                )
            )
            readers.append(reader)
            handles[i] = writer.value
            stack.callback(kernel.CloseHandle, reader)
            stack.callback(kernel.CloseHandle, writer)
        for handle in handles:
            os.set_handle_inheritable(handle, True)
        init = call(kernel, "InitializeProcThreadAttributeList", I, P, U, U, P)
        size = Q()
        init(None, 3, 0, ref(size))
        attrs = B(size.value)
        require(init(attrs, 3, 0, ref(size)))
        stack.callback(call(kernel, "DeleteProcThreadAttributeList", None, P), attrs)
        caps = (P * 3)(sid.value, 0, 0)
        jobs = (P * 1)(job)
        for key, value in [(0x20009, caps), (0x20002, handles), (0x2000D, jobs)]:
            require(
                call(kernel, "UpdateProcThreadAttribute", I, P, U, Q, P, Q, P, P)(
                    attrs, 0, key, value, c.sizeof(value), None, None
                )
            )
        si = B(112)
        struct.pack_into("I", si, 0, len(si))
        struct.pack_into("I", si, 60, 0x100)
        struct.pack_into("QQQQ", si, 80, *handles, c.addressof(attrs))
        pi = B(24)
        cwd = root / "view" / cfg.get("cwd", "/").lstrip("/")
        require(
            not stopped.is_set()
            and call(kernel, "CreateProcessW", I, W, P, P, P, I, U, P, W, P, P)(
                exe,
                c.create_unicode_buffer(subprocess.list2cmdline(args)),
                None,
                None,
                1,
                0x08080400,
                block,
                str(cwd),
                si,
                pi,
            ),
            "Cannot start interpreter in AppContainer",
        )
        process = P.from_buffer(pi)
        kernel.CloseHandle(P.from_buffer(pi, 8))
        stack.callback(kernel.CloseHandle, process)
        result = {"exitCode": 1, "timedOut": False, "outputLimited": False}
        output = [bytearray(), bytearray()]
        budget = [cfg["maxOutput"], limits.get("stderrBytes")]
        until = time.monotonic() + cfg["timeout"]
        while True:
            require(not stopped.is_set(), "Cancelled")
            if time.monotonic() >= until:
                result.update(exitCode=124, timedOut=True)
                break
            done = kernel.WaitForSingleObject(process, 0) == 0
            received = False
            for i, reader in enumerate(readers):
                count = U()
                require(kernel.PeekNamedPipe(reader, None, 0, None, ref(count), None))
                if not count.value:
                    continue
                received = True
                data = B(min(count.value, 65536))
                require(kernel.ReadFile(reader, data, len(data), ref(count), None))
                k = i if budget[i] is not None else 0
                budget[k] -= count.value
                if budget[k] < 0:
                    result["outputLimited"] = True
                    break
                output[i].extend(data.raw[: count.value])
            if result["outputLimited"]:
                break
            if done and not received:
                code = U()
                require(kernel.GetExitCodeProcess(process, ref(code)))
                result["exitCode"] = code.value
                break
            if not received:
                time.sleep(0.005)
        require(kernel.TerminateJobObject(P(job), 1))
        deadline = time.monotonic() + 3
        info = B(48)
        while True:
            require(kernel.QueryInformationJobObject(P(job), 1, info, len(info), None))
            if not U.from_buffer(info, 40).value:
                break
            require(time.monotonic() < deadline, "Job cleanup failed")
            time.sleep(0.01)
        return dict(
            result,
            stdout=output[0].decode(errors="replace"),
            stderr="Timeout"
            if result["timedOut"]
            else "Output limit exceeded"
            if result["outputLimited"]
            else output[1].decode(errors="replace"),
        )


@contextlib.contextmanager
def projection(root, callback, chunk):
    lib = c.WinDLL(str(Path(os.environ["SystemRoot"]) / "System32/ProjectedFSLib.dll"))

    def api(name, *args, result=I):
        return call(lib, "Prj" + name, result, *args)

    cmp = api("FileNameCompare", W, W)
    match = api("FileNameMatch", W, W, result=c.c_bool)
    hooks = []
    table = (P * 8)()
    scans = {}
    lock = threading.RLock()

    def rpc(method, path, **kw):
        return callback(
            "volume", method=method, path="/" + root.name + "/" + path, **kw
        )

    def listing(path, details=False):
        items = []
        while True:
            page = rpc("list", path, details=details, offset=len(items))
            items.extend(page["entries"])
            require(len(items) <= 4096)
            if page["next"] is None:
                break
            require(page["entries"] and page["next"] == len(items))
        items.sort(
            key=functools.cmp_to_key(
                lambda a, b: cmp(component(a["name"]), component(b["name"]))
            )
        )
        for i, item in enumerate(items):
            component(item["name"])
            require(not i or cmp(item["name"], items[i - 1]["name"]) != 0)
        return items

    def resolve(data):
        path = c.wstring_at(P.from_address(data + 56))
        require(len(path) <= 4096 and path.count("\\") < 128)
        rel = ""
        directory = True
        for part in path.split("\\") if path else []:
            require(directory)
            component(part)
            item = next(e for e in listing(rel) if not cmp(e["name"], part))
            directory = item["type"] == "directory"
            rel = (rel + "/" if rel else "") + item["name"]
        return rel, directory

    def hook(idx, *types):
        def wrap(fn):
            @c.WINFUNCTYPE(I, P, *types)
            def dispatch(data, *args):
                try:
                    with lock:
                        return fn(data, *args)
                except Exception:  # noqa: BLE001 - a ProjFS callback must return an HRESULT.
                    return -2147024894

            hooks.append(dispatch)
            table[idx] = c.cast(dispatch, P)
            return fn

        return wrap

    def basic(directory, size):
        info = B(344)
        info[0] = int(directory)
        struct.pack_into("q", info, 8, size)
        struct.pack_into("I", info, 48, 16 if directory else 128)
        return info

    @hook(0, P)
    def begin(data, id):
        require(len(scans) < 64)
        scans[c.string_at(id, 16)] = None
        return 0

    @hook(1, P)
    def end(data, id):
        scans.pop(c.string_at(id, 16), None)
        return 0

    @hook(2, P, W, P)
    def enumerate_dir(data, id, pattern, buf):
        flags = U.from_address(data + 4).value
        key = c.string_at(id, 16)
        if scans[key] is None or flags & 1:
            path, directory = resolve(data)
            require(directory)
            scans[key] = [
                item
                for item in listing(path, True)
                if pattern is None or match(item["name"], pattern)
            ]
        items = scans[key]
        count = 0
        while items:
            e = items[0]
            hr = api("FillDirEntryBuffer", W, P, P)(
                e["name"], basic(e["type"] == "directory", e.get("size", 0)), buf
            )
            if hr == -2147024774 and count:
                break
            if hr < 0:
                return hr
            items.pop(0)
            count += 1
            if flags & 2:
                break
        return 0

    @hook(3)
    def placeholder(data):
        path, directory = resolve(data)
        info = basic(directory, 0 if directory else rpc("stat", path)["size"])
        return api("WritePlaceholderInfo", P, W, P, U)(
            P.from_address(data + 8), path.replace("/", "\\"), info, len(info)
        )

    @hook(4, Q, U)
    def read(data, offset, remaining):
        path, directory = resolve(data)
        require(not directory)
        handle = P.from_address(data + 8)
        info = B(20)
        require(api("GetVirtualizationInstanceInfo", P, P)(handle, info) >= 0)
        align = U.from_buffer(info, 16).value
        cap = 256 << 10
        require(0 < align <= cap and not align & (align - 1))
        buf = api("AllocateAlignedBuffer", P, Q, result=P)(handle, min(remaining, cap))
        require(buf)
        try:
            while remaining:
                n = cap - offset % align if remaining > cap else remaining
                for i in range(0, n, chunk):
                    length = min(n - i, chunk)
                    block = base64.b64decode(
                        rpc("read", path, offset=offset + i, length=length),
                        validate=True,
                    )
                    require(len(block) == length)
                    c.memmove(buf + i, block, length)
                require(
                    api("WriteFileData", P, P, P, Q, U)(
                        handle, data + 36, buf, offset, n
                    )
                    >= 0
                )
                offset += n
                remaining -= n
            return 0
        finally:
            api("FreeAlignedBuffer", P, result=None)(buf)

    ctx = P()
    require(
        api("MarkDirectoryAsPlaceholder", W, P, P, P)(
            str(root), None, None, B(uuid.uuid4().bytes_le)
        )
        >= 0,
        "Enable Client-ProjFS on NTFS",
    )
    require(
        api("StartVirtualizing", W, P, P, P, P)(str(root), table, None, None, ref(ctx))
        >= 0,
        "ProjFS startup failed",
    )
    try:
        yield
    finally:
        api("StopVirtualizing", P, result=None)(ctx)


def _winfsp_drive(prefix, thread):
    # Match this mount's nonce, not the first drive added by any session.
    query = call(kernel, "QueryDosDeviceW", U, W, W, U)
    buf = c.create_unicode_buffer(1024)
    suffix = prefix.replace("/", "\\")
    deadline = time.monotonic() + 8
    while thread.is_alive() and time.monotonic() < deadline:
        for letter in "ZYXWVUTSRQPONMLKJIHGFEDCBA":
            drive = letter + ":"
            if (
                query(drive, buf, len(buf))
                and buf.value.startswith("\\Device\\Volume{")
                and buf.value.endswith(suffix)
            ):
                return drive
        time.sleep(0.025)
    raise RuntimeError(
        "WinFsp drive unavailable. Check the driver and free drive letters."
    )


@contextlib.contextmanager
def winfsp(root, security, operations):
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\WinFsp",
        access=winreg.KEY_READ | winreg.KEY_WOW64_32KEY,
    ) as key:
        folder = Path(winreg.QueryValueEx(key, "InstallDir")[0])
    require(folder.is_absolute())
    arch = "a64" if os.environ["PROCESSOR_ARCHITECTURE"] == "ARM64" else "x64"
    lib = c.CDLL(str(folder / "bin" / f"winfsp-{arch}.dll"))
    crt = c.CDLL("ucrtbase")
    noop = c.CFUNCTYPE(I, P)(lambda _: 0)
    env = (P * 9)(
        ord("W"),
        c.cast(crt.malloc, P),
        c.cast(crt.free, P),
        c.cast(noop, P),
        c.cast(noop, P),
    )
    # WinFsp disk devices reject AppContainer traversal (winfsp#705).
    # Its local redirector uses the same callbacks and per-volume DACL.
    prefix = "/best-sandbox/" + uuid.uuid4().hex
    target = b"*"  # Let the driver allocate a free drive atomically.
    argv = (c.c_char_p * 4)(
        b"best-sandbox",
        b"-o",
        (
            f"VolumePrefix={prefix},uid=-1,gid=-1,FileInfoTimeout=0,FileSecurity={security}"
        ).encode(),
        None,
    )
    args = (Q * 3)(3, c.addressof(argv), 0)

    def invoke(name, ret, *params):
        return call(lib, "fsp_fuse_" + name, ret, *([P] * (1 + len(params))))(
            env, *params
        )

    ch = invoke("mount", P, target, args)
    require(ch, "WinFsp mount failed")
    try:
        handle = invoke("new", P, ch, args, operations, c.sizeof(operations), None)
        invoke("opt_free_args", None, args)
        require(handle, "WinFsp creation failed")
        thread = threading.Thread(target=invoke, args=("loop", I, handle), daemon=True)
        thread.start()
        try:
            drive = _winfsp_drive(prefix, thread)
            try:
                os.symlink(drive + "\\files", root, target_is_directory=True)
            except OSError as exc:
                if exc.winerror == 1314:
                    raise RuntimeError(
                        "WinFsp requires permission to create directory symlinks"
                    ) from exc
                raise
            try:
                yield
            finally:
                root.unlink()
        finally:
            invoke("exit", None, handle)
            thread.join(4)
            require(not thread.is_alive(), "WinFsp cleanup failed")
            invoke("destroy", None, handle)
    finally:
        invoke("unmount", None, target, ch)
