"""Exercise Linux policy with the Python execution module."""

import asyncio
import os
import sys

import best_sandbox as b
import best_vfs as vfs
import pytest
from pydantic import BaseModel, RootModel
from volume_fixtures import work_mounts

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(sys.platform != "linux", reason="Linux isolation"),
]


class NoArgs(BaseModel):
    pass


async def exercise_linux(backend, private_path, socket_path, net_inode):
    limits = b.ResourceLimits(
        memory_bytes=256 << 20, cpu_seconds=2, file_bytes=1 << 20, processes=128
    )
    box = b.Sandbox.create(
        backend=backend,
        limits=limits,
        commands=[
            b.Command(
                "approved",
                NoArgs,
                RootModel[str],
                lambda scope, req: RootModel[str]("ok"),
            )
        ],
    )
    try:
        async with box.spawn(
            mounts={
                **work_mounts(),
                "/skills": vfs.MemoryVolume({"data": "fixture", "check.py": PROBE}),
            }
        ) as session:
            r = await session.run_file(
                "/skills/check.py",
                argv=[private_path, socket_path, str(net_inode)],
                timeout=30,
            )
            assert r.exit_code == 0 and r.stdout == "isolated\n", r
            r = await session.bash(
                "test ! -e /tmp/private-marker && test ! -e /tmp/office.sock && approved && cat workspace/out"
            )
            assert r.exit_code == 0 and r.stdout == "okreport", r
    finally:
        await box.close()


async def test_required_isolation(tmp_path, monkeypatch):
    uid = os.geteuid()
    secret = tmp_path / "private"
    secret.write_text("host")
    monkeypatch.setenv("BEST_PRIVATE_MARKER", "host")
    path = str(tmp_path / "host.sock")
    async with await asyncio.start_unix_server(
        lambda _, writer: writer.close(), path=path
    ):
        _, writer = await asyncio.open_unix_connection(path)
        writer.close()
        await writer.wait_closed()
        await exercise_linux(
            b.LinuxSandboxBackend(volume_mode="sync"),
            str(secret),
            path,
            os.stat("/proc/self/ns/net").st_ino,
        )
    assert os.geteuid() == uid and secret.read_text() == "host"


async def test_missing_isolation_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    backend = b.LinuxSandboxBackend(volume_mode="sync")
    box = b.Sandbox.create(backend=backend)
    try:
        async with box.spawn() as session:
            with pytest.raises(RuntimeError, match="Bubblewrap"):
                await session.bash("echo forbidden")
    finally:
        await box.close()


PROBE = r"""
import errno,os,resource,socket,sys
from pathlib import Path
private,endpoint,net=sys.argv[1:]
assert os.geteuid()==os.getegid()==65534
assert os.umask(0o077)==0o077
status=dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
assert int(status["NoNewPrivs"])==1 and int(status["Seccomp"])==2
assert all(int(status[k],16)==0 for k in ["CapEff","CapInh","CapPrm","CapAmb"])
for key,cap in [(resource.RLIMIT_CPU,2),(resource.RLIMIT_AS,256<<20),(resource.RLIMIT_FSIZE,1<<20),(resource.RLIMIT_NPROC,128)]:
    assert all(0<n<=cap for n in resource.getrlimit(key))
assert "BEST_PRIVATE_MARKER" not in os.environ
assert not any(Path(p).exists() for p in [private,"/etc/passwd","/proc/1/root"+private])
assert int(net)!=os.stat("/proc/self/ns/net").st_ino
assert Path("/skills/data").read_text()=="fixture" and not os.access("/skills/data",os.W_OK)
with socket.socket(socket.AF_UNIX) as client, socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as datagram:
    for method,args in [(client.connect,(endpoint,)),(datagram.sendto,(b"x",endpoint))]:
        try:method(*args)
        except OSError as exc:assert exc.errno==errno.EPERM
        else:raise AssertionError("unapproved endpoint")
with socket.socket(socket.AF_UNIX) as listener:
    listener.bind("/tmp/office.sock")
    listener.listen(1)
a,b=socket.socketpair()
with a,b:
    a.sendall(b"ok")
    assert b.recv(2)==b"ok"
Path("/tmp/private-marker").touch()
Path("workspace/out").write_text("report")
print("isolated")
"""
