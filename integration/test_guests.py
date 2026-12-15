"""Exercise the native Linux worker, staging and file roundtrip in both SDKs."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(sys.platform != "linux", reason="Guest needs Linux and Bubblewrap")
@pytest.mark.parametrize("language", ["py", "ts"])
@pytest.mark.parametrize("kind", ["microvm", "agentenv"])
def test_guest_probe(tmp_path, kind, language, monkeypatch):
    import os

    from best_sandbox.backends import _runner

    monkeypatch.setenv("PATH", str(_runner().parent) + os.pathsep + os.environ["PATH"])
    cli = tmp_path / "guest-cli"
    shutil.copyfile(ROOT / "integration" / "guest_cli.py", cli)
    cli.chmod(0o700)
    options = (
        {"host": "vm.example", "ssh": str(cli)}
        if kind == "microvm"
        else {"template": "example", "cli": str(cli)}
    )
    config = tmp_path / "probe.toml"
    config.write_text(
        f'[backend]\ntype="{kind}"\n[backend.{kind}]\n'
        + "".join(f"{key} = {json.dumps(value)}\n" for key, value in options.items())
    )
    result = subprocess.run(
        [
            sys.executable if language == "py" else "node",
            f"main.{language}",
            config,
        ],
        cwd=ROOT / "examples" / f"probe-{language}",
        stdout=subprocess.PIPE,
        text=True,
        timeout=45,
        check=True,
    )
    assert result.stdout.strip() == f"{kind} ok"
    assert (tmp_path / "events").read_text().splitlines() == (
        ["-T", "-T"]
        if kind == "microvm"
        else ["start", "exec", "exec", "upload", "exec", "upload", "exec", "delete"]
    )
