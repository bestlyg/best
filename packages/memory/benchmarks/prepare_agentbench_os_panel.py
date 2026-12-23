"""从 AgentMemoryBench 官方 Shell 任务固定开发和独立留出面板。"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

UPSTREAM = "9dfda8dede15bf16518524e4614ed89344795413"
ROOT = "data/os_interaction"
TRAINING = f"{ROOT}/train_0317/training.json"
EXCLUDED = {f"{ROOT}/data/6/new.json:3": "Security-specific fixture outside the shell operations panel"}
DEVELOPMENT_COUNT = 150


def freeze_panel(upstream: Path, output: Path, seed: str) -> dict:
    """原生训练集提供开发题，标准任务用于只读留出。"""
    git = ["git", "-C", str(upstream)]
    revision = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    if revision != UPSTREAM:
        raise ValueError("Unexpected AgentMemoryBench source revision")
    scope = [ROOT, "configs/tasks/os.yaml", "src/server/tasks/os_interaction"]
    if subprocess.check_output([*git, "diff", "HEAD", "--name-only", "--", *scope], text=True).strip():
        raise ValueError("Official shell source or fixtures changed")
    listing = subprocess.check_output([*git, "ls-tree", "-r", "--name-only", revision, ROOT], text=True)
    standard_files = sorted(path for path in listing.splitlines()
                            if re.fullmatch(rf"{ROOT}/data/[1-7]/[^/]+\.json", path))
    identities = {"dev": [], "holdout": []}
    questions = {"dev": set(), "holdout": set()}
    files = {}
    for filename in [TRAINING, *standard_files]:
        raw = subprocess.check_output([*git, "show", f"{revision}:{filename}"])
        files[filename] = sha256(raw).hexdigest()
        split = "dev" if filename == TRAINING else "holdout"
        bundle = json.loads(raw)
        for index, task in enumerate(bundle if isinstance(bundle, list) else [bundle]):
            identity = f"{filename}:{index}"
            question = " ".join(task["description"].split()).casefold()
            if not question or not (set(task["evaluation"]) & {"match", "check"}):
                raise ValueError("Unexpected official shell task schema")
            questions[split].add(question)
            identities[split].append(identity)
    if (len(identities["dev"]), len(identities["holdout"])) != (1000, 144):
        raise ValueError("Unexpected official shell panel size")
    if questions["dev"] & questions["holdout"] or not EXCLUDED.keys() <= set(identities["holdout"]):
        raise ValueError("Shell panel independence or exclusions differ")
    identities["dev"].sort(key=lambda identity: sha256(f"{seed}:{identity}".encode()).digest())
    panel = {"upstream": revision, "scope": scope, "seed": seed, "files": files, "exclusions": EXCLUDED,
             "dev": identities["dev"][:DEVELOPMENT_COUNT],
             "holdout": [identity for identity in identities["holdout"] if identity not in EXCLUDED]}
    if output.exists():
        if json.loads(output.read_bytes()) != panel:
            raise ValueError("Frozen shell panel differs")
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        staged = output.with_suffix(".tmp")
        staged.write_text(json.dumps(panel, ensure_ascii=False, indent=2) + "\n")
        staged.replace(output)
    return panel


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--panel", required=True, type=Path)
    parser.add_argument("--seed", default="best-memory-agentbench-os-v1")
    args = parser.parse_args()
    panel = freeze_panel(args.upstream, args.panel, args.seed)
    print(json.dumps({"dev": len(panel["dev"]), "holdout": len(panel["holdout"]),
                      "panel_sha256": sha256(args.panel.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
