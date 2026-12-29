"""Validate release refs and select the public packages for one registry."""

import json
import os
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STABLE = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"
# Explicit opt-in, in dependency order. Never discover publishable packages by glob.
TARGETS = {
    "npm": {
        "vfs": ("best-vfs", "packages/vfs/typescript/package.json"),
        "store": ("best-store", "packages/store/typescript/package.json"),
        "sdk": ("best-sandbox", "packages/sandbox/typescript/package.json"),
        "ui": ("@best-sandbox/ui", "packages/sandbox-ui/package.json"),
        "dsh": ("@best-sandbox/dsh", "adapters/dsh/package.json"),
    },
    "pypi": {
        "vfs": ("best-vfs", "packages/vfs/python/pyproject.toml"),
        "store": ("best-store", "packages/store/python/pyproject.toml"),
        "sandbox": ("best-sandbox", "packages/sandbox/python/pyproject.toml"),
    },
}
CONSOLE = ["sdk", "ui", "dsh"]
DSH_DEPENDENCIES = ("vfs", "sdk", "ui")


def version_key(value):
    if not isinstance(value, str) or not re.fullmatch(STABLE, value):
        raise SystemExit(f"Expected a stable X.Y.Z version, got {value!r}")
    return tuple(map(int, value.split(".")))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def manifest(registry, key, revision=None):
    name, path = TARGETS[registry][key]
    text = git("show", f"{revision}:{path}") if revision else (ROOT / path).read_text()
    if registry == "npm":
        data = json.loads(text)
    else:
        data = tomllib.loads(text)["project"]
    if (
        data["name"] != name
        or data.get("private")
        or "Private :: Do Not Upload" in data.get("classifiers", [])
    ):
        raise SystemExit(f"{path} must declare public package {name}")
    version_key(data["version"])
    return data


def check_dependencies(registry, selected, vfs):
    if "dsh" in selected:
        deps = manifest(registry, "dsh")["dependencies"]
        if any(
            deps.get(TARGETS["npm"][key][0]) != "workspace:*"
            for key in DSH_DEPENDENCIES
        ):
            raise SystemExit(
                "DSH must depend on the exact workspace VFS, SDK and UI versions"
            )
    if (
        "sdk" in selected
        and manifest(registry, "sdk")["dependencies"].get("best-vfs") != "workspace:^"
    ):
        raise SystemExit("Expected best-vfs workspace:^ in the TypeScript SDK")
    if "sandbox" in selected:
        python = manifest(registry, "sandbox")["dependencies"]
        deps = [d for d in python if d.startswith("best-vfs")]
        bounds = (
            re.fullmatch(r"best-vfs>=(.+),<(.+)", deps[0]) if len(deps) == 1 else None
        )
        if not bounds or not version_key(bounds[1]) <= version_key(vfs) < version_key(
            bounds[2]
        ):
            raise SystemExit(f"BestVFS {vfs} must satisfy the Python SDK dependency")


def versions(product):
    """Product tags still require one coordinated version per product."""
    if product not in ("vfs", "sandbox"):
        raise SystemExit(f"Unexpected product: {product}")
    vfs = manifest("pypi", "vfs")["version"]
    if manifest("npm", "vfs")["version"] != vfs:
        raise SystemExit("BestVFS tag requires matching SDK versions")
    if product == "vfs":
        return vfs, vfs
    version = manifest("pypi", "sandbox")["version"]
    if any(manifest("npm", key)["version"] != version for key in CONSOLE):
        raise SystemExit("BestSandbox tag requires matching SDK, UI and DSH versions")
    check_dependencies("npm", CONSOLE, vfs)
    check_dependencies("pypi", ["sandbox"], vfs)
    return version, vfs


