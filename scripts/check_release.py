"""Validate the selected product's version, workspace dependencies and Git ref."""

import json
import os
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STABLE = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"


def version_key(value):
    if not re.fullmatch(STABLE, value):
        raise SystemExit(f"Expected a stable X.Y.Z version, got {value!r}")
    return tuple(map(int, value.split(".")))


def manifest(directory, name, version):
    path = f"{directory}/package.json"
    data = json.loads((ROOT / path).read_text())
    if data["name"] != name or data["version"] != version:
        raise SystemExit(f"{path} must match {name} {version}")
    return data.get("dependencies", {})


def sdk(product):
    root = f"packages/{product}"
    data = tomllib.loads((ROOT / root / "python/pyproject.toml").read_text())["project"]
    name = f"best-{product}"
    if data["name"] != name:
        raise SystemExit(f"Expected Python package {name}")
    version = data["version"]
    version_key(version)
    node = manifest(f"{root}/typescript", name, version)
    return version, data.get("dependencies", []), node


def versions(product):
    vfs, _, _ = sdk("vfs")
    if product == "vfs":
        return vfs, vfs
    if product != "sandbox":
        raise SystemExit(f"Unexpected product: {product}")
    version, python, node = sdk("sandbox")
    manifest("packages/sandbox-ui", "@best-sandbox/ui", version)
    dsh = manifest("adapters/dsh", "@best-sandbox/dsh", version)
    if any(dsh.get(n) != "workspace:*" for n in ("best-sandbox", "@best-sandbox/ui")):
        raise SystemExit("DSH must depend on the exact workspace SDK and UI versions")
    # pnpm converts workspace:^ to the range of the local BestVFS version.
    if node.get("best-vfs") != "workspace:^":
        raise SystemExit("Expected best-vfs workspace:^ in the TypeScript SDK")
    deps = [d for d in python if d.startswith("best-vfs")]
    bounds = re.fullmatch(r"best-vfs>=(.+),<(.+)", deps[0]) if len(deps) == 1 else None
    if not bounds or not version_key(bounds[1]) <= version_key(vfs) < version_key(
        bounds[2]
    ):
        raise SystemExit(f"BestVFS {vfs} must satisfy the Python SDK dependency")
    return version, vfs


def check_release(event, ref, release_sha="", product=""):
    if not product:
        product = "vfs" if ref.startswith("refs/tags/vfs-v") else "sandbox"
    version, vfs = versions(product)
    tag = f"refs/tags/{product}-v{version}"
    if event == "workflow_dispatch" and release_sha:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        if ref != tag or release_sha != head:
            raise SystemExit(
                "Publisher must build the exact tag and commit that passed tests"
            )
    elif (event, ref) not in {("push", tag), ("workflow_dispatch", "refs/heads/main")}:
        raise SystemExit(f"Unexpected ref {ref!r} for {event} and {tag}")
    subprocess.run(
        ["git", "merge-base", "--is-ancestor", "HEAD", "refs/remotes/origin/main"],
        cwd=ROOT,
        check=True,
    )
    print(f"Verified {product} {version} on {ref} against origin/main")
    return {"product": product, "version": version, "vfs_version": vfs}


if __name__ == "__main__":
    release = check_release(
        os.environ["GITHUB_EVENT_NAME"],
        os.environ["GITHUB_REF"],
        os.environ.get("RELEASE_SHA", ""),
        os.environ.get("PRODUCT", ""),
    )
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a") as stream:
            for key, value in release.items():
                print(f"{key}={value}", file=stream)
