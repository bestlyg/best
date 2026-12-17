#!/usr/bin/env python3
"""Linux-only test double for SSH and aenv, installed inside a test temp dir.

Only the transport is replaced. Each trusted SDK command launches the actual
native guest worker via the same shell it would find on a Linux VM.
"""

import os
import re
import shlex
import shutil
import sys
from pathlib import Path

base = Path(__file__).resolve().parent
args = sys.argv[1:]
with (base / "events").open("a") as log:
    print(args[0], file=log)

if args[0] == "-T":
    assert args[-2] == "vm.example" and "StrictHostKeyChecking=yes" in args
    assert "ForwardAgent=no" in args and "BatchMode=yes" in args
    assert (
        "best-sandbox-prepare " in args[-1]
        or args[-1] == "best-sandbox-runner"
        or re.fullmatch(r'"\$HOME/\.best-sandbox-runners/[0-9a-f]{64}"', args[-1])
    )
    os.execl("/bin/sh", "sh", "-c", args[-1])
elif args[0] == "start":
    assert args == ["start", "example", "--detach"]
    (base / "guest").mkdir()
    print("fixture-id")
elif args == [
    "exec",
    "fixture-id",
    "--",
    "/bin/sh",
    "-c",
    "printf '%s' \"${TMPDIR:-/tmp}\"",
]:
    # The first readiness check races a cold start. No payload may be sent yet.
    assert not any((base / "guest").iterdir())
    if not (base / "ready").exists():
        (base / "ready").touch()
        sys.exit(1)
    print("/var/run-tmp/")
elif args[0] == "upload":
    assert (base / "ready").exists()
    assert args[1] == "fixture-id"
    assert re.fullmatch("/var/run-tmp/best-[0-9a-f]{32}", args[3])
    shutil.copyfile(args[2], base / "guest" / Path(args[3]).name)
elif args[0] == "exec":
    assert args[1:5] == ["fixture-id", "--", "/bin/sh", "-c"]
    if (
        "best-sandbox-prepare " in args[5]
        and "best-sandbox-prepare install " not in args[5]
    ):
        os.execl("/bin/sh", "sh", "-c", args[5])
    (uploaded,) = (base / "guest").iterdir()
    # Map the guest transport path to the private test directory, including the EXIT trap.
    target = "/var/run-tmp/" + uploaded.name
    assert args[5].endswith(" < " + target)
    script = args[5].replace(target, shlex.quote(str(uploaded)))
    os.execl("/bin/sh", "sh", "-c", script)
elif args == ["delete", "fixture-id"]:
    # rmdir also proves that the guest removed every uploaded input.
    (base / "guest").rmdir()
else:
    raise ValueError("Unexpected guest command")
