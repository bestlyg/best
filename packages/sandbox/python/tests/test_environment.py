import asyncio
import json
import os
from pathlib import Path

import pytest
from best_sandbox import Command, Sandbox, SandboxConfig, logger_plugin
from best_vfs import MemoryVolume
from best_sandbox._environment import guest_env
from pydantic import BaseModel, RootModel

Text = RootModel[str]


class Value(BaseModel, extra="forbid"):
    value: str


class NoArgs(BaseModel, extra="forbid"):
    pass


HERE = Path(__file__).resolve().parents[2] / "contracts"


@pytest.mark.asyncio
async def test_guest_files_callbacks_and_layers(monkeypatch, tmp_path):
    monkeypatch.setenv("HOST_ONLY_MARKER", "host")
    layer = tmp_path / "deployment.toml"
    layer.write_text('[sandbox.env]\nAPP_ENV = "production"\nREGION = "east"')
    config = SandboxConfig.from_files([HERE / "base.toml", HERE / "env.toml", layer])
    events = []

    class Log:
        def info(self, message):
            events.append(message)

    def show(scope, request: Value):
        assert request.value == "changed"
        return Text(scope.env["APP_ENV"])

    source = MemoryVolume(
        {
            "numbers.txt": "42",
            "read.py": 'import os; print(open(os.environ["INPUT_FILE"]).read())',
            "read.sh": 'printf "%s" "$APP_ENV"',
            "literal": "$APP_ENV",
            ".env": "APP_ENV=ignored",
        }
    )
    defaults = {"REGION": "west"}
    box = config.create(
        env=defaults,
        mounts={"/input": source},
        commands=[Command("show_value", input=Value, output=Text, handler=show)],
        services={"current": lambda scope, _: scope.env["APP_ENV"]},
        plugins=[logger_plugin(Log())],
    )
    defaults["REGION"] = "late"
    assert box.env["APP_ENV"] == "production"
    assert box.env["REGION"] == "west"
    values = {"APP_ENV": "session-marker"}
    async with (
        box.spawn(mounts={"/workspace": MemoryVolume()}, env=values) as s,
        box.spawn(mounts={"/workspace": MemoryVolume()}) as other,
    ):
        values["APP_ENV"] = "late"
        assert await s.call("current", None) == "session-marker"
        assert await other.call("current", None) == "production"
        with pytest.raises(TypeError):
            s.scope.env["APP_ENV"] = "changed"
        result = await s.bash(
            """set -e
test -z "$HOST_ONLY_MARKER"
test "$REGION" = west
test "$EMPTY_VALUE" = "" && test "${EMPTY_VALUE+x}" = x
test -d "$BEST_SANDBOX_ROOT"
printf "%s:" "$APP_ENV"
bash input/read.sh
python3 input/read.py
export APP_ENV=changed
show_value --value "$APP_ENV"
""",
            env={"APP_ENV": "call-marker"},
        )
        assert result.exit_code == 0, result.stderr
        assert result.stdout == "call-marker:call-marker42\ncall-marker"
        assert await s.vfs.read_file("/input/literal") == "$APP_ENV"
        value = "数据 ' \" = $(echo text)\n$HOME"
        result = await s.python(
            "import os; print(os.environ['APP_ENV'])", env={"APP_ENV": value}
        )
        assert result.stdout == value + "\n"
        assert (await s.bash('printf "%s" "$APP_ENV"')).stdout == "session-marker"
        assert "session-marker" not in repr(s.scope)
        assert "env" not in s.inspect()
    await box.close()
    assert os.environ["HOST_ONLY_MARKER"] == "host"
    assert all("session-marker" not in x and "call-marker" not in x for x in events)


@pytest.mark.asyncio
async def test_concurrent_environments():
    box = Sandbox.create(
        env={"LABEL": "default"},
        commands=[
            Command(
                "label",
                input=NoArgs,
                output=Text,
                handler=lambda scope, _: Text(scope.env["LABEL"]),
            )
        ],
    )
    async with box.spawn(env={"LABEL": "a"}) as a, box.spawn(env={"LABEL": "b"}) as b:
        results = await asyncio.gather(
            a.bash("label", env={"LABEL": "1"}),
            b.bash("label"),
            a.bash("label", env={"LABEL": "2"}),
            a.bash("label"),
        )
        assert [r.stdout for r in results] == ["1", "b", "2", "a"]
    await box.close()


@pytest.mark.asyncio
async def test_invalid_environment_rejected_before_execution():
    for name in json.loads((HERE / "env-invalid.json").read_text()):
        with pytest.raises(ValueError):
            Sandbox.create(env={name: "x"})
        with pytest.raises(ValueError):
            guest_env({name: "x"})
    with pytest.raises(TypeError):
        SandboxConfig({"env": []})
    for invalid in [
        {"X": 1},
        {"X": "bad\0text"},
        {"X": "\ud800"},
        {"X": "测" * 22000},
    ]:
        with pytest.raises(ValueError):
            SandboxConfig({"env": invalid})
    box = Sandbox.create()
    with pytest.raises(ValueError):
        async with box.spawn(env={"HOME": "x"}):
            pass
    async with box.spawn() as s:
        with pytest.raises(ValueError):
            await s.bash("true", env={"PATH": "x"})
        assert s.instance_id is None
        assert s.inspect()["executions"] == {}
    await box.close()
