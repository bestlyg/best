"""Check local SDK archives against the source tree, without contacting a registry."""

import argparse
import json
import tarfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path

import check_dependencies
from check_release import DSH_DEPENDENCIES, TARGETS, manifest

ROOT = Path(__file__).resolve().parents[1]
NPM = {key: manifest("npm", key)["version"] for key in TARGETS["npm"]}
PYPI = {key: manifest("pypi", key)["version"] for key in TARGETS["pypi"]}
PYTHON = ROOT / "packages/sandbox/python/src/best_sandbox"
NODE = ROOT / "packages/sandbox/typescript"


def files(path):
    """Read regular files in a local build artifact without extracting it."""
    if path.suffix == ".whl":
        with zipfile.ZipFile(path) as archive:
            return {name: archive.read(name) for name in archive.namelist()}
    with tarfile.open(path, "r:gz") as archive:
        return {
            item.name: archive.extractfile(item).read()
            for item in archive
            if item.isfile()
        }


def check_python(content, prefix):
    for key in content:
        if (
            key.startswith(prefix)
            and key.endswith(".py")
            and not (PYTHON / key.removeprefix(prefix)).is_file()
        ):
            raise ValueError(f"Unexpected Python module {key}")
    for file in [PYTHON / "_guest.sh", PYTHON / "py.typed", *PYTHON.glob("*.py")]:
        key = prefix + file.relative_to(PYTHON).as_posix()
        if content.get(key) != file.read_bytes():
            raise ValueError(f"Missing or stale Python package file {key}")


def check_python_requirements(content, base):
    metadata = BytesParser().parsebytes(
        content[f"{base}.dist-info/METADATA"], headersonly=True
    )
    actual = set()
    for entry in metadata.get_all("Requires-Dist", []):
        dep, _, marker = entry.partition(";")
        scope = "core"
        if marker:
            # Hatch emits one simple extra marker for each optional requirement.
            key, _, value = marker.partition("==")
            if key.strip() != "extra":
                raise ValueError(f"Unexpected requirement marker: {marker}")
            scope = "extra:" + value.strip().strip("'\"")
        actual.add((check_dependencies.python_name(dep), scope))
    data = tomllib.loads((ROOT / "packages/sandbox/python/pyproject.toml").read_text())
    expected = {
        (name, scope)
        for name, scope in check_dependencies.python_dependencies(data, "core")
        if scope not in {"build", "dev"}
    }
    if actual != expected:
        raise ValueError(f"Wheel dependency scopes differ: {sorted(actual ^ expected)}")


def check_node(content):
    manifest = json.loads(content["package/package.json"])
    if manifest["name"] != "best-sandbox" or manifest["version"] != NPM["sdk"]:
        raise ValueError("Unexpected Node package name or version")
    if manifest["type"] != "module" or any(
        entry.endswith((".js", ".cjs", ".cts", ".d.ts")) for entry in content
    ):
        raise ValueError("Expected an ESM-only Node package")
    source = json.loads((NODE / "package.json").read_text())
    source["dependencies"]["best-vfs"] = "^" + NPM["vfs"]
    for field in (
        "exports",
        "dependencies",
        "optionalDependencies",
        "peerDependencies",
        "peerDependenciesMeta",
    ):
        if manifest.get(field) != source.get(field):
            raise ValueError(f"Node {field} differs from the SDK manifest")
    for subpath, export in manifest["exports"].items():
        for field, suffix in (("import", ".mjs"), ("types", ".d.mts")):
            entry = export[field]
            if not entry.endswith(suffix) or not content.get(
                "package/" + entry.removeprefix("./")
            ):
                raise ValueError(f"Invalid {field} export for {subpath}")
    # Public entry points also depend on private sibling modules.
    expected = {
        f"package/dist/{source.stem}{suffix}"
        for source in (NODE / "src").glob("*.mts")
        for suffix in (".mjs", ".d.mts")
    }
    expected.add("package/dist/_guest.txt")
    if content.get("package/dist/_guest.txt") != (PYTHON / "_guest.sh").read_bytes():
        raise ValueError("Missing or stale guest bootstrap")
    actual = {name for name in content if name.startswith("package/dist/")}
    if actual != expected:
        raise ValueError(
            f"Missing or extra compiled modules {sorted(actual ^ expected)}"
        )


