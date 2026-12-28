"""Two independent SDK processes exercising the same broker and duplex session."""

import asyncio
import os
import tempfile
from pathlib import Path

import best_sandbox as b
import best_vfs as vfs
import pytest


@pytest.mark.skipif(os.name == "nt", reason="Unix manager")
@pytest.mark.asyncio
async def test_managed_node_with_python_lease():
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        path = Path(tmp) / "m"
        manager = b.InstanceManager(
            b.local_backend(volume_mode="sync"), path, max_instances=1, max_leases=2
        )
        await manager.start()
        box = b.Sandbox.create(backend=b.ManagedBackend(path), identity="shared")
        try:
            async with box.spawn(
                mounts={
                    "/workspace": vfs.MemoryVolume(
                        capabilities=vfs.VolumeCapabilities.read_write()
                    )
                },
                defer_compute=False,
            ) as session:
                proc = await asyncio.create_subprocess_exec(
                    "node",
                    "--input-type=module",
                    "-e",
                    r"""
                import assert from "node:assert/strict"
                import {z} from "zod"
                import {ManagedBackend, Sandbox, Command} from "best-sandbox"
                import {MemoryVolume, VolumeCapabilities} from "best-vfs"
                const backend=new ManagedBackend(process.argv[1],"sync");
                const events=[];
                const box=Sandbox.create({backend,identity:"shared",workspaceMode:"incremental",
                 plugins:[{onWorkspaceTransfer:e=>events.push(e)}],
                 commands:[new Command("reply",{input:z.object({text:z.string()}),output:z.string(),handler:(_,req)=>req.text})]});
                const s=await box.spawn({mounts:{"/workspace": new MemoryVolume({}, {capabilities:VolumeCapabilities.readWrite()})}});
                try{
                  await s.vfs.upload("/workspace/input",Buffer.alloc(9<<20,42));
                  const r=await s.bash("cp input output;reply --text complete",{cwd:"/workspace"});
                  assert.equal(r.stdout,"complete");
                  assert.equal((await s.vfs.download("/workspace/output")).length,9<<20);
                  assert.equal(events[0].sentBytes,9<<20);assert.equal(events[0].receivedBytes,9<<20);
                  assert.equal((await backend.status())[0].leases,2);
                  process.stdout.write(s.instanceId);
                }finally{await s.close();await box.close();}
                """,
                    str(path),
                    stdout=-1,
                    stderr=-1,
                    cwd=Path(__file__).resolve().parents[1],
                )
                try:
                    out, err = await asyncio.wait_for(proc.communicate(), 40)
                    assert proc.returncode == 0, err.decode()
                    assert out.decode() == session.instance_id
                    assert await session.vfs.listdir("/workspace") == []
                finally:
                    if proc.returncode is None:
                        proc.kill()
                        await proc.wait()
        finally:
            await manager.close()
            await box.close()
