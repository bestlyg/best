"""在网络受限时，用已核验的官方归档重建 ALFWorld worker 的 Docker 构建上下文。"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


ALFWORLD_COMMIT = "a5d3476e65e3effc2ac9b7f2493979ba6794e2a6"
ASSETS = {
    "source-a5d3476.tar.gz": "f8ed553e0dfc4594bca8ec40bbd70b55a5fafc62bacab9db3cd68975b1bf9b2a",
    "json_2.1.1_json.zip": "25171f16e20ad7b048c47275c45b0babf3aa1cbab29cec97387922350a9844bc",
    "json_2.1.1_pddl.zip": "913942ebed06659ea0da2f8122512d98bc6add30d84961ca803132d8fbcad585",
    "json_2.1.1_tw-pddl.zip": "d376c4bbb097c068528a2a9805e358e4cd14bc75c4d68a24e5141aebd234ef67",
    "fast-downward-faster-replan.zip": "85a08d6e615d5eae14320636ac2dee24ffcfda9fec551c362b7e880737128e98",
    "textworld-handcoded-expert-integration.zip": "21f78fbf766391e4757680a4332b6273712b162506fd561b619c66d9aa9181d3",
    "I7_6M62_Linux_all.tar.gz": "684e33d37e6fd21a1822233ddf35937f3a365c4a366486a113c5f32015d93cbd",
}
SOURCE_ARCHIVES = {
    "fast-downward-faster-replan.zip": (
        "https://github.com/MarcCote/downward/archive/faster_replan.zip",
        "84769171b9d965bf5739eaa7cf6604b0d9697534",
    ),
    "textworld-handcoded-expert-integration.zip": (
        "https://github.com/MarcCote/TextWorld/archive/handcoded_expert_integration.zip",
        "634f9f91fec732a79dd9e7623675301a53f06623",
    ),
}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--wheelhouse", type=Path)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--base-manifest", type=Path)
    args = parser.parse_args()
    if args.offline and not args.wheelhouse:
        parser.error("--offline requires --wheelhouse")
    args.output.mkdir(parents=True, exist_ok=True)
    receipts = {}
    for name, expected in ASSETS.items():
        source = args.assets / name
        if digest(source) != expected:
            raise ValueError(f"ALFWorld asset fingerprint mismatch: {name}")
        shutil.copy2(source, args.output / name)
        receipts[name] = {"sha256": expected, "bytes": source.stat().st_size}

    for name in (
        "src/server/tasks/alfworld",
        "configs/tasks/alfworld.yaml",
        "data/alfworld",
        "extra/worker-entrypoint.sh",
    ):
        source = args.upstream / name
        destination = args.output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, destination, dirs_exist_ok=True)
        else:
            shutil.copy2(source, destination)
    official = args.upstream / "src/server/tasks/alfworld/Dockerfile"
    original = official.read_text()
    start = original.index("RUN curl -L -o json_2.1.1_json.zip")
    end = original.index("FROM python:3.9-bookworm")
    # 保留官方环境和任务文件；归档下载放到宿主，避免容器网络不稳定。
    local = (
        original[:start]
        + """COPY json_2.1.1_json.zip json_2.1.1_pddl.zip json_2.1.1_tw-pddl.zip /data/
RUN unzip json_2.1.1_json.zip -d /data && rm json_2.1.1_json.zip && \\
    unzip json_2.1.1_pddl.zip -d /data && rm json_2.1.1_pddl.zip && \\
    unzip json_2.1.1_tw-pddl.zip -d /data && rm json_2.1.1_tw-pddl.zip

