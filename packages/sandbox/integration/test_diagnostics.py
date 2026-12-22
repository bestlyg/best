"""Both probe projects should diagnose a configured host without running it."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("missing", [True, False])
def test_preflight_report_matches_across_sdks(tmp_path, missing):
    client = tmp_path / "missing-ssh" if missing else Path(sys.executable)
    config = tmp_path / "probe.toml"
    config.write_text(
        '[sandbox.backend]\ntype = "microvm"\n[sandbox.backend.microvm]\n'
        f'host = "private.invalid"\nssh = {json.dumps(str(client))}\n'
    )
    outputs = []
    for command in (
        [sys.executable, "examples/probe-py/main.py"],
        ["node", "examples/probe-ts/main.ts"],
    ):
        result = subprocess.run(
            [*command, "--diagnose", str(config)],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == int(missing), result.stderr
        assert (
            "private.invalid" not in result.stdout and str(client) not in result.stdout
        )
        report = json.loads(result.stdout)
        assert report["missing"] == (["SSH client"] if missing else [])
        assert report["manual"]
        outputs.append(report)
    assert outputs[0] == outputs[1]
