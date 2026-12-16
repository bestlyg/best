"""Stage Linux guest binaries for both SDKs. Use --native on Linux release builders."""

import argparse
import gzip
import os
import platform
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CRATE = ROOT / "runtime"
RUNNER = "best-sandbox-runner"
ARCH = {"x86_64": "x64", "aarch64": "arm64"}


def build(arch, native, stage):
    args = ["cargo", "build", "--locked", "--release", "--target-dir", "target"]
    env = os.environ.copy()
    output = CRATE / "target"
    if not native:
        import ziglang

        target = f"{arch}-unknown-linux-gnu"
        zig = Path(ziglang.__file__).parent / "zig"
        linker = stage / f"link-{arch}"
        linker.write_text(
            f'#!/bin/sh\nexec {shlex.quote(str(zig))} cc -target {arch}-linux-gnu.2.31 "$@"\n'
        )
        linker.chmod(0o700)
        env[f"CARGO_TARGET_{target.replace('-', '_').upper()}_LINKER"] = str(linker)
        args += ["--target", target]
        output /= target
    subprocess.run(args, cwd=CRATE, env=env, check=True)
    binary = output / "release" / RUNNER
    name = "linux-" + ARCH[arch]
    dest = ROOT / "typescript/runtime" / name
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(binary, dest / RUNNER)
    guests = ROOT / "python/guest-runners"
    guests.mkdir(exist_ok=True)
    (guests / f"{name}.gz").write_bytes(gzip.compress(binary.read_bytes(), mtime=0))
    print(f"Staged {name} for Python and Node")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true")
    native = parser.parse_args().native
    if native and platform.system() != "Linux":
        parser.error("--native requires Linux")
    with tempfile.TemporaryDirectory() as tmp:
        for arch in [platform.machine()] if native else ARCH:
            build(arch, native, Path(tmp))
