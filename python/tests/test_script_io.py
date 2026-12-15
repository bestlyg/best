import json

import best_sandbox as b
import pytest
from pydantic import BaseModel, RootModel

pytestmark = pytest.mark.asyncio


async def test_script_input_and_sibling_import():
    box = b.Sandbox.create()
    async with box.spawn() as s:
        await s.mkdir("/workspace/out")
        await s.write_file("/workspace/module.py", "value=17")
        await s.write_file(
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
    query: str
    list: bool = False
    within: str | None = None
    output: str | None = None


async def test_command_file_bridge():
    def run(scope, request):
        if request.list:
            return RootModel[str](request.query)
        assert request.within == "seed\n" and request.output == "list.tsv"
        return RootModel[str]("x" * (8 << 20))

    cmd = b.Command(
        "scout",
        Lookup,
        RootModel[str],
        run,
        positionals=["query"],
        file_input="within",
        file_output="output",
    )
    box = b.Sandbox.create(commands=[cmd], workspace_mode="incremental")
    async with box.spawn() as s:
        for args in ["report --list", "--query report --list", "--list report"]:
            assert (await s.bash("scout " + args)).stdout == "report"
        assert (await s.bash("scout a --query b --list")).exit_code == 2
        r = await s.bash(
            "mkdir tmp; cd tmp && echo seed > prior.tsv && scout query --within prior.tsv --output list.tsv && wc -c < list.tsv",
            cwd="/workspace",
        )
        assert r.exit_code == 0, r
        assert int(r.stdout) == 8 << 20
        assert len(await s.download("/workspace/tmp/list.tsv")) == 8 << 20
    await box.close()
