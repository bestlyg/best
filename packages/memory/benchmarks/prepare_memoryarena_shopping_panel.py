"""用官方转换器生成 Bundled Web Shopping 的离线任务和类别隔离面板。"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from official_memoryarena_math import DATA_REVISION, UPSTREAM


DATASET_SHA = "4411a2da528a33dc6aca519b49cc225895363f18b2d19b191fddb501200134ef"
CONVERTER = "env/env_systems/web_shopping_env/runtime/runner/task_files.py"


def select_groups(panel, split, *, smoke=False, screen_groups=None):
    """开发小样按类别轮取整组，组内任务链始终使用冻结面板。"""
    groups = panel["panels"][split]
    if screen_groups is None:
        if smoke and split != "dev":
            raise ValueError("Shopping smoke requires the development split")
        return groups[:1] if smoke else groups
    if (split != "dev" or smoke or type(screen_groups) is not int
            or not 2 <= screen_groups < len(groups)):
        raise ValueError("Shopping screening requires a partial development panel")
    categories = defaultdict(deque)
    for group in groups:
        categories[group["family"]].append(group)
    active = deque(categories.values())
    selected = []
    while len(selected) < screen_groups:
        category = active.popleft()
        selected.append(category.popleft())
        if category:
            active.append(category)
    return selected


def minimum_paired_steps(smoke, screen_groups):
    """最多按一百个非共享步骤设定开发结算门槛。"""
    if smoke:
        return 5
    return min(100, 5 * screen_groups) if screen_groups is not None else 100


def freeze(upstream: Path, dataset: Path, output: Path, seed: str) -> None:
    """固定评估输入。类别和整组购买序列都留在同一面板。"""
    if subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip() != UPSTREAM:
        raise ValueError("Unexpected MemoryArena source version")
    if subprocess.check_output(["git", "-C", str(upstream), "diff", "HEAD", "--name-only"], text=True).strip():
        raise ValueError("Official MemoryArena source changed")
    raw = dataset.read_bytes()
    if sha256(raw).hexdigest() != DATASET_SHA:
        raise ValueError("Unexpected official bundled shopping dataset")
    rows = [json.loads(line) for line in raw.splitlines()]
    if len(rows) != 150 or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Official shopping task identities differ")
    family_counts = Counter(row["category"].rsplit("_item_", 1)[0] for row in rows)
    if sorted(family_counts.values()) != [30] * 5:
        raise ValueError("Unexpected official shopping category distribution")
    families = sorted(family_counts, key=lambda family: sha256(f"{seed}:{family}".encode()).digest())
    dev_families = set(families[:3])
    sys.path.insert(0, str(upstream))
    from env.env_systems.web_shopping_env.runtime.runner.task_files import _reconstruct_task_def_from_hf_row

    panels = {"dev": [], "holdout": []}
    artifacts = {}
    for row in sorted(rows, key=lambda item: sha256(f"{seed}:{item['id']}".encode()).digest()):
        if type(row["id"]) is not int or row["id"] < 0 or len(row["questions"]) != 6 or len(row["answers"]) != 6:
            raise ValueError("Invalid official shopping group")
        family = row["category"].rsplit("_item_", 1)[0]
        task = _reconstruct_task_def_from_hf_row(row)
        if len(task["steps"]) != 6:
            raise ValueError("Official converter did not produce six shopping steps")
        name = f"tasks/{row['id']:03d}.json"
        content = (json.dumps(task, ensure_ascii=False, indent=2) + "\n").encode()
        artifacts[name] = content
        panels["dev" if family in dev_families else "holdout"].append({
            "id": row["id"], "category": row["category"], "family": family, "questions": len(task["steps"]),
            "task_file": name, "sha256": sha256(content).hexdigest(),
        })
    counts = {split: sum(group["questions"] for group in groups) for split, groups in panels.items()}
    if min(counts.values()) < 100:
        raise ValueError("Insufficient independent shopping decisions")
    panel = {
        "upstream": UPSTREAM, "dataset_revision": DATA_REVISION, "dataset_sha256": DATASET_SHA,
        "converter_sha256": sha256((upstream / CONVERTER).read_bytes()).hexdigest(), "seed": seed,
        "questions": counts, "panels": panels,
    }
    artifacts["panel.json"] = (json.dumps(panel, indent=2) + "\n").encode()
    if output.exists():
        if any((output / name).read_bytes() != blob for name, blob in artifacts.items()):
            raise ValueError("Frozen shopping tasks or panel differ")
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=output.parent, prefix=f".{output.name}-") as tmp:
            stage = Path(tmp)
            (stage / "tasks").mkdir()
            for name, blob in artifacts.items():
                (stage / name).write_bytes(blob)
            stage.rename(output)
    print(json.dumps({"panel_sha256": sha256(artifacts["panel.json"]).hexdigest(),
                      "groups": {name: len(groups) for name, groups in panels.items()}, "questions": counts}))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--seed", default="best-memory-arena-shopping-v1")
    args = parser.parse_args()
    freeze(args.upstream.resolve(), args.dataset, args.output_dir, args.seed)


if __name__ == "__main__":
    main()
