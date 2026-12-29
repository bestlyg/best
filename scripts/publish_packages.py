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

from check_release import DSH_DEPENDENCIES, TARGETS, version_key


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
            if (
                info["name"] != name
                or (version != "latest" and info["version"] != version)
                or info.get("yanked")
            ):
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


def archives(registry, plan, directory):
    versions = plan["versions"]
    selected = plan["packages"]
    targets = TARGETS[registry]
    if not selected or selected != [key for key in targets if key in selected]:
        raise ValueError("Unexpected release selection or dependency order")
    for version in versions.values():
        version_key(version)
    for key in selected:
        name = targets[key][0]
        version = versions[key]
        if registry == "npm":
            prefix = name.replace("@", "").replace("/", "-")
            yield key, name, version, directory / f"{prefix}-{version}.tgz"
        else:
            prefix = name.replace("-", "_")
            for suffix in ["-py3-none-any.whl", ".tar.gz"]:
                yield key, name, version, directory / f"{prefix}-{version}{suffix}"


def publish(registry, plan, directory=Path("dist"), check_only=False):
    files = list(archives(registry, plan, directory))
    # Check every selected file before sending any of them.
    for _, _, _, archive in files:
        if not archive.is_file():
            raise FileNotFoundError(archive)
    pending = []
    for item in files:
        _, name, version, archive = item
        if visible(registry, name, version, archive):
            print("Already verified", archive.name, flush=True)
        else:
            pending.append(item)
    if check_only:
        if pending:
            raise ValueError(f"Missing published archives: {pending}")
        return

    # An older workflow may finish its tests after a newer release.
    if registry == "npm":
        for _, name, version, _ in pending:
            latest = metadata(registry, name, "latest")
            # npm may create this placeholder before a package's first release.
            if latest and latest["version"] == "0.0.0-stage":
                continue
            if latest and version_key(latest["version"]) > version_key(version):
                raise ValueError(f"Refusing to move {name} latest back to {version}")

    for key, name, version, archive in pending:
        if key in ("sdk", "sandbox"):
            required_versions = plan["vfs"]
            if (
                registry not in required_versions
                or not required_versions.keys() <= TARGETS.keys()
            ):
                raise ValueError("Invalid BestVFS dependency registries")
            for source, required in required_versions.items():
                version_key(required)
                wait_for(source, "best-vfs", required)
        if key == "dsh":
            for dep in DSH_DEPENDENCIES:
                wait_for("npm", TARGETS["npm"][dep][0], plan["versions"][dep])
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
    for _, name, version, archive in pending:
        wait_for(registry, name, version, archive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", choices=TARGETS)
    parser.add_argument("plan", type=json.loads)
    parser.add_argument("--directory", type=Path, default=Path("dist"))
    parser.add_argument("--check-only", action="store_true")
    publish(**vars(parser.parse_args()))
