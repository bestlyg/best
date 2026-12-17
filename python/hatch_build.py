"""Compile the native worker for editable installs and platform wheels."""

import os
import subprocess
import sysconfig
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class RunnerBuild(BuildHookInterface):
    def initialize(self, version, build_data):
        if os.environ.get("BEST_SANDBOX_SKIP_RUNNER") == "1":
            return
        root = Path(self.root)
        crate = root / "_runner"
        if not crate.exists():
            crate = root.parent / "runtime"
        target = crate / "target"
        subprocess.run(
            ["cargo", "build", "--locked", "--release", "--target-dir", str(target)],
            cwd=crate,
            check=True,
        )
        name = "best-sandbox-runner" + (".exe" if os.name == "nt" else "")
        platform = sysconfig.get_platform().replace("-", "_").replace(".", "_")
        if platform.endswith("_universal2"):
            import platform as host

            platform = platform.removesuffix("universal2") + host.machine()
        # A universal Python may report the Intel deployment target even on
        # Apple Silicon. The first valid macOS arm64 wheel tag is 11_0.
        if platform.startswith("macosx_10_") and platform.endswith("_arm64"):
            platform = "macosx_11_0_arm64"
        for guest in ("linux-x64.gz", "linux-arm64.gz"):
            archive = root / "guest-runners" / guest
            if archive.is_file():
                build_data["force_include"][str(archive)] = (
                    "best_sandbox/_runtime/" + guest
                )
        build_data["pure_python"] = False
        build_data["tag"] = "py3-none-" + platform
        build_data["force_include"][str(target / "release" / name)] = (
            "best_sandbox/_runtime/" + name
        )
