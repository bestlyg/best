"""Run against an explicit, trusted TOML file. Use --reuse for a warm VM pool."""

import argparse
import asyncio
import json
from pathlib import Path

from best_sandbox import Command, SandboxConfig
from best_vfs import MemoryVolume, VolumeCapabilities
from best_sandbox.backends import backend_from_config, diagnose_backend
from pydantic import BaseModel, RootModel

Text = RootModel[str]


class NoArgs(BaseModel, extra="forbid"):
    pass


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "config", nargs="?", default=Path(__file__).with_name("sandbox.toml")
    )
    parser.add_argument("--reuse", action="store_true", help="expect the same cloud VM")
    parser.add_argument(
        "--diagnose", action="store_true", help="only inspect host prerequisites"
    )
    args = parser.parse_args()
    cfg = SandboxConfig.from_file(args.config)
    if args.diagnose:
        report = diagnose_backend(backend_from_config(cfg.backend))
        print(json.dumps(report))
        if report["missing"]:
            raise SystemExit(1)
        return
    # The optional check needs a backend with callbacks and positive idle_seconds.
    commands = [
        Command(
            "job_label",
            input=NoArgs,
            output=Text,
            handler=lambda scope, _: Text(scope.execution_id),
        )
    ]
    box = cfg.create(
        mounts={"/input": MemoryVolume({"value": "21"})},
        commands=commands if args.reuse else [],
    )
    try:
        async with box.spawn(
            mounts={
                "/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())
            },
            session_id="first",
            execution_id="one",
        ) as s:
            assert s.instance_id is None
            r = await s.bash(
                'cat "$PROBE_INPUT" > workspace/x', env={"PROBE_INPUT": "input/value"}
            )
            if r.exit_code:
                raise RuntimeError(r.stderr)
            await s.vfs.write_file(
                "/workspace/probe.py", "print(2*int(open('workspace/x').read()))"
            )
            result = await s.run_file("/workspace/probe.py")
            assert result.exit_code == 0 and result.stdout.strip() == "42", result
            if args.reuse:
                instance = s.instance_id
                assert instance and (await s.bash("job_label")).stdout == "one"
        async with box.spawn(
            mounts={
                "/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())
            },
            session_id="second",
            execution_id="two",
        ) as s:
            assert s.instance_id is None
            assert all(e.name != "x" for e in await s.vfs.listdir("/workspace"))
            if args.reuse:
                # Check the guest view and the new callback scope on the same VM.
                result = await s.bash("test ! -e workspace/x && job_label")
                assert result.exit_code == 0 and result.stdout == "two", result
                assert s.instance_id == instance
    finally:
        await box.close()
    print(box.backend.name, "reuse ok" if args.reuse else "ok")


asyncio.run(main())
