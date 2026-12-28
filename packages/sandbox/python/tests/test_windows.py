"""Portable routing tests and opt-in integration against real Windows mounts."""

import base64
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import best_sandbox as b
import best_vfs as vfs
import pytest
from pydantic import BaseModel, RootModel
from volume_fixtures import work_mounts

Text = RootModel[str]


class Value(BaseModel, extra="forbid"):
    value: int


class NoArgs(BaseModel, extra="forbid"):
    pass


ROOT = Path(__file__).resolve().parents[2]


def test_backend_configuration(monkeypatch):
    for name, cls in (
        ("winfsp", b.WinFspBackend),
        ("wsl", b.WSLBackend),
        ("projfs", b.ProjFSBackend),
    ):
        mode = "projfs" if name == "projfs" else "fuse"
        assert cls().volume_mode == mode
        box = b.SandboxConfig.from_file(ROOT / "contracts" / f"{name}.toml").create()
        assert isinstance(box.backend, cls)
        assert box.backend.name == name and box.backend.volume_mode == mode
        assert cls(volume_mode="sync").volume_mode == "sync"
        with pytest.raises(ValueError):
            cls(volume_mode="other")
        with pytest.raises(TypeError):
            b.SandboxConfig(
                {"backend": {"type": name, name: {"unexpected": 1}}}
            ).create()
    for invalid in ("fuse", "webdav"):
        with pytest.raises(ValueError):
            b.ProjFSBackend(volume_mode=invalid)
    for cls in (
        b.WSLBackend,
        b.WinFspBackend,
        b.MacOSSandboxBackend,
        b.LinuxSandboxBackend,
    ):
        with pytest.raises(ValueError):
            cls(volume_mode="projfs")
    for invalid in ("--help", "", "Ubuntu\n", "a/b", "a;b", "A" * 129, 1):
        with pytest.raises(ValueError):
            b.WSLBackend(distribution=invalid)
    monkeypatch.setattr(b.backends, "sys", SimpleNamespace(platform="win32"))
    assert isinstance(b.local_backend(), b.WSLBackend)
    with pytest.raises(TypeError):
        b.local_backend(image="local")
    local = {"type": "local", "docker": {"image": "local"}}
    assert b.SandboxConfig({"backend": local}).create().backend.name == "wsl"
    explicit = {**local, "type": "docker"}
    assert b.SandboxConfig({"backend": explicit}).create().backend.name == "docker"
    for kind in ("linux", "docker"):
        with pytest.raises(TypeError):
            b.SandboxConfig(
                {"backend": {"type": kind, kind: {"python": "unknown"}}}
            ).create()
    local["wsl"] = {"image": "invalid"}
    with pytest.raises(TypeError):
        b.SandboxConfig({"backend": local}).create()
    local["wsl"] = {"distribution": "Ubuntu 24.04"}
    assert (
        b.SandboxConfig({"backend": local}).create().backend.distribution
        == "Ubuntu 24.04"
    )


@pytest.mark.asyncio
async def test_win_not_available_never_uses_host(monkeypatch):
    monkeypatch.setattr(b.backends, "sys", SimpleNamespace(platform="darwin"))
    for backend in (b.ProjFSBackend(), b.WinFspBackend(), b.WSLBackend()):
        box = b.Sandbox.create(backend=backend)
        with pytest.raises(RuntimeError, match="Windows host"):
            async with box.spawn(defer_compute=False):
                pytest.fail("unexpected host fallback")
        assert not box.list()
    for backend in (b.WinFspBackend(), b.ProjFSBackend()):
        with pytest.raises(NotImplementedError, match="commands"):
            async with b.Sandbox.create(
                backend=backend,
                commands=[
                    b.Command(
                        "test_cmd",
                        input=NoArgs,
                        output=Text,
                        handler=lambda *_: Text("no"),
                    )
                ],
            ).spawn():
                pytest.fail("Native Windows does not expose host commands")


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["winfsp", "wsl", "projfs"])
async def test_windows_transport_and_live_callback(monkeypatch, tmp_path, name):
    wsl = name == "wsl"
    monkeypatch.setattr(b.backends, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setenv("SystemRoot", str(tmp_path))

    async def transport(argv, cfg, dispatch, *, stop_on_eof):
        assert stop_on_eof
        assert cfg["code"] == "echo 42" and cfg["env"] == {"TEST": "42"}
        assert cfg["mounts"]["input"] == {
            "mode": "projfs" if name == "projfs" else "fuse",
            "writable": False,
        }
        assert cfg["mounts"]["workspace"]["mode"] == "sync"
        if wsl:
            assert argv == [
                str(tmp_path / "System32" / "wsl.exe"),
                "--distribution",
                "My Distro",
                "--cd",
                "/",
                "--exec",
                "/bin/sh",
                "-c",
                'grep -qi microsoft-standard /proc/sys/kernel/osrelease || exit 1; exec python3 -IB "$(wslpath -u "$1")"',
                "sdk",
                b.backends._WORKER[-1],
            ]
            assert cfg["backend"] == "linux"
            command = await dispatch(
                {"op": "command", "name": "demo", "args": ["--value", "42"]}
            )
            assert command["stdout"] == "42"
        else:
            assert argv == b.backends._WORKER
            assert cfg["backend"] == name and cfg["python"] == "python.exe"
        if name == "projfs":
            assert cfg["mounts"]["output"]["writable"]
            assert cfg["mounts"]["output"]["files"] == {"x": "eA=="}
            assert await dispatch(
                {"op": "volume", "method": "list", "path": "/input/", "details": True}
            ) == {
                "entries": [{"name": "file", "type": "file", "size": 4}],
                "next": None,
            }
            assert await dispatch(
                {"op": "volume", "method": "stat", "path": "/input/file"}
            ) == {"size": 4}
            for path in ("/input/secret", "/output/x", "/workspace/x"):
                with pytest.raises(PermissionError):
                    await dispatch(
                        {
                            "op": "volume",
                            "method": "read",
                            "path": path,
                            "offset": 0,
                            "length": 1,
                        }
                    )
        data = await dispatch(
            {
                "op": "volume",
                "method": "read",
                "path": "/input/file",
                "offset": 1,
                "length": 2,
            }
        )
        assert base64.b64decode(data) == b"42"
        return {"exitCode": 0, "stdout": "ok", "trees": {}}

    monkeypatch.setattr(b.backends, "execute_process", transport)
    backend = (
        b.WSLBackend(distribution="My Distro")
        if wsl
        else (b.ProjFSBackend if name == "projfs" else b.WinFspBackend)(
            python="python.exe"
        )
    )
    backend.name = "renamed"
    mounts = {"/input": vfs.MemoryVolume({"file": "-42-", "secret": "hidden"})}
    if name == "projfs":
        mounts["/output"] = vfs.MemoryVolume(
            {"x": "x"}, capabilities=vfs.VolumeCapabilities.read_write()
        )
    box = b.Sandbox.create(
        backend=backend,
        mounts=mounts,
        permissions=b.SandboxPermissions(deny_read=("/input/secret",)),
        commands=[
            b.Command(
                "demo",
                input=Value,
                output=Text,
                handler=lambda scope, request: Text(str(request.value)),
            )
        ]
        if wsl
        else [],
    )
    async with box.spawn(mounts=work_mounts()) as s:
        assert (await s.bash("echo 42", env={"TEST": "42"})).stdout == "ok"
    await box.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["winfsp", "wsl", "projfs"])
