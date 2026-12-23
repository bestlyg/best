"""从实际 pip 解析日志预取公开发行文件，校验 PyPI 文件指纹。"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import shutil
from time import sleep
from urllib.parse import unquote, urljoin, urlparse
from urllib.request import urlopen


BUILD_FILES = {
    "pip-26.0.1-py3-none-any.whl",
    "setuptools-80.9.0-py3-none-any.whl",
    "wheel-0.45.1-py3-none-any.whl",
    "packaging-25.0-py3-none-any.whl",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True, type=Path, action="append")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--platform", choices=["arm64", "amd64"], default="amd64")
    parser.add_argument("--reuse", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    names = set(BUILD_FILES)
    for path in args.log:
        text = path.read_text(errors="replace")
        names.update(re.findall(r"([\w.+-]+\.whl)(?:\.metadata)?", text))
        names.update(re.findall(r"(?:Downloading|Using cached) ([\w.+-]+\.tar\.gz)", text))
    names.update(manifest)

    def fetch(name):
        if name.endswith(".whl"):
            package, version = name.split("-", 2)[:2]
        else:
            package, version = name.removesuffix(".tar.gz").rsplit("-", 1)
        for attempt in range(3):
            try:
                if args.platform == "amd64" and package in ("torch", "torchvision"):
                    index = f"https://download.pytorch.org/whl/cpu/{package}/"
                    target = f"{package}-{version.split('+')[0]}+cpu-cp39-cp39-linux_x86_64.whl"
                    with urlopen(index, timeout=45) as response:
                        links = re.findall(r'href="([^"]+)"', response.read().decode())
                    url = next(
                        urljoin(index, link)
                        for link in links
                        if unquote(urlparse(link).path.rsplit("/", 1)[-1]) == target
                    )
                    expected = urlparse(url).fragment.removeprefix("sha256=")
                    if len(expected) != 64:
                        raise ValueError("PyTorch index lacks wheel fingerprint")
                    version = version.split("+")[0] + "+cpu"
                else:
                    with urlopen(
                        f"https://pypi.org/pypi/{package}/{version}/json", timeout=45
                    ) as response:
                        data = json.load(response)
                    if args.platform == "amd64" and "aarch64" in name:
                        tags = "-".join(name.split("-")[-3:-1])
                        asset = next(
                            item
                            for item in data["urls"]
                            if "x86_64" in item["filename"]
                            and f"-{tags}-" in item["filename"]
                            and "manylinux" in item["filename"]
                        )
                    else:
                        asset = next(item for item in data["urls"] if item["filename"] == name)
                    target, url, expected = (
                        asset["filename"],
                        asset["url"],
                        asset["digests"]["sha256"],
                    )
                path = args.output / target
                temporary = path.with_suffix(".part")
                if not path.exists() or digest(path) != expected:
                    reused = args.reuse / target if args.reuse else None
                    if reused and reused.exists() and digest(reused) == expected:
                        shutil.copy2(reused, temporary)
                    else:
                        with urlopen(url, timeout=120) as response, temporary.open("wb") as output:
                            while chunk := response.read(1024 * 1024):
                                output.write(chunk)
                    if digest(temporary) != expected:
                        raise ValueError("Package file fingerprint mismatch")
                    temporary.replace(path)
                return target, {
                    "sha256": expected,
                    "bytes": path.stat().st_size,
                    "package": package,
                    "version": version,
                }
            except Exception as exc:
                if attempt == 2:
                    print("Unavailable", name, type(exc).__name__, flush=True)
                    return name, None
                sleep(2**attempt)

    missing = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, (name, receipt) in enumerate(pool.map(fetch, sorted(names)), 1):
            if receipt is None:
                missing.append(name)
                continue
            manifest[name] = receipt
            if i % 20 == 0:
                print(i, "/", len(names), "verified", flush=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    if missing:
        raise RuntimeError(f"Missing PyPI artifacts: {len(missing)}")
    print("Verified", len(manifest), "packages", flush=True)


if __name__ == "__main__":
    main()