def check_release(event, ref, release_sha="", product=""):
    if not product:
        product = "vfs" if ref.startswith("refs/tags/vfs-v") else "sandbox"
    version, vfs = versions(product)
    tag = f"refs/tags/{product}-v{version}"
    if event == "workflow_dispatch" and release_sha:
        if ref != tag or release_sha != git("rev-parse", "HEAD"):
            raise SystemExit(
                "Publisher must build the exact tag and commit that passed tests"
            )
    elif (event, ref) not in {("push", tag), ("workflow_dispatch", "refs/heads/main")}:
        raise SystemExit(f"Unexpected ref {ref!r} for {event} and {tag}")
    git("merge-base", "--is-ancestor", "HEAD", "refs/remotes/origin/main")
    print(f"Verified {product} {version} on {ref} against origin/main")
    return {"product": product, "version": version, "vfs_version": vfs}


def release_plan(registry, event, ref, sha, *, before="", target="", release_sha=""):
    if sha != git("rev-parse", "HEAD"):
        raise SystemExit("Checkout does not match the workflow commit")
    git("merge-base", "--is-ancestor", "HEAD", "refs/remotes/origin/main")
    current = {key: manifest(registry, key)["version"] for key in TARGETS[registry]}
    if event == "push" and ref == "refs/heads/main":
        if not re.fullmatch("[0-9a-f]{40}", before) or before == "0" * 40:
            raise SystemExit("Missing main push base")
        git("merge-base", "--is-ancestor", before, sha)
        selected = []
        for key, version in current.items():
            previous = manifest(registry, key, before)["version"]
            if version_key(version) < version_key(previous):
                raise SystemExit(
                    f"Refusing downgrade of {key}: {previous} -> {version}"
                )
            if version != previous:
                selected.append(key)
    elif event == "workflow_dispatch":
        if release_sha:
            product = "sandbox" if target in CONSOLE or target == "all" else target
            check_release(event, ref, release_sha, product)
        elif ref != "refs/heads/main":
            raise SystemExit("Manual publisher requires main or a tested product tag")
        selected = CONSOLE if registry == "npm" and target == "all" else [target]
        if not set(selected) <= current.keys():
            raise SystemExit(f"Unexpected {registry} target {target!r}")
    else:
        raise SystemExit(f"Unexpected publisher ref {ref!r} for {event}")
    check_dependencies(registry, selected, current["vfs"])
    plan = {"packages": selected, "versions": current}
    if "sdk" in selected or "sandbox" in selected:
        # A single-registry release must not depend on an unrelated publisher.
        plan["vfs"] = {registry: current["vfs"]}
        if release_sha or (event == "push" and "vfs" in selected):
            other = "pypi" if registry == "npm" else "npm"
            version = manifest(other, "vfs")["version"]
            if release_sha or version != manifest(other, "vfs", before)["version"]:
                plan["vfs"][other] = version
    return plan


def publisher_outputs(registry, event, ref):
    plan = release_plan(
        registry,
        event,
        ref,
        os.environ["GITHUB_SHA"],
        before=os.environ.get("BEFORE", ""),
        target=os.environ.get("TARGET", ""),
        release_sha=os.environ.get("RELEASE_SHA", ""),
    )
    packages = plan["packages"]
    scope = ""
    if packages:
        if "store" in packages:
            scope = "store" if len(packages) == 1 else "all"
        else:
            scope = "vfs" if packages == ["vfs"] else "sandbox"
    lines = [
        f"- {TARGETS[registry][key][0]} {plan['versions'][key]}" for key in packages
    ]
    summary = f"### {registry}\n" + ("\n".join(lines) or "No package version changes.")
    print(summary)
    if output := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(output, "a") as stream:
            print(summary, file=stream)
    return {"plan": json.dumps(plan), "scope": scope}


if __name__ == "__main__":
    event, ref = os.environ["GITHUB_EVENT_NAME"], os.environ["GITHUB_REF"]
    if registry := os.environ.get("RELEASE_REGISTRY"):
        release = publisher_outputs(registry, event, ref)
    else:
        release = check_release(event, ref)
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a") as stream:
            for key, value in release.items():
                print(f"{key}={value}", file=stream)
