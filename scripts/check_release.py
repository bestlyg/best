"""Check the GitHub ref and the shared version before building release archives."""

import json
import os
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check_release(event, ref, release_sha=""):
    metadata = tomllib.loads(
        (ROOT / "packages/sandbox/python/pyproject.toml").read_text()
    )
    version = metadata["project"]["version"]
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version):
        raise SystemExit(f"Expected a stable X.Y.Z version, got {version!r}")
    for directory in (
        "packages/sandbox/typescript",
        "packages/sandbox-ui",
        "adapters/dsh",
    ):
        manifest = ROOT / directory / "package.json"
        if json.loads(manifest.read_text())["version"] != version:
            raise SystemExit(f"{directory}/package.json must match Python {version}")

    tag = f"refs/tags/v{version}"
    if event == "workflow_dispatch" and release_sha:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        if ref != tag or release_sha != head:
            raise SystemExit(
                "Publisher must build the exact tag and commit that passed tests"
            )
    elif (event, ref) not in {("push", tag), ("workflow_dispatch", "refs/heads/main")}:
        raise SystemExit(f"Unexpected ref {ref!r} for {event} and version {version}")
    subprocess.run(
        ["git", "merge-base", "--is-ancestor", "HEAD", "refs/remotes/origin/main"],
        cwd=ROOT,
        check=True,
    )
    print(f"Verified {version} on {ref} against origin/main")


if __name__ == "__main__":
    check_release(
        os.environ["GITHUB_EVENT_NAME"],
        os.environ["GITHUB_REF"],
        os.environ.get("RELEASE_SHA", ""),
    )