def check_console(data, package):
    root = ROOT / ("packages/sandbox-ui" if package == "ui" else "adapters/dsh")
    manifest = json.loads(data["package/package.json"])
    expected = json.loads((root / "package.json").read_text())
    if (
        manifest["name"] != f"@best-sandbox/{package}"
        or manifest["version"] != NPM[package]
    ):
        raise ValueError("Unexpected console package or version")
    if package == "dsh":
        # pnpm replaces workspace:* when packing, preserving registry dependencies.
        for key in DSH_DEPENDENCIES:
            name = TARGETS["npm"][key][0]
            if expected["dependencies"].get(name) != "workspace:*":
                raise ValueError(f"Expected workspace dependency {name} in DSH")
            expected["dependencies"][name] = NPM[key]
        versions = expected["engines"]["dsh"]
        for name, spec in manifest["peerDependencies"].items():
            if name.startswith("@deepseek-ai/dsh-") and spec != versions:
                raise ValueError(f"Unsupported DSH peer range for {name}")
    for field in ("exports", "engines", "dependencies", "peerDependencies", "dsh"):
        if manifest.get(field) != expected.get(field):
            raise ValueError(f"Incorrect {field} in {package}")
    paths = [p for p in (root / "dist").rglob("*") if p.is_file()]
    if package == "dsh":
        paths.extend(
            root / f
            for f in (
                "cordis.patch.yml",
                "icon.svg",
                "README.md",
                "locale/en.json",
                "locale/zh.json",
            )
        )
    for path in paths:
        key = "package/" + path.relative_to(root).as_posix()
        if data.get(key) != path.read_bytes():
            raise ValueError(f"Missing or stale {key}")
    for entry in manifest["exports"].values():
        for dest in [entry] if isinstance(entry, str) else entry.values():
            if "*" not in dest and "package/" + dest.removeprefix("./") not in data:
                raise ValueError(f"Missing export {dest}")


def main():
    check_dependencies.check()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="+")
    base = f"best_sandbox-{PYPI['sandbox']}"
    sdks = ("vfs", "store")
    node_packages = {f"best-{key}-{NPM[key]}.tgz": key for key in sdks}
    python_packages = {
        f"best_{key}-{PYPI[key]}{suffix}": key
        for key in sdks
        for suffix in ("-py3-none-any.whl", ".tar.gz")
    }
    for path in parser.parse_args().archives:
        data = files(path)
        if any(
            "/runtime/" in key
            or "/_runtime/" in key
            or key.endswith((".exe", ".so", ".dylib", ".node", ".rs"))
            for key in data
        ):
            raise ValueError("Unexpected platform-specific artifact")
        if path.name in node_packages:
            key = node_packages[path.name]
            root = ROOT / "packages" / key / "typescript"
            packed = json.loads(data["package/package.json"])
            source = manifest("npm", key)
            for field in (
                "name",
                "version",
                "exports",
                "peerDependencies",
                "peerDependenciesMeta",
            ):
                if packed.get(field) != source.get(field):
                    raise ValueError(f"Unexpected {key} {field}")
            for src in (root / "src").glob("*.mts"):
                for ext in [".mjs", ".d.mts"]:
                    target = "dist/" + src.stem + ext
                    if data.get("package/" + target) != (root / target).read_bytes():
                        raise ValueError(f"Stale {key} {target}")
        elif path.name in python_packages:
            key = python_packages[path.name]
            root = ROOT / "packages" / key / "python"
            name = f"best_{key}"
            prefix = "" if path.suffix == ".whl" else f"{name}-{PYPI[key]}/src/"
            for src in (root / "src" / name).glob("*"):
                if (
                    src.is_file()
                    and data.get(prefix + name + "/" + src.name) != src.read_bytes()
                ):
                    raise ValueError(f"Stale {key} {src.name}")
        elif path.name == base + "-py3-none-any.whl":
            check_python_requirements(data, base)
            check_python(data, "best_sandbox/")
        elif path.name == base + ".tar.gz":
            if (
                data[base + "/pyproject.toml"]
                != (ROOT / "packages/sandbox/python/pyproject.toml").read_bytes()
            ):
                raise ValueError("Stale sdist pyproject.toml")
            check_python(data, base + "/src/best_sandbox/")
        elif path.name in (
            f"best-sandbox-ui-{NPM['ui']}.tgz",
            f"best-sandbox-dsh-{NPM['dsh']}.tgz",
        ):
            check_console(data, path.name.split("-")[2])
        elif path.name == f"best-sandbox-{NPM['sdk']}.tgz":
            check_node(data)
            for path_in_package, body in data.items():
                if (
                    path_in_package.startswith("package/dist/")
                    and body
                    != (NODE / path_in_package.removeprefix("package/")).read_bytes()
                ):
                    raise ValueError(f"Stale {path_in_package}")
        else:
            raise ValueError(f"Unexpected package name: {path.name}")
        print("verified", path)


if __name__ == "__main__":
    main()
