import json

import best_sandbox as b
import pytest
from pydantic import BaseModel
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


async def test_script_input_and_sibling_import():
    box = b.Sandbox.create()
    async with box.spawn(mounts=work_mounts()) as s:
        await s.vfs.mkdir("/workspace/out")
        await s.vfs.write_file("/workspace/module.py", "value=17")
        await s.vfs.write_file(
            "/workspace/test.py",
            "import json,sys,os,module;print(json.dumps([module.value,sys.argv[1:],json.load(sys.stdin),os.path.basename(os.getcwd())]))",
        )
        args = [" --a", "$(echo no)", "-e", 'a"b\\', "中文", ""]
        r = await s.run_file(
            "/workspace/test.py", argv=args, cwd="/workspace/out", stdin='{"k":3}'
        )
        assert r.exit_code == 0, r
        assert json.loads(r.stdout) == [17, args, {"k": 3}, "out"]
        r = await s.bash(
            'read -r data; printf "%s|%s" "$1" "$data"', stdin="a b\n", argv=["-xyz"]
        )
        assert r.stdout == "-xyz|a b", r
        assert (await s.bash('echo "$1"', argv=["-n0"])).stdout == "-n0\n"
        for opts in [
            {"cwd": "/tmp"},
            {"cwd": "/workspace/../other"},
            {"argv": "a"},
            {"argv": ["x\0"]},
        ]:
            with pytest.raises((ValueError, PermissionError)):
                await s.bash("true", **opts)
    await box.close()


class Lookup(BaseModel):
    query: list[str]
    list: bool = False
    within: str | None = None
    output: str | None = None


class FileAnswer(BaseModel):
    stdout: str
    file: str | None = None
    stderr: str = ""
    exit_code: int = 0


async def test_command_file_bridge():
    def run(scope, request):
        if request.list:
            return FileAnswer(stdout=" ".join(request.query))
        if request.query == ["fail"]:
            return FileAnswer(
                stdout="partial", stderr="no data", exit_code=7, file="wrong"
            )
        assert request.within == "seed\n"
        return FileAnswer(
            stdout="matched 1\n",
            file="x" * (8 << 20) if request.output == "list.tsv" else "small",
        )

    cmd = b.Command(
        "scout",
        Lookup,
        FileAnswer,
        run,
        positionals=["query"],
        file_input="within",
        file_output="output",
        result_mode="streams",
    )
    box = b.Sandbox.create(commands=[cmd], workspace_mode="incremental")
    async with box.spawn(mounts=work_mounts()) as s:
        for args in ["report --list", "--query report --list", "--list report"]:
            assert (await s.bash("scout " + args)).stdout == "report"
        assert (await s.bash("scout a --query b --list")).exit_code == 2
        assert (await s.bash("scout north east --list")).stdout == "north east"
        r = await s.bash(
            "mkdir tmp; cd tmp && echo seed > prior.tsv && scout query --within prior.tsv --output list.tsv && wc -c < list.tsv",
            cwd="/workspace",
        )
        assert r.exit_code == 0, r
        summary, count = r.stdout.splitlines()
        assert summary == "matched 1" and int(count) == 8 << 20
        result = await s.bash(
            "scout query --within prior.tsv --output=small && cat small",
            cwd="/workspace/tmp",
        )
        assert result.stdout == "matched 1\nsmall"
        failed = await s.bash(
            "scout query --within prior.tsv --output missing/file", cwd="/workspace/tmp"
        )
        assert failed.exit_code != 0 and not failed.stdout
        invalid = await s.bash(
            "scout report --list --output list.tsv", cwd="/workspace/tmp"
        )
        assert invalid.exit_code == 1 and not invalid.stdout
        failed = await s.bash("scout fail --output list.tsv", cwd="/workspace/tmp")
        assert (failed.exit_code, failed.stdout, failed.stderr) == (
            7,
            "partial",
            "no data",
        )
        assert len(await s.vfs.download("/workspace/tmp/list.tsv")) == 8 << 20
    await box.close()


async def test_stream_budgets_and_chunked_file():
    limit = 1_000_000
    summary = "数" * 333_333 + "\n"
    error = "检" * 333_333 + "\n"
    body = "x" * (8 << 20)

    def run(scope, req):
        if req.query == ["small"]:
            return FileAnswer(stdout=summary[:28_097] + "\n", file=body[:83_215])
        return FileAnswer(
            stdout=summary + ("!" if req.query == ["stdout"] else ""),
            stderr=error + ("!" if req.query == ["stderr"] else ""),
            file=body if req.query == ["large"] else "wrong",
        )

    cmd = b.Command(
        "search",
        Lookup,
        FileAnswer,
        run,
        positionals=["query"],
        file_output="output",
        result_mode="streams",
    )
    box = b.Sandbox.create(
        commands=[cmd],
        workspace_mode="incremental",
        workspace_commit="completed",
        limits=b.ResourceLimits(output_bytes=limit, stderr_bytes=limit),
    )
    async with box.spawn(mounts=work_mounts()) as s:
        result = await s.bash("search small --output workspace/list")
        assert result.exit_code == 0 and len(result.stdout.encode()) == 84_292
        assert len(await s.vfs.download("/workspace/list")) == 83_215
        result = await s.bash(
            'search large --output workspace/list && test "$(wc -c < workspace/list)" -eq 8388608',
            timeout=90,
        )
        assert (
            result.exit_code == 0
            and result.stdout == summary
            and result.stderr == error
        )
        for key in ["stdout", "stderr"]:
            failed = await s.bash(f"search {key} --output workspace/list")
            assert failed.exit_code == 1 and not failed.stdout
            assert failed.stderr == "Invalid command output\n"
            assert await s.vfs.download("/workspace/list") == body.encode()
    await box.close()
