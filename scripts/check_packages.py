"""Check local SDK archives against the source tree, without contacting a registry."""

import argparse
import json
import tarfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / "python/src/best_sandbox"
WORKER = PYTHON / "_runtime/runner.py"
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
    # Include the helper itself, optional framework modules, and PEP 561 marker.
    for file in [WORKER, PYTHON / "py.typed", *PYTHON.glob("*.py")]:
        key = prefix + file.relative_to(PYTHON).as_posix()
        if content.get(key) != file.read_bytes():
            raise ValueError(f"Missing or stale Python package file {key}")


def check_node(content):
    if content.get("package/runtime/runner.py") != WORKER.read_bytes():
        raise ValueError("Missing or stale Node runtime helper")
    manifest = json.loads(content["package/package.json"])
    if manifest["name"] != "best-sandbox" or manifest["version"] != VERSION:
        raise ValueError("Unexpected Node package name or version")
    if manifest["type"] != "module" or any(
        entry.endswith((".js", ".cjs", ".cts", ".d.ts")) for entry in content
    ):
        raise ValueError("Expected an ESM-only Node package")
    for subpath in (".", "./langchain", "./piagent", "./dsh"):
        export = manifest["exports"][subpath]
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
    actual = {name for name in content if name.startswith("package/dist/")}
    if actual != expected:
        raise ValueError(
            f"Missing or extra compiled modules {sorted(actual ^ expected)}"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="+")
    args = parser.parse_args()
    base = f"best_sandbox-{VERSION}"
    for path in args.archives:
        if path.name == f"{base}-py3-none-any.whl":
            check_python(files(path), "best_sandbox/")
        elif path.name == f"{base}.tar.gz":
            check_python(files(path), f"{base}/src/best_sandbox/")
        elif path.name == f"best-sandbox-{VERSION}.tgz":
            check_node(files(path))
        else:
            parser.error(f"Unexpected archive name or version {path}")
        print(f"Verified {path.name}")


if __name__ == "__main__":
    main()
