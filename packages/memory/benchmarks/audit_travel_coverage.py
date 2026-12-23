"""用旅行组的起始行程核对历史重合并冻结候选划分，不读取答题结果做选样。"""

import argparse
from collections import Counter
import json
from pathlib import Path

from audit_native_overlap import declared_groups
from evaluate import native
from travel_panels import ITINERARY_SHA, LEGACY_SEED, freeze_panel, itinerary_dispatch, plan_split, usage_record
from product_baseline import fingerprint
from smoke import digest


def audit(root):
    """固定划分不随未来评估移动。新增接触按整份基础行程回报，不能换题补足。"""
    cmd, _, _ = native("travel", root)
    dataset, path = (Path(cmd[cmd.index(k) + 1]) for k in ("--dataset", "--panel"))
    history = json.loads(Path(__file__).with_name("native-exposure-v1.json").read_bytes())
    if digest(path) != history["panels"]["travel"]["manifest_sha256"]:
        raise ValueError("Different historical travel panel")
    cases, previous = freeze_panel(dataset, path, LEGACY_SEED)
    manifest, origins, days, overlap = plan_split(cases, previous)
    directory = root / "receipts"
    declared, inputs = declared_groups(directory, "travel", previous["dataset_sha"])
    # 即使中断导致原回执缺失，也纳入已落盘的原生单组计划。
    generated = {p.stem.removeprefix("generated_plan_") for p in directory.rglob("generated_plan_*.json")
                 if p.parent.name in ("long_context", "best-memory-hybrid")}
    prior = set(previous["dev"]) | set(previous["holdout"])
    scheduled = {key for split in ("validation", "test") if usage_record(directory, split).exists()
                 for key in manifest[split]}
    reservations = {path.name.removeprefix("probe-")
                    for path in usage_record(directory, "validation").parent.glob("probe-*")}
    if not reservations <= {origins[key] for key in manifest["validation"]}:
        raise ValueError("Unknown Travel validation probe itinerary")
    scheduled.update(key for key in manifest["validation"] if origins[key] in reservations)
    exposed = prior | declared | generated | scheduled
    if not exposed <= cases.keys():
        raise ValueError("Unknown historical travel group")
    used = {origins[k] for k in exposed}
    stats = {}
    for split in manifest["questions"]:
        keys = set(manifest[split])
        plans = {origins[k] for k in keys}
        shared = {k for k in keys if origins[k] in used}
        stats[split] = {
            "groups": len(keys), "travelers": manifest["questions"][split], "itineraries": len(plans),
            "itineraries_by_days": Counter(days[k] for k in plans),
            "prior_groups": len(keys & exposed), "prior_itineraries": len(plans & used),
            "groups_on_prior_itineraries": len(shared),
            "travelers_on_prior_itineraries": sum(len(cases[k]["questions"]) for k in shared),
        }
    return {
        "auditor_sha256": digest(Path(__file__)), "manifest_sha256": fingerprint(manifest),
        "previous_manifest_sha256": digest(path), "protocols": len(inputs),
        "selections_sha256": fingerprint(inputs), "declared_groups": len(declared),
        "generated_groups": len(generated), "old_shared_itineraries": overlap,
        "old_groups": len(prior), "old_travelers": sum(previous["questions"].values()),
        "groups": len(cases), "itineraries": len(set(origins.values())),
        "travelers": sum(len(c["questions"]) for c in cases.values()), "independence_verified": False,
        "splits": stats, "manifest": manifest,
    }


def register_itineraries(root, split, manifest_path, output):
    """登记之前先看已有协议和原生落盘记录，最终测试只允许首次独占派发。"""
    directory = root / "receipts"
    with itinerary_dispatch(directory):
        before = audit(root)
        if (before["manifest_sha256"] != ITINERARY_SHA
                or json.loads(manifest_path.read_bytes()) != before["manifest"]):
            raise ValueError("Different preregistered travel manifest")
        scope = before["splits"][split]
        matches = scope["groups_on_prior_itineraries"]
        marker = usage_record(directory, split)
        if split == "test" and matches:
            raise ValueError("Final travel itineraries previously exposed")
        try:
            with marker.open("x") as stream:
                stream.write(fingerprint(str(output.resolve())))
        except FileExistsError:
            if split == "test":
                raise ValueError("Final travel test already scheduled") from None
            matches = scope["groups"]
    return {"split": split, "reserved_groups": scope["groups"], "overlapping_groups": matches,
            "manifest_sha256": digest(manifest_path), "itineraries": scope["itineraries"],
            "prior_audit_sha256": fingerprint(before)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    args = parser.parse_args()
    print(json.dumps(audit(args.root), indent=2, sort_keys=True))
