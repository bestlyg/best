"""The exact uploaded file must work without the SDK or another SDK's interpreter."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(
    sys.platform not in {"darwin", "linux"}, reason="Unix module"
)


@pytest.fixture(params=["python", "node"])
def invoke(tmp_path, request):
    if request.param == "python":
        source = ROOT / "python/src/best_sandbox/_execution.py"
        argv = [sys.executable, "-IB"]
    else:
        source = ROOT / "typescript/dist/execution.mjs"
        argv = [shutil.which("node")]
    worker = tmp_path / ("isolated" + source.suffix)
    shutil.copyfile(source, worker)
    tools = tmp_path / "bin"
    tools.mkdir()
    if sys.platform == "linux" and (bwrap := shutil.which("bwrap")):
        (tools / "bwrap").symlink_to(bwrap)

    def call(**updates):
        frame = {
            "protocol": 10,
            "kind": "bash",
            "code": 'printf "%s" "$VALUE"; printf ok > workspace/file',
            "backend": "macos" if sys.platform == "darwin" else "linux",
            "env": {"VALUE": "hello"},
            "timeout": 5,
            "maxOutput": 128,
            "mounts": {"workspace": {"mode": "sync", "files": {}, "writable": True}},
            "denyWrite": [],
            "commands": [],
            "argv": [],
            "limits": {},
        }
        frame.update(updates)
        # AgentENV sends the request in a regular file and has no callback stream.
        path = tmp_path / "request"
        path.write_text(json.dumps(frame) + "\n")
        with path.open("rb") as stream:
            return subprocess.run(
                [*argv, worker],
                cwd=tmp_path,
                stdin=stream,
                env={**os.environ, "PATH": str(tools)},
                capture_output=True,
                check=False,
                timeout=12,
                text=True,
            )

    return call


def test_standalone_module(invoke):
    if sys.platform == "linux" and not shutil.which("bwrap"):
        pytest.skip("Bubblewrap required")
    proc = invoke()
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)["result"]
    assert result["exitCode"] == 0 and result["stdout"] == "hello"
    assert result["trees"] == {"workspace": {"file": "b2s="}}


@pytest.mark.parametrize(
    "updates, reason",
    [
        ({"protocol": 0}, "Invalid protocol"),
        ({"entry": "/unmounted/main.sh", "code": ""}, "Unknown mount"),
        ({"entry": "/workspace/main.py", "code": ""}, "Invalid script entry"),
        ({"entry": "/workspace/main.sh", "code": ""}, "Missing script entry"),
        ({"kind": "invalid"}, "Unknown runtime"),
        ({"env": {"NODE_OPTIONS": "forbidden"}}, "Invalid environment"),
        (
            {
                "mounts": {
                    "workspace": {"mode": "bind", "source": "/tmp", "writable": False}
                }
            },
            "Invalid bind",
        ),
        (
            {
                "mounts": {
                    "workspace": {
                        "mode": "sync",
                        "source": "/tmp",
                        "files": {},
                        "writable": True,
                    }
                }
            },
            "Invalid bind",
        ),
        (
            {"mounts": {"workspace": {"mode": "invalid", "writable": False}}},
            "Unsupported live mount",
        ),
    ],
)
def test_reject_invalid_request_before_script(invoke, updates, reason):
    proc = invoke(**updates)
    assert proc.returncode != 0 and not proc.stdout
    assert reason in proc.stderr


def test_refuse_symlink_in_result(invoke):
    if sys.platform == "linux" and not shutil.which("bwrap"):
        pytest.skip("Bubblewrap required")
    proc = invoke(code="ln -s /bin/bash workspace/link")
    assert proc.returncode != 0 and not proc.stdout
    assert "Unsafe sandbox file" in proc.stderr
