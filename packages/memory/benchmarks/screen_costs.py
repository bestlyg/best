"""重算同一负载的开发评测开销。跨批次只核对完整复用的在线前缀，不输出质量对比。"""

import argparse
import json
from pathlib import Path

from compare_screens import load_run, read_panel
from evaluate import native


def costs(path, run, key, arms, *, cross_rotation):
    """从原生回执复核计数。没有采集调用量的面板保留空值。"""
    doc, stats = read_panel(path, run, key, arms)
    protocol = doc["protocol"]
    selection = protocol["screening"]
    workload = {k: selection.get(k) for k in (
        "seed", "method", "population_sha256", "units_sha256", "travelers", "initial_state")}
    if cross_rotation:
        # 只忽略没有用于连续前缀的抽样种子。原生任务种子仍由 inputs 核对。
        if selection["method"] != "continuous-prefix":
            raise ValueError("Cannot compare rotated development samples")
        del workload["seed"]
        workload.update(control=stats["control_sha256"], history=stats["control_history_sha256"])
    # 实现、两臂先后与缓存可改变耗时。其余协议（包括输入、模型、预算和评分参数）须逐项匹配。
    inputs = {k: v for k, v in protocol.items() if k not in (
        "evaluation", "screening", "raw_logs", "runner_sha256", "runner_sha", "engine_commit", "engine_tree_sha",
        "engine_sha", "harness_sha", "encoder_sha", "omni_adapter_sha", "order_helper_sha", "arm_order",
        "delivery_fingerprints")}
    config = protocol["evaluation"]["config"]
    shared = {k: v for k, v in config.items() if k != "passage_cache_scope"}
    result = {k: stats[k] for k in ("receipt_sha256", "attempted", "valid", "failed", "reused", "saved_calls")}
    if cross_rotation:
        result["control_receipt_sha256"] = selection.get("control_receipt_sha256")
        result["control_rotation"] = selection.get("control_rotation", run["rotation"])
    result["config_sha256"] = protocol["evaluation"]["config_sha256"]
    result["seconds"] = run["results"][key]["elapsed_seconds"]
    result["calls"] = {k: v["answer_judge_calls"] for k, v in stats["arms"].items()}
    result["passages"] = ({k: stats["passages"][k] for k in ("encoded", "reused")} if "passages" in stats else None)
    return (workload, inputs, shared), result


def compare_costs(before, after, *, allow_reorder=False):
    """默认要求相同队列。校准调度时只允许启动次序变化，仍逐项核对负载。"""
    a, first = load_run(before)
    b, second = load_run(after)
    cross = a["rotation"] != b["rotation"]
    if (any(a[k] != b[k] for k in ("tier", "jobs"))
            or (cross and (a["commit"] != b["commit"] or a["runtime"] != b["runtime"] or a["panels"] != b["panels"]))
            or set(a["panels"]) != set(b["panels"]) or (not allow_reorder and a["panels"] != b["panels"])):
        raise ValueError("Different development schedule")
    report = {"tier": a["tier"], "rotation": a["rotation"], "jobs": a["jobs"], "formal": False,
              "before": {"commit": a["commit"], "summary_sha256": first, "seconds": a["elapsed_seconds"]},
              "after": {"commit": b["commit"], "summary_sha256": second, "seconds": b["elapsed_seconds"]},
              "seconds_saved": round(a["elapsed_seconds"] - b["elapsed_seconds"], 3), "panels": {}}
    if a["panels"] != b["panels"]:
        report["dispatch_order"] = {"before": a["panels"], "after": b["panels"]}
    if cross:
        report["before"]["rotation"] = report.pop("rotation")
        report["after"]["rotation"] = b["rotation"]
    for key in a["panels"]:
        arms = native(key, before)[2]
        left, old = costs(before, a, key, arms, cross_rotation=cross)
        right, new = costs(after, b, key, arms, cross_rotation=cross)
        if left != right or old["attempted"] != new["attempted"]:
            raise ValueError(f"Different native inputs, selection or runtime for {key}")
        if cross and (old["reused"] or new["reused"] != old["attempted"]
                      or new["control_rotation"] != a["rotation"]
                      or new["control_receipt_sha256"] != old["receipt_sha256"]
                      or new["saved_calls"] != old["calls"][arms[0]] or new["calls"][arms[0]] != 0):
            raise ValueError(f"Missing direct reuse of the complete original control for {key}")
        report["panels"][key] = {"before": old, "after": new, "seconds_saved": round(old["seconds"] - new["seconds"], 3)}
    for side in ("before", "after"):
        panels = {k: v[side] for k, v in report["panels"].items()}
        total = report[side]
        for field in ("attempted", "valid", "failed", "reused"):
            total[field] = sum(p[field] for p in panels.values())
        total["known_calls"] = sum(n for p in panels.values() for n in p["calls"].values() if n is not None)
        total["known_saved_calls"] = sum(p["saved_calls"] for p in panels.values() if p["saved_calls"] is not None)
        total["unmetered_panels"] = [k for k, v in panels.items() if None in v["calls"].values()]
        measured = [p["passages"] for p in panels.values() if p["passages"]]
        total["passages"] = {k: sum(p[k] for p in measured) for k in ("encoded", "reused")} if measured else None
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--allow-reorder", action="store_true",
                        help="Compare elapsed time with the same workload and workers in a different launch order")
    args = parser.parse_args()
    print(json.dumps(compare_costs(args.before, args.after, allow_reorder=args.allow_reorder),
                     indent=2, allow_nan=False))
