"""从评估回执的暴露清单封存完整 ALFWorld 场景，不调用模型或原生任务。"""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from full_protocol import ALFWORLD_TRAIN_SHA
from official_alfworld import alfworld_scenes


SEED = "alfworld-configured-scene-reserve-v2"
MINIMUM = 150


def freeze(catalogue: Path, inventory: Path):
    """在未声明过的整场景之间按固定种子排序，直到达到预设游戏数。"""
    inventory_bytes = inventory.read_bytes()
    audit = json.loads(inventory_bytes)
    meta = audit["summary"]["train_valid"]
    if (audit["ambiguous"] or sha256(catalogue.read_bytes()).hexdigest() != ALFWORLD_TRAIN_SHA
            or meta["dataset_sha256"] != ALFWORLD_TRAIN_SHA):
        raise ValueError("Expected a complete exposure audit for the official ALFWorld catalogue")
    scenes = alfworld_scenes(catalogue)
    eligible = meta["games_in_scenes_never_declared_by_receipts"]
    counts = Counter(scenes)
    if any(count < 1 or count != counts[scene] for scene, count in eligible.items()):
        raise ValueError("Unexposed scene counts differ from the catalogue")
    chosen = {}
    size = 0
    for scene in sorted(eligible, key=lambda name: sha256(f"{SEED}:scene:{name}".encode()).digest()):
        chosen[scene] = eligible[scene]
        size += eligible[scene]
        if size >= MINIMUM:
            break
    if size < MINIMUM:
        raise ValueError("Fewer than 150 games in scenes absent from recorded work")
    indices = sorted((i for i, scene in enumerate(scenes) if scene in chosen),
                     key=lambda i: sha256(f"{SEED}:game:{i}".encode()).digest())
    return {"schema": 1, "official_split": "train_valid", "dataset_sha256": ALFWORLD_TRAIN_SHA,
            "exposure_inventory_sha256": sha256(inventory_bytes).hexdigest(), "seed": SEED,
            "minimum_selected_games": MINIMUM, "unexposed_scenes_in_audit": len(eligible),
            "unexposed_games_in_audit": sum(eligible.values()), "scene_sizes": chosen, "indices": indices}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("catalogue", "inventory", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    panel = freeze(args.catalogue, args.inventory)
    raw = (json.dumps(panel, sort_keys=True, indent=2) + "\n").encode()
    with args.output.open("xb") as output:
        output.write(raw)
    print(json.dumps({"scenes": len(panel["scene_sizes"]), "games": len(panel["indices"]),
                      "manifest_sha256": sha256(raw).hexdigest()}))
