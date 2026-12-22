"""Publish previously checked archives. Retry only registry reads, never a failed upload."""

import argparse
import base64
import hashlib
import json
import subprocess
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from check_release import version_key

NPM = {
    "vfs": "best-vfs",
    "sdk": "best-sandbox",
    "ui": "@best-sandbox/ui",
    "dsh": "@best-sandbox/dsh",
}


def metadata(registry, name, version):
    if registry == "npm":
        url = "https://registry.npmjs.org/" + name.replace("/", "%2f") + "/" + version
    else:
        url = f"https://pypi.org/pypi/{name}/{version}/json"
    for attempt in range(3):
        try:
            with urlopen(url, timeout=20) as response:
                data = json.load(response)
        except HTTPError as exc:
            if exc.code == 404:
                return None
            if attempt == 2 or (exc.code < 500 and exc.code != 429):
                raise
        except OSError:
            if attempt == 2:
                raise
        else:
            info = data if registry == "npm" else data["info"]
            if info["name"] != name or info["version"] != version or info.get("yanked"):
                raise ValueError(f"Unexpected or withdrawn {name}@{version}")
            return data
        time.sleep(3 * (attempt + 1))


def visible(registry, name, version, archive=None):
    data = metadata(registry, name, version)
    if data is None:
        return False
    if archive is None:
        return True
    if registry == "npm":
        actual = data["dist"]["integrity"]
        expected = (
            "sha512-"
            + base64.b64encode(hashlib.sha512(archive.read_bytes()).digest()).decode()
        )
    else:
        entry = next((r for r in data["urls"] if r["filename"] == archive.name), None)
        if not entry:
            return False
        if entry.get("yanked"):
            raise ValueError(f"Withdrawn file: {archive.name}")
        actual = entry["digests"]["sha256"]
        expected = hashlib.sha256(archive.read_bytes()).hexdigest()
    if expected != actual:
        raise ValueError(
            f"Registry content differs for {archive.name}. Use a new version."
        )
    return True


def wait_for(registry, name, version, archive=None, timeout=1200):
    until = time.monotonic() + timeout
    while not visible(registry, name, version, archive):
        if time.monotonic() >= until:
            raise TimeoutError(f"Missing {name}@{version} on {registry}")
        print(
            f"Waiting for {archive.name if archive else name + '@' + version} on {registry}",
            flush=True,
        )
        time.sleep(20)


def publish(
    registry,
    product,
    version,
    vfs_version,
    package="all",
    directory=Path("dist"),
    check_only=False,
):
    version_key(version)
    version_key(vfs_version)
    if product == "sandbox" and not visible(registry, "best-vfs", vfs_version):
        raise ValueError(f"Publish best-vfs@{vfs_version} to {registry} first")
    if registry == "pypi":
        name = "best-" + product
        prefix = name.replace("-", "_") + "-" + version
        archives = [
            (name, directory / (prefix + suffix))
            for suffix in ["-py3-none-any.whl", ".tar.gz"]
        ]
    else:
        selected = ["sdk", "ui", "dsh"] if package == "all" else [package]
        if (product == "vfs") != (package == "vfs"):
            raise ValueError("Unexpected npm release target")
        archives = [
            (
                NPM[key],
                directory
                / (
                    NPM[key].replace("@", "").replace("/", "-") + "-" + version + ".tgz"
                ),
            )
            for key in selected
        ]
    # Check every selected file before sending any of them.
    for _, archive in archives:
        if not archive.is_file():
            raise FileNotFoundError(archive)
    pending = []
    for name, archive in archives:
        if visible(registry, name, version, archive):
            print("Already verified", archive.name, flush=True)
        else:
            pending.append((name, archive))
    if check_only:
        if pending:
            raise ValueError(f"Missing published archives: {pending}")
        return
    for name, archive in pending:
        if name == NPM["dsh"]:
            for dep in ["sdk", "ui"]:
                wait_for("npm", NPM[dep], version)
        print("Publishing", archive.name, flush=True)
        if registry == "npm":
            command = [
                "pnpm",
                "publish",
                str(archive.resolve()),
                "--no-git-checks",
                "--access",
                "public",
                "--provenance",
            ]
        else:
            command = [
                "uv",
                "publish",
                "--trusted-publishing",
                "always",
                "--check-url",
                "https://pypi.org/simple/",
                str(archive),
            ]
        subprocess.run(command, check=True)
    for name, archive in pending:
        wait_for(registry, name, version, archive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", choices=["npm", "pypi"])
    parser.add_argument("product", choices=["sandbox", "vfs"])
    parser.add_argument("version")
    parser.add_argument("vfs_version")
    parser.add_argument("--package", choices=["all", *NPM], default="all")
    parser.add_argument("--directory", type=Path, default=Path("dist"))
    parser.add_argument("--check-only", action="store_true")
    publish(**vars(parser.parse_args()))
