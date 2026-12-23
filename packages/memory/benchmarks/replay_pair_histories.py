"""在两条已结算的开发历史上分别固定前史，比较推荐版和一次 SDK 实验。只复核交付，不重判任务。"""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic

from agentmemorybench_adapter import AgentMemoryBenchMemory
from benchmark_online import messages_digest
from compare_screens import load_run, read_panel
from evaluate import native
from onnx_embedding import LocalE5
from product_baseline import (
    BUDGET, LIMIT, MODEL, PAIR_EVENTS, PAIRED_EVIDENCE, PRODUCT, development, evaluation, product_memory,
)
from replay_pairs import compare


def replay(root, directory, panel, run, *, experiment, candidate):
    """按本轮真实历史喂给两套独立 SDK，原注入校验通过后才接收下一段历史。"""
    start = monotonic()
    doc, stats = read_panel(directory, run, panel, native(panel, root)[2])
    embedding = root / "models/multilingual-e5-small"
    contract = evaluation(PRODUCT, MODEL, embedding, BUDGET, LIMIT)
    options = {"pairs": True} if experiment == PAIR_EVENTS else {"evidence_plugin": PAIRED_EVIDENCE[experiment]}
    observed, counterfactual = (options, {}) if candidate else ({}, options)
    if (doc["protocol"]["evaluation"] != development(contract, session_order=False, **observed)
            or stats["failed"] or stats["valid"] != len(doc["rows"])):
        raise ValueError("Expected the original composer checkout and an intact development sequence")
    task = doc["protocol"]["bench"]
    steps = []
    original = AgentMemoryBenchMemory(dict(profile=PRODUCT, embedding_dir=embedding, budget=BUDGET,
                                            limit=LIMIT, **observed))
    try:
        alternate = product_memory(LocalE5(embedding, cache_queries=False), **counterfactual)
        other = original.runner.run(alternate.__aenter__())
        try:
            original.memory = compare(original.memory, other, steps)
            for i, row in enumerate(doc["rows"]):
                best = row["arms"]["best_memory"]
                history = row["traces"]["best_memory"] if panel == "os" else best["history"]
                end = next((j for j, m in enumerate(history) if m["role"] == "assistant"), len(history))
                injected = original.use_memory(task, history[:end])
                if len(steps) != i + 1 or messages_digest(injected) != best["initial_messages_sha"]:
                    raise ValueError(f"Original SDK injection differs at step {i}")
                if i + 1 < len(doc["rows"]):
                    original.update_memory(task, history, {})
        finally:
            original.runner.run(alternate.__aexit__(None, None, None))
    finally:
        original.close()
    # compare 的 before 始终表示正在复核的原件，汇总则固定按策略命名。
    label = "pairs" if experiment == PAIR_EVENTS else PAIRED_EVIDENCE[experiment]
    totals = {PRODUCT: Counter(), label: Counter()}
    changes = Counter()
    for step, row in zip(steps, doc["rows"], strict=True):
        # 两套 SDK 都退出后才关联原生判分，回放时没有任何结果或奖励输入。
        step["native_correct"] = row["arms"]["best_memory"]["correct"]
        for name, side in ((PRODUCT, "after" if candidate else "before"),
                           (label, "before" if candidate else "after")):
            totals[name].update(step[side])
        if step["added"] or step["lost"]:
            changes["selection"] += 1
        elif step["before_sha256"] != step["after_sha256"]:
            changes["order"] += 1
        else:
            changes["unchanged"] += 1
    return {"steps": steps, "totals": totals, "changes": changes,
            "elapsed_seconds": round(monotonic() - start, 3)}


def delivery_boundary(before, after):
    """分别固定两条前史，取任一前史首次改变交付的题号。此后仍可能受历史分叉影响。"""
    first = {
        side: next((i for i, step in enumerate(steps, 1)
                    if step["before_sha256"] != step["after_sha256"]), None)
        for side, steps in (("before", before), ("after", after))
    }
    boundary = min((i for i in first.values() if i is not None), default=None)
    prefix = dict(pairs=0, improved=0, regressed=0)
    later = prefix.copy()
    for i, (a, b) in enumerate(zip(before, after, strict=True), 1):
        if a["query_sha256"] != b["query_sha256"]:
            raise ValueError("Different query sequence")
        left, right = a["native_correct"], b["native_correct"]
        if type(left) is not bool or type(right) is not bool:
            raise ValueError("Expected two native boolean grades")
        counts = prefix if boundary is None or i < boundary else later
        counts["pairs"] += 1
        counts["improved"] += right and not left
        counts["regressed"] += left and not right
    return {"first_change_by_history": first, "before_change": prefix, "from_change": later}


def audit(root, before, after, panel):
    """两次历史必须来自同一份通过原生复核的配对报告，且发起任务的查询逐项相同。"""
    raw = (after / "paired.json").read_bytes()
    report = json.loads(raw)
    entry = report["panels"][panel]
    experiment = report["experiment"]
    if (report["formal"] or experiment not in (PAIR_EVENTS, *PAIRED_EVIDENCE)
            or entry["valid"] != entry["attempted"] or entry["trajectory"]["verified_injections"] != entry["valid"]):
        raise ValueError("Expected a verified development pair report")
    histories = {}
    for side, path in (("before", before), ("after", after)):
        run, digest = load_run(path)
        if (digest != report[side]["summary_sha256"]
                or run["results"][panel]["receipt_sha256"] != entry[side]["receipt_sha256"]
                or (side == "after" and run["paired_summary_sha256"] != report["before"]["summary_sha256"])):
            raise ValueError("Pair report differs from the original runs")
        histories[side] = replay(root, path, panel, run, experiment=experiment, candidate=side == "after")
    left, right = (histories[side]["steps"] for side in ("before", "after"))
    boundary = delivery_boundary(left, right)
    if len(left) != entry["valid"] or any(
            boundary["before_change"][key] + boundary["from_change"][key] != entry[key]
            for key in ("improved", "regressed")):
        raise ValueError("Native outcomes differ from the paired report")
    return {"formal": False, "panel": panel, "experiment": experiment, "report_sha256": sha256(raw).hexdigest(),
            "delivery_boundary": boundary,
            "auditor_sha256": sha256(Path(__file__).read_bytes()).hexdigest(), "histories": histories}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=["alfworld", "db", "os"])
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.root, args.before, args.after, args.panel)
    with args.output.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
    print(json.dumps([h["changes"] for h in result["histories"].values()]))
