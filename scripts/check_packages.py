"""Check local SDK archives against the source tree, without contacting a registry."""

import argparse
import json
import tarfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / "python/src/best_sandbox"
NODE = ROOT / "typescript"
VERSION = tomllib.loads((ROOT / "python/pyproject.toml").read_text())["project"][
    "version"
]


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


def check_node(content):
    manifest = json.loads(content["package/package.json"])
    if manifest["name"] != "best-sandbox" or manifest["version"] != VERSION:
        raise ValueError("Unexpected Node package name or version")
    if manifest["type"] != "module" or any(
        entry.endswith((".js", ".cjs", ".cts", ".d.ts")) for entry in content
    ):
        raise ValueError("Expected an ESM-only Node package")
    if (
        manifest["exports"]
        != json.loads((NODE / "package.json").read_text())["exports"]
    ):
        raise ValueError("Node exports differ from the SDK manifest")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="+")
    base = f"best_sandbox-{VERSION}"
    for path in parser.parse_args().archives:
        data = files(path)
        if any(
            "/runtime/" in key
            or "/_runtime/" in key
            or key.endswith((".exe", ".so", ".dylib", ".node", ".rs"))
            for key in data
        ):
            raise ValueError("Unexpected platform-specific artifact")
        if path.name == base + "-py3-none-any.whl":
            check_python(data, "best_sandbox/")
        elif path.name == base + ".tar.gz":
            check_python(data, base + "/src/best_sandbox/")
        elif path.name == f"best-sandbox-{VERSION}.tgz":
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
