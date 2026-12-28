"""A crashed host skips SDK finalizers. Use a private temp root for the child processes."""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest


@pytest.mark.skipif(os.name == "nt", reason="Unix guest with a private TMPDIR")
def test_reclaim_after_host_exit_without_closing(tmp_path):
    env = dict(os.environ, TMPDIR=str(tmp_path))
    code = """
import os, asyncio, sys
from best_sandbox import Sandbox, local_backend
from best_vfs import MemoryVolume, VolumeCapabilities

async def main():
    box = Sandbox.create(
        backend=local_backend(volume_mode="sync"),
        workspace_mode="incremental",
    )
    async with box.spawn(mounts={"/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())}) as session:
        await session.vfs.write_file("/workspace/message", "retained")
        result = await session.bash(
            'test -d "$TMPDIR" && cat "${BEST_SANDBOX_ROOT%/}/workspace/message"'
        )
        assert result.stdout == "retained", result
        if sys.argv[1] == 'crash':
            print(session._token, flush=True)
            os._exit(0)
    await box.close()

asyncio.run(main())
"""

    def run(action):
        return subprocess.check_output(
            [sys.executable, "-c", code, action], text=True, env=env, timeout=15
        ).strip()

    token = run("crash")
    root = Path(tmp_path) / f"best-sandbox-{os.geteuid()}"
    cache = root / f"best-work-{token}"
    marker = cache / ".execution-lease"
    assert marker.is_file()
    foreign = root / "bs-123456"
    foreign.mkdir(mode=0o700)
    (foreign / "keep").write_text("unmarked")
    old = time.time() - 25 * 3600
    # Simulate elapsed time without affecting the machine's shared temp directory.
    os.utime(root / ".last-scan", (old, old))
    run("normal")
    assert cache.exists()
    os.utime(marker, (old, old))
    os.utime(root / ".last-scan", (old, old))
    run("normal")
    assert not cache.exists()
    assert (foreign / "keep").read_text() == "unmarked"
