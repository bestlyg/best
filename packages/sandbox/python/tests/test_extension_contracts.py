import json
from pathlib import Path

import best_sandbox as b
import best_vfs as vfs
import pytest
from best_sandbox._budget import Budget
from best_sandbox._metadata import DirectoryCache
from best_sandbox._staging import StagedFiles
from best_sandbox.testing import check_backend_contract, check_volume_contract

pytestmark = pytest.mark.asyncio
cases = json.loads((Path(__file__).parents[2] / "contracts/bridge.json").read_text())


async def test_contracts():
    await check_volume_contract(
        vfs.MemoryVolume(cases["input"], capabilities=vfs.VolumeCapabilities.read_write()),
        writable=True,
    )
    with pytest.raises(AssertionError):
        await check_volume_contract(vfs.MemoryVolume({"wrong": "sample"}))

    async def execute(job):
        failed = "exit 7" in job.code
        return b.SyncResult(
            exit_code=7 if failed else 0,
            files={"/output/contract.txt": b"bad" if failed else b"ok"},
        )

    await check_backend_contract(b.SyncBackend(execute))


async def test_execution_reader_batch_and_permissions():
    class Source(vfs.Volume):
        calls = views = 0

        async def listdir(self, path):
            return [
                vfs.VolumeEntry(name, "file")
                for name in sorted(cases["visible"] + [cases["hidden"]])
            ]

        async def read(self, *args, **kwargs):
            raise AssertionError("unexpected download")

        def execution_view(self):
            self.views += 1
            return self

        async def metadata_sizes(self, paths):
            self.calls += 1
            assert paths == cases["visible"]
            return cases["sizes"]

    v = Source()
    fs = b.VirtualFileSystem(
        {"/src": v},
        permissions=b.SandboxPermissions(deny_read=("/src/" + cases["hidden"],)),
    )
    for _ in range(2):
        budget = Budget(b.ResourceLimits())
        try:
            cache = DirectoryCache(fs, budget)
            for _ in range(2):
                page = await cache.page("/src", 0, True)
                assert [e["size"] for e in page["entries"]] == cases["sizes"]
        finally:
            budget.close()
    assert (v.views, v.calls) == (2, 2)
    assert v.range_mode == "whole"


async def test_shared_backend_does_not_bypass_response_limits():
    backend = b.SandboxBackend.create(
        name="third-party", run=lambda *_: None, shared_sync_input=True
    )
    fs = b.VirtualFileSystem({"/src": vfs.MemoryVolume(cases["input"])})
    stage = StagedFiles(
        fs,
        b.ResourceLimits(workspace_bytes=cases["syncBytes"]),
        False,
        backend.shared_sync_input,
    )
    await stage.prepare({"src": {"mode": "sync", "writable": True}})
    with pytest.raises(ValueError, match="limit"):
        stage.accept({"src": {"sample.txt": "MTIzNDU2Nzg="}})


async def test_preflight_only_checks_selected_builtin_and_mode():
    from best_sandbox.backends import diagnose_backend

    report = diagnose_backend(b.MicroVMBackend("test", ssh="/unavailable/private-name"))
    assert report["missing"] == ["SSH client"]
    assert report["manual"] and "private-name" not in str(report)
    for mode in ("sync", "fuse"):
        report = diagnose_backend(b.LinuxSandboxBackend(volume_mode=mode))
        assert ("/dev/fuse" in report["passed"] + report["missing"]) == (mode == "fuse")
    fake = b.SandboxBackend.create(name="docker", run=lambda *_: pytest.fail())
    assert diagnose_backend(fake) == {
        "passed": [],
        "missing": [],
        "manual": ["Custom backend requirements"],
    }
