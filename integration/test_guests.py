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
@pytest.mark.parametrize("preinstalled", [True, False])
def test_guest_probe(tmp_path, kind, language, monkeypatch, preinstalled):
    import os

    from best_sandbox.backends import _runner

    monkeypatch.setenv("HOME", str(tmp_path))
    tools = tmp_path / "bin"
    tools.mkdir()
    if preinstalled:
        (tools / "best-sandbox-runner").symlink_to(_runner())
    else:
        # A stale system installation must survive unchanged.
        old = tools / "best-sandbox-runner"
        old.write_text("#!/bin/sh\necho best-sandbox-runner 0.0.1\n")
        old.chmod(0o700)
    monkeypatch.setenv("PATH", str(tools) + os.pathsep + os.environ["PATH"])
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
        ["-T"] * (3 if preinstalled else 5)
        if kind == "microvm"
        else ["start", "exec", "exec", "exec"]
        + ([] if preinstalled else ["exec", "upload", "exec"])
        + ["upload", "exec", "upload", "exec", "delete"]
    )
    cache = tmp_path / ".best-sandbox-runners"
    if preinstalled:
        assert not cache.exists()
    else:
        import hashlib

        (installed,) = cache.iterdir()
        assert installed.name == hashlib.sha256(installed.read_bytes()).hexdigest()
        assert installed.stat().st_mode & 0o777 == 0o700
        assert "0.0.1" in old.read_text()


@pytest.mark.skipif(sys.platform != "linux", reason="Native Linux guest installer")
@pytest.mark.asyncio
async def test_integrity_cache_and_concurrent_install(tmp_path, monkeypatch):
    import asyncio

    from best_sandbox._guest import prepare

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    cache = tmp_path / ".best-sandbox-runners"
    actions = []

    async def exchange(command, payload):
        proc = await asyncio.create_subprocess_exec(
            "/bin/sh",
            "-c",
            command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
        )
        out, _ = await proc.communicate(payload.encode())
        assert proc.returncode == 0
        actions.append(out.decode().strip())
        return out.decode()

    async def corrupt(command, payload):
        return await exchange(command, "AAAA" + payload[4:] if payload else "")

    with pytest.raises(RuntimeError, match="checksum"):
        await prepare(corrupt)
    assert not list(cache.iterdir())
    a, b = await asyncio.gather(prepare(exchange), prepare(exchange))
    assert a == b
    (binary,) = cache.iterdir()
    assert a == '"$HOME/.best-sandbox-runners/' + binary.name + '"'
    assert await prepare(exchange) == a
    assert actions[-1] == "cached"
    binary.write_bytes(b"damaged")
    assert await prepare(exchange) == a
    assert actions[-1] == "installed"
    assert list(cache.iterdir()) == [binary]
    cache.chmod(0o755)
    with pytest.raises(RuntimeError, match="home"):
        await prepare(exchange)
