"""Check direct dependency scopes and review evidence offline with Python 3.11+."""

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def reviewed(policy):
    allowed = set()
    for scope, packages in policy["tools"].items():
        if scope not in {"build", "dev", "example", "console"}:
            raise ValueError(f"Invalid tooling scope: {scope}")
        allowed.update((name, scope) for name in packages)
    for name, item in policy["review"].items():
        tier = item["tier"]
        stars = item.get("stars", 0)
        weekly = item.get("weekly", 0)
        valid = {
            "P1": stars >= 10_000 and item.get("maintained") is True,
            "P2": True,  # Official ownership is reviewed by a human.
            "P3": stars >= 5_000 and weekly >= 1_000_000,
            "exception": weekly >= 1_000_000 and "core" not in item["scopes"],
        }
        if (
            not valid.get(tier)
            or not item["scopes"]
            or not item["reason"].strip()
            or not re.fullmatch(r"[\w.-]+/[\w.-]+", item["repo"])
            or item.get("archived")
        ):
            raise ValueError(f"Invalid {tier} dependency review: {name}")
        allowed.update((name, scope) for scope in item["scopes"])
    return allowed


def python_name(requirement):
    name = re.match(r"[\w.-]+", requirement.strip())
    if not name or "@" in requirement:
        raise ValueError(f"Expected a registry requirement: {requirement}")
    return "py:" + re.sub(r"[-_.]+", "-", name[0].lower())


def python_dependencies(data, scope):
    project = data["project"]
    for dep in project.get("dependencies", []):
        yield python_name(dep), scope
    for extra, deps in project.get("optional-dependencies", {}).items():
        for dep in deps:
            yield python_name(dep), f"extra:{extra}" if scope == "core" else scope
    for dep in data.get("build-system", {}).get("requires", []):
        yield python_name(dep), "build"
    for deps in data.get("dependency-groups", {}).values():
        for dep in deps:
            if isinstance(dep, str):
                yield python_name(dep), "dev"


def node_dependencies(data, scope):
    meta = data.get("peerDependenciesMeta", {})
    for key in (
        "dependencies",
        "optionalDependencies",
        "peerDependencies",
        "devDependencies",
    ):
        for name, version in data.get(key, {}).items():
            internal = name in {
                "best-memory",
                "best-store",
                "best-sandbox",
                "best-vfs",
                "@best-sandbox/ui",
            } and version in {"workspace:*", "workspace:^"}
            if not internal and re.search(r"[:/]", version):
                raise ValueError(f"Expected a registry version for {name}: {version}")
            role = scope
            if key == "devDependencies":
                role = "dev"
            elif key == "peerDependencies" and scope == "core":
                if meta.get(name, {}).get("optional") is not True:
                    raise ValueError(f"Required SDK peer: {name}")
                role = "peer"
            elif key == "optionalDependencies" and scope == "core":
                raise ValueError(f"Auto-installed SDK optional dependency: {name}")
            yield "npm:" + name, role


def declared(root):
    for path, scope in [
        (root, "dev"),
        *(
            (root / "packages" / pkg / sdk, "core")
            for pkg in ["vfs", "sandbox", "memory", "store"]
            for sdk in ["python", "typescript"]
        ),
        (root / "packages/sandbox-ui", "console"),
        (root / "adapters/dsh", "console"),
        (root / "adapters/pi", "console"),
        (root / "adapters/pi-memory", "console"),
        *((p, "example") for p in root.glob("packages/*/examples/*") if p.is_dir()),
    ]:
        py = path / "pyproject.toml"
        node = path / "package.json"
        if py.exists():
            yield from python_dependencies(tomllib.loads(py.read_text()), scope)
        if node.exists():
            yield from node_dependencies(json.loads(node.read_text()), scope)


def check(root=ROOT):
    policy = tomllib.loads((root / "scripts/dependencies.toml").read_text())
    allowed = reviewed(policy)
    actual = {
        (name, scope)
        for name, scope in declared(root)
        if not (
            name in {"py:best-vfs", "npm:best-vfs"}
            and scope in {"core", "example", "dev", "extra:vfs", "peer"}
            or name in {"py:best-memory", "npm:best-memory", "py:best-store", "npm:best-store"}
            and scope in {"dev", "example"}
            or name in {"py:best-sandbox", "npm:best-sandbox", "npm:@best-sandbox/ui"}
            and scope in {"dev", "example", "console"}
        )
    }
    if actual != allowed:
        raise ValueError(
            f"Unreviewed dependencies: {sorted(actual - allowed)}. "
            f"Stale approvals: {sorted(allowed - actual)}. See docs/dependencies.md"
        )
    print(
        f"Checked {len(actual)} direct dependency scopes (reviewed {policy['reviewed']})"
    )


if __name__ == "__main__":
    check()
