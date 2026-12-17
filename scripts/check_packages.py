"""Check local SDK archives against the source tree, without contacting a registry."""

import argparse
import gzip
import json
import platform
import sys
import tarfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / "python/src/best_sandbox"
RUNTIME = ROOT / "runtime"
RUNNER = "best-sandbox-runner" + (".exe" if sys.platform == "win32" else "")
ARCH = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64"}.get(
    platform.machine().lower(), platform.machine().lower()
)
NATIVE = f"package/runtime/{sys.platform}-{ARCH}/{RUNNER}"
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
    if NATIVE not in content:
        raise ValueError(f"Expected native Node runner {NATIVE}")
    binary = RUNTIME / "target/release" / RUNNER
    if content[NATIVE] != binary.read_bytes():
        raise ValueError("Stale Node runner")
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


def check_runner_version(data, key):
    # Cross-compiled binaries cannot be executed by the packaging host.
    # Check the release string embedded by the Runner's --version implementation.
    if VERSION.encode() not in data:
        raise ValueError(f"Stale Runner in {key}, expected {VERSION}")


def check_guests(content, prefix, node=False):
    for name, machine in (("linux-x64", 62), ("linux-arm64", 183)):
        if node:
            data = content[f"package/runtime/{name}/best-sandbox-runner"]
        else:
            data = gzip.decompress(content[f"{prefix}/{name}.gz"])
        if data[:6] != b"\x7fELF\x02\x01" or data[18:20] != bytes([machine, 0]):
            raise ValueError(f"Invalid {name} guest binary")
        check_runner_version(data, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--guests",
        action="store_true",
        help="Require both Linux guest binaries in release artifacts",
    )
    parser.add_argument("archives", type=Path, nargs="+")
    args = parser.parse_args()
    if (
        tomllib.loads((RUNTIME / "Cargo.toml").read_text())["package"]["version"]
        != VERSION
    ):
        raise ValueError("Runner and SDK versions must match")
    base = f"best_sandbox-{VERSION}"
    for path in args.archives:
        if path.name.startswith(f"{base}-py3-none-") and path.suffix == ".whl":
            data = files(path)
            check_python(data, "best_sandbox/")
            if args.guests:
                check_guests(data, "best_sandbox/_runtime")
            # Archives can target a different OS than the verification host.
            windows = path.stem.rsplit("-", 1)[-1].startswith("win")
            worker = "best_sandbox/_runtime/best-sandbox-runner"
            if windows:
                worker += ".exe"
                if not data.get(worker, b"").startswith(b"MZ"):
                    raise ValueError("Expected a Windows executable in the wheel")
            if path.name.endswith("-any.whl") or not data.get(worker):
                raise ValueError("Expected a platform wheel with a native runner")
            check_runner_version(data[worker], worker)
            with zipfile.ZipFile(path) as archive:
                if (
                    not windows
                    and not (archive.getinfo(worker).external_attr >> 16) & 0o111
                ):
                    raise ValueError("Runner is not executable")
        elif path.name == f"{base}.tar.gz":
            data = files(path)
            check_python(data, f"{base}/src/best_sandbox/")
            if args.guests:
                check_guests(data, f"{base}/guest-runners")
            for source in [
                RUNTIME / "Cargo.toml",
                RUNTIME / "Cargo.lock",
                *(RUNTIME / "src").glob("*.rs"),
            ]:
                key = f"{base}/_runner/{source.relative_to(RUNTIME).as_posix()}"
                if data.get(key) != source.read_bytes():
                    raise ValueError(f"Missing or stale Rust source {key}")
        elif path.name == f"best-sandbox-{VERSION}.tgz":
            data = files(path)
            check_node(data)
            for key, binary in data.items():
                if key.startswith("package/runtime/") and key.endswith(
                    ("/best-sandbox-runner", "/best-sandbox-runner.exe")
                ):
                    check_runner_version(binary, key)
            if args.guests:
                check_guests(data, "", node=True)
            with tarfile.open(path, "r:gz") as archive:
                for item in archive:
                    if (
                        item.name.endswith("/best-sandbox-runner")
                        and not item.mode & 0o111
                    ):
                        raise ValueError(f"Runner is not executable: {item.name}")
        else:
            parser.error(f"Unexpected archive name or version {path}")
        print(f"Verified {path.name}")


if __name__ == "__main__":
    main()