"""
        + original[end:]
    )
    local = local.replace(
        f"ADD https://github.com/alfworld/alfworld.git#{ALFWORLD_COMMIT} /usr/src/alfworld",
        f"ADD source-a5d3476.tar.gz /usr/src/\nRUN mv /usr/src/alfworld-{ALFWORLD_COMMIT} /usr/src/alfworld",
    )
    # Python 3.9 上最新 spaCy sdist 需要不可安装的 Thinc 版本，固定已验证存在 Python 3.9 wheel 的组合。
    constraints = {"spacy": "3.7.5", "thinc": "8.2.5", "blis": "0.7.11"}
    local = local.replace('echo "blis<=1.2.0"', 'echo "blis==0.7.11"')
    local = local.replace(
        "apt-get install -y build-essential cmake libgl1",
        "apt-get install -y build-essential cmake libgl1 unzip",
        1,
    )
    continuation = " " + chr(92) + "\n"
    local = local.replace(
        "RUN --mount=type=cache,target=/root/.cache/pip",
        "COPY "
        + " ".join(SOURCE_ARCHIVES)
        + " I7_6M62_Linux_all.tar.gz /sources/\n"
        + "RUN unzip -q /sources/fast-downward-faster-replan.zip -d /sources/ && "
        + "sed -i \"s/'--library'/'--library', '-j1'/\" /sources/downward-faster_replan/setup.py && "
        + "unzip -q /sources/textworld-handcoded-expert-integration.zip -d /sources/ && "
        + "cp /sources/I7_6M62_Linux_all.tar.gz /sources/TextWorld-handcoded_expert_integration/textworld/thirdparty/\n"
        + "RUN --mount=type=cache,target=/root/.cache/pip",
        1,
    )
    source_links = {
        "fast-downward-faster-replan.zip": "downward-faster_replan",
        "textworld-handcoded-expert-integration.zip": "TextWorld-handcoded_expert_integration",
    }
    source_lines = "".join(
        f"    sed -i 's|{url}|file:///sources/{source_links[name]}|' /usr/src/alfworld/requirements.txt &&"
        + continuation
        for name, (url, _) in SOURCE_ARCHIVES.items()
    )
    local = local.replace("    sed -i '/numpy/d'", source_lines + "    sed -i '/numpy/d'", 1)
    constraint_lines = "".join(
        f'    echo "{name}=={version}" >> /usr/src/alfworld/requirements.txt &&' + continuation
        for name, version in constraints.items()
        if name != "blis"
    )
    local = local.replace('    echo "jsonlines"', constraint_lines + '    echo "jsonlines"')
    wheels = {}
    if args.wheelhouse:
        wheels = json.loads((args.wheelhouse / "manifest.json").read_text())
        destination = args.output / "wheelhouse"
        destination.mkdir(exist_ok=True)
        for name, receipt in wheels.items():
            if (
                Path(name).name != name
                or not name.endswith((".whl", ".tar.gz"))
                or "aarch64" in name
                or "arm64" in name
            ):
                raise ValueError("Expected a Linux AMD64 package file")
            source = args.wheelhouse / name
            if digest(source) != receipt["sha256"] or source.stat().st_size != receipt["bytes"]:
                raise ValueError(f"Wheel fingerprint mismatch: {name}")
            shutil.copy2(source, destination / name)
        wheel_env = "ENV PIP_NO_INDEX=1 PIP_FIND_LINKS=/wheels\n" if args.offline else ""
        local = local.replace(
            "RUN --mount=type=cache,target=/root/.cache/pip",
            "COPY wheelhouse/ /wheels/\n"
            + wheel_env
            + "RUN --mount=type=cache,target=/root/.cache/pip",
            1,
        )
        # pip 在远端与本地有同版本候选时仍可能重复下载；先安装经过指纹核验的 wheel，后续统一解析依赖。
        preinstall = {**constraints, "numpy": "1.26.4", "torch": "1.13.1", "torchvision": "0.14.1"}
        local_wheels = [
            "/wheels/" + name
            for name, receipt in sorted(wheels.items())
            if name.endswith(".whl")
            and preinstall.get(receipt["package"].lower().replace("_", "-"))
            == receipt["version"].split("+", 1)[0]
        ]
        if len(local_wheels) != len(preinstall):
            raise ValueError("Expected one pinned wheel per runtime package")
        local = local.replace(
            "python -m pip install" + continuation,
            "python -m pip install --no-deps "
            + " ".join(local_wheels)
            + " &&"
            + continuation
            + "    python -m pip install --find-links /wheels"
            + continuation,
            1,
        )
    base = None
    if args.base_manifest:
        base = json.loads(args.base_manifest.read_text())
        image = json.loads(
            subprocess.check_output(["docker", "image", "inspect", base["local_tag"]], text=True)
        )[0]
        if (
            image["Architecture"] != "amd64"
            or image["Id"] != base["local_image_id"]
            or image["RootFS"]["Layers"] != base["rootfs_diff_ids"]
        ):
            raise ValueError("Base image fingerprint mismatch")
        local = local.replace(
            "FROM python:3.9-bookworm AS worker", f"FROM {base['local_tag']} AS worker", 1
        )
    dockerfile = args.output / "Dockerfile"
    dockerfile.write_text(local)
    manifest = {
        "upstream_commit": subprocess.check_output(
            ["git", "-C", str(args.upstream), "rev-parse", "HEAD"], text=True
        ).strip(),
        "alfworld_commit": ALFWORLD_COMMIT,
        "release": "0.2.2",
        "assets": receipts,
        "runtime_constraints": constraints,
        "source_archive_commits": {name: commit for name, (_, commit) in SOURCE_ARCHIVES.items()},
        "wheelhouse": wheels,
        "offline": args.offline,
        "platform": "linux/amd64",
        "fast_downward_build_jobs": 1,
        "base_image": base,
        "official_dockerfile_sha": digest(official),
        "local_dockerfile_sha": digest(dockerfile),
    }
    (args.output / "assets-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
