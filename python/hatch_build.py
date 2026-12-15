"""Compile the native worker for editable installs and platform wheels."""

import os
import subprocess
import sysconfig
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class RunnerBuild(BuildHookInterface):
    def initialize(self, version, build_data):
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
        build_data["pure_python"] = False
        build_data["tag"] = "py3-none-" + platform
        build_data["force_include"][str(target / "release" / name)] = (
            "best_sandbox/_runtime/" + name
        )
