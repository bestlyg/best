"""Check the GitHub ref and the shared version before building release archives."""

import json
import os
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check_release(event, ref):
    metadata = tomllib.loads((ROOT / "python/pyproject.toml").read_text())
    version = metadata["project"]["version"]
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version):
        raise SystemExit(f"Expected a stable X.Y.Z version, got {version!r}")
    for directory in ("typescript", "ui", "adapters/dsh"):
        manifest = ROOT / directory / "package.json"
        if json.loads(manifest.read_text())["version"] != version:
            raise SystemExit(f"{directory}/package.json must match Python {version}")

    expected = {"release": f"refs/tags/v{version}", "workflow_dispatch": "refs/heads/main"}
    if event not in expected or ref != expected[event]:
        raise SystemExit(f"Unexpected ref {ref!r} for {event} and version {version}")
    subprocess.run(
        ["git", "merge-base", "--is-ancestor", "HEAD", "refs/remotes/origin/main"],
        cwd=ROOT,
        check=True,
    )
    print(f"Verified {version} on {ref} against origin/main")


if __name__ == "__main__":
    check_release(os.environ["GITHUB_EVENT_NAME"], os.environ["GITHUB_REF"])
