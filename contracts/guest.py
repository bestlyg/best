#!/usr/bin/env python3
"""Transport fixture. Verify the CLI argument vector and serialized guest request."""

import json
import sys
from pathlib import Path

base = Path(__file__).parent
args = sys.argv[1:]
if "best-sandbox-prepare probe " in args[-1]:
    print("preinstalled")
elif args[0] == "start":
    assert args == ["start", "example", "--detach"]
    print("fixture-id")
elif args == [
    "exec",
    "fixture-id",
    "--",
    "/bin/sh",
    "-c",
    "printf '%s' \"${TMPDIR:-/tmp}\"",
]:
    (base / "checking").touch()
    if (base / "cold").exists():
        sys.exit(1)
    print("/var/run-tmp/")
elif args[0] == "upload":
    assert (base / "checking").exists()
    assert args[1] == "fixture-id" and args[3].startswith("/var/run-tmp/best-")
    (base / "request").write_bytes(Path(args[2]).read_bytes())
elif args[0] == "delete":
    assert args == ["delete", "fixture-id"]
    assert (base / "request").exists() != (base / "cold").exists()
    (base / "ok").touch()
else:
    if args[0] == "exec":
        assert args[1:5] == ["fixture-id", "--", "/bin/sh", "-c"]
        msg = json.loads((base / "request").read_text())
    else:
        assert (
            args[0] == "-T"
            and args[-2] == "vm.example"
            and "StrictHostKeyChecking=yes" in args
        )
        msg = json.loads(sys.stdin.readline())
        (base / "ok").touch()
    assert (
        msg["kind"] == "python"
        and msg["code"] == "print(7)"
        and msg["env"] == {"MODE": "guest"}
        and msg["backend"] == "linux"
    )
    print(json.dumps({"result": {"exitCode": 0, "stdout": "7\n", "stderr": ""}}))
