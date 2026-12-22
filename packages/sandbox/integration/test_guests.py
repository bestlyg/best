"""Exercise Linux SDK modules, staging and file roundtrip."""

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
    import hashlib

    monkeypatch.setenv("HOME", str(tmp_path))
    cache = tmp_path / ".best-sandbox-exec"
    source = (
        ROOT
        / (
            "python/src/best_sandbox/_execution.py"
            if language == "py"
            else "typescript/dist/execution.mjs"
        )
    ).read_bytes()
    expected = cache / (
        hashlib.sha256(source).hexdigest() + (".py" if language == "py" else ".mjs")
    )
    if preinstalled:
        cache.mkdir(mode=0o700)
        expected.write_bytes(source)
        expected.chmod(0o600)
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
        f'[sandbox.backend]\ntype="{kind}"\n[sandbox.backend.{kind}]\n'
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
        ["-T"] * (3 if preinstalled else 4)
        if kind == "microvm"
        else ["start", "exec", "exec", "exec"]
        + ([] if preinstalled else ["upload", "exec"])
        + ["upload", "exec", "upload", "exec", "delete"]
    )
    assert list(cache.iterdir()) == [expected]
    assert expected.read_bytes() == source
    assert expected.stat().st_mode & 0o777 == 0o600


@pytest.mark.skipif(sys.platform != "linux", reason="Native Linux guest installer")
@pytest.mark.asyncio
async def test_integrity_cache_and_concurrent_install(tmp_path, monkeypatch):
    import asyncio

    from best_sandbox.backends import prepare_guest as prepare

    monkeypatch.setenv("HOME", str(tmp_path))
    cache = tmp_path / ".best-sandbox-exec"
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
    assert a == 'python3 -IB "$HOME/.best-sandbox-exec/' + binary.name + '"'
    assert await prepare(exchange) == a
    assert actions[-1] == "cached"
    binary.write_bytes(b"damaged")
    assert await prepare(exchange) == a
    assert actions[-1] == "installed"
    assert list(cache.iterdir()) == [binary]
    cache.chmod(0o755)
    with pytest.raises(RuntimeError, match="home"):
        await prepare(exchange)