async def test_real_windows(name, tmp_path):
    if sys.platform != "win32" or not os.getenv("BEST_TEST_" + name.upper()):
        pytest.skip("Requires Windows and configured " + name)
    secret = tmp_path / "private.txt"
    secret.write_text("not for the guest")
    box = b.SandboxConfig.from_file(ROOT / "contracts" / f"{name}.toml").create(
        runtimes=["bash", "python", "js"],
        mounts={
            "/input": vfs.MemoryVolume({"x": "42"}),
            "/output": vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write()),
        },
        commands=[
            b.Command("demo", input=NoArgs, output=Text, handler=lambda *_: Text("42"))
        ]
        if name == "wsl"
        else [],
    )
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            result = await s.python(
                "from pathlib import Path\nimport os\n"
                "assert os.listdir('input') == ['x']\n"
                "assert os.listdir('output') == []\n"
                "assert Path('input/x').read_text()==os.environ['EXPECTED']\n"
                "try: Path('input/x').write_text('0')\n"
                "except OSError: pass\n"
                "else: raise AssertionError('read-only mount')\n"
                "Path('output/a').write_text('42')\n"
                "assert Path('output/a').read_text() == '42'\n"
                "scratch = Path(os.environ['TMPDIR'])\n"
                "assert scratch.is_dir() and scratch != Path(os.environ['BEST_SANDBOX_ROOT']) / 'workspace'\n"
                "(scratch / 'temp').write_text('42')\n"
                "work = Path(os.environ['BEST_SANDBOX_ROOT']) / 'workspace'\n"
                "assert work.name == 'workspace'\n"
                "(work / 'ok').write_text((scratch / 'temp').read_text())\n"
                "print(os.getcwd())",
                env={"EXPECTED": "42"},
            )
            assert result.exit_code == 0, result
            if name != "wsl":
                assert not Path(result.stdout.strip()).exists()
            assert await s.vfs.read_file("/output/a") == "42"
            assert await s.vfs.read_file("/workspace/ok") == "42"
            if name != "wsl":
                result = await s.js(
                    'import { tmpdir } from "node:os";'
                    'import { join } from "node:path";'
                    'import { writeFileSync, readFileSync } from "node:fs";'
                    "const env = process.env;"
                    "if (tmpdir() !== env.TMPDIR || tmpdir() !== env.TEMP || tmpdir() !== env.TMP"
                    ' || tmpdir() === env.BEST_SANDBOX_ROOT) throw Error("unexpected temp");'
                    'writeFileSync(join(tmpdir(), "probe"), "42");'
                    'console.log(readFileSync(join(env.TMPDIR, "probe"), "utf8"));'
                )
                assert result.exit_code == 0 and result.stdout.strip() == "42", result
                result = await s.python(f"open({str(secret)!r}).read()")
                assert result.exit_code and "PermissionError" in result.stderr, result
            else:
                assert (await s.bash("demo")).stdout == "42"
            result = await s.python(
                "open('workspace/ok','w').write('0')\nraise SystemExit(7)"
            )
            assert (
                result.exit_code == 7 and await s.vfs.read_file("/workspace/ok") == "42"
            )
    finally:
        await box.close()


@pytest.mark.asyncio
async def test_windows_volume_names():
    from best_vfs.volumes import _windows_component

    for name in ("a:stream", "d:", "LPT1.txt", "NUL", "con .txt", "x ", "x."):
        with pytest.raises(PermissionError):
            _windows_component(name)
    v = vfs.MemoryVolume({"one/two/three": "ok"})
    assert await v.listdir("one") == [vfs.VolumeEntry("two", "directory")]
    assert await v.listdir("one/two") == [vfs.VolumeEntry("three", "file", 2)]
