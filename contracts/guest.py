#!/usr/bin/env python3
"""Transport fixture. Verify the CLI argument vector and serialized guest request."""

import json
import sys
from pathlib import Path

base = Path(__file__).parent
args = sys.argv[1:]
if args[0] == "start":
    assert args == ["start", "example", "--detach"]
    print("fixture-id")
elif args[0] == "upload":
    assert args[1] == "fixture-id" and args[3].startswith("/tmp/best-")
    (base / "request").write_bytes(Path(args[2]).read_bytes())
elif args[0] == "delete":
    assert args == ["delete", "fixture-id"] and (base / "request").exists()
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
        and msg["backend"] == "linux"
    )
    print(json.dumps({"result": {"exitCode": 0, "stdout": "7\n", "stderr": ""}}))
