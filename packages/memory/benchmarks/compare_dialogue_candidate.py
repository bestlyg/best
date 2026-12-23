"""对照独立运行的 SDK 候选和原始开发答题。保留各侧失败，区分两侧及三侧共同有效分母。"""

import argparse
import asyncio
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

import answer_dialogue_screen as candidate
from compare_screens import load_run, read_panel
from evaluate import DIALOGUE, native
from evaluation_tiers import valid_arm
from paired_round_report import paired
from product_baseline import PRODUCT, frozen_settings
from product_report import group_interval, recall_timings
from replay_screen_grades import verify
from smoke import digest


def scores(rows, left, right):
    """胜负仅用共同判分。另保留单侧已知结果，计算缺失判分对全批差值的最坏和最好影响。"""
    changes = defaultdict(list)
    by_context = defaultdict(Counter)
    low = high = 0
    for row in rows:
        a, b = (row["arms"][name] for name in (left, right))
        low += (b["correct"] if valid_arm(b) else 0) - (a["correct"] if valid_arm(a) else 1)
        high += (b["correct"] if valid_arm(b) else 1) - (a["correct"] if valid_arm(a) else 0)
        # 相同原文也可能产生不同回答。缺失摘要不能算作相同，答题失败也要保留交付分母。
        kind = "unrecorded"
        if a.get("context_sha256") and b.get("context_sha256"):
            kind = "same" if a["context_sha256"] == b["context_sha256"] else "changed"
        group = by_context[kind]
        group["attempted"] += 1
        if valid_arm(a) and valid_arm(b):
            delta = b["correct"] - a["correct"]
            changes[row["case"]].append(delta)
            group.update(valid=1, baseline_correct=a["correct"], candidate_correct=b["correct"],
                         wins=delta > 0, losses=delta < 0, answer_changed=a["answer"] != b["answer"])
    return dict(paired(rows, left, right), groups=len(changes), group_bootstrap_95=group_interval(changes),
                by_context=dict(by_context),
                all_attempted_difference_bounds=[low / len(rows), high / len(rows)] if rows else None)


def compare(root, panel, original, offline, independent):
    """原件必须在同一 Git 检出及主机运行。复查两次交付、问答和判分，不从其他批次补缺。"""
    run, summary_sha = load_run(original)
    arms = native(panel, root)[2]
    base, stats = read_panel(original, run, panel, arms)
    original_proof = verify(original, root, panel)
    p = base["protocol"]
    frozen, files, plugin, source_sha = candidate.frozen_inputs(root, offline, panel)
    q = candidate.candidate_protocol(frozen, p["base_url"], source_sha)
    # 两侧唯一的执行差异是独立侧没有调度竞品。SDK 仅替换事先冻结的一个插件。
    independent_fields = {"profiles", "published_replay", "screening", "evaluation"}
    common = {k: v for k, v in p.items() if k not in independent_fields}
    if (common != {k: v for k, v in q.items() if k not in independent_fields}
            or p["evaluation"]["config"] != frozen_settings() or p["evaluation"]["commit"] != q["evaluation"]["commit"]
            or any(p["screening"][k] != q["screening"][k] for k in (
                "tier", "rotation", "panel", "seed", "initial_state", "population_sha256",
                "units", "sampler_sha256", "passage_cache"))
            or original_proof["summary_sha256"] != summary_sha or original_proof["receipt_sha256"] != stats["receipt_sha256"]):
        raise ValueError("Different original and independent dialogue protocols")
    path = independent / f"{panel}.json"
    saved = json.loads((independent / "candidate.json").read_bytes())
    proof = asyncio.run(candidate.audit(path, frozen, files, q))
    raw = path.read_bytes()
    if (proof != saved["audit"] or saved["offline_receipt_sha256"] != source_sha
            or saved["driver_sha256"] != digest(Path(candidate.__file__)) or saved["formal"]
            or not saved["candidate_only"] or saved["commit"] != run["commit"]
            or saved["config_sha256"] != q["evaluation"]["config_sha256"]
            or sha256(raw).hexdigest() != proof["receipt_sha256"]):
        raise ValueError("Changed candidate or offline receipt")
    rows = []
    for a, b in zip(base["rows"], json.loads(raw)["rows"], strict=True):
        if (a["case"], a["index"]) != (b["case"], b["index"]):
            raise ValueError("Different question order")
        rows.append({"case": a["case"], "arms": {**a["arms"], plugin: b["arms"][PRODUCT]}})
    complete = [r for r in rows if all(valid_arm(v) for v in r["arms"].values())]
    return {"formal": False, "panel": panel, "commit": run["commit"], "control": arms[0], "plugin": plugin,
            "auditor_sha256": digest(Path(__file__)), "candidate_summary_sha256": digest(independent / "candidate.json"),
            "before": original_proof, "after": proof, "before_recall_ms": recall_timings(panel, base, PRODUCT, candidate=True),
            "before_calls": {k: v["answer_judge_calls"] for k, v in stats["arms"].items()},
            "failed": {k: sum(not valid_arm(r["arms"][k]) for r in rows) for k in (*arms, plugin)},
            "sdk_only": scores(rows, PRODUCT, plugin), "all_valid": len(complete),
            "candidate_vs_control": scores(rows, arms[0], plugin),
            "on_common_control": scores(complete, PRODUCT, plugin),
            "against_control": scores(complete, arms[0], plugin)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=DIALOGUE)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--offline", type=Path, required=True)
    parser.add_argument("--independent", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(compare(args.root, args.panel, args.original, args.offline, args.independent),
                     indent=2, allow_nan=False))
