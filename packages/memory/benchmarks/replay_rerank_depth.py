"""在共享 Advanced 开发回执中固定初排和相对模型顺序，只比较重排深度的标注覆盖。"""

import argparse
from collections import Counter
import json
from pathlib import Path

from configured_candidate import CONFIGURED, SHARED_ADVANCED_FACTORY
from evaluation_tiers import valid_arm
from omni_dialogue import cases, digest
from omni_evidence_diagnostics import marked_longmem_messages
from product_baseline import fingerprint

DEPTHS = (20, 40, 80, 160)


def orders(recall):
    """只接受完整单轮排列。原始 160 档必须逐项复原，避免将补查或预算截断当作重排。"""
    (round_one,) = recall["rounds"]
    fused = round_one["fused"]
    ranked = recall["composition_candidates"]
    initial = sorted(fused, key=lambda x: -x["score"])
    positions = {fingerprint(x["ref"]): i for i, x in enumerate(initial)}
    if len(positions) != len(initial) or len(initial) < max(DEPTHS):
        raise ValueError("Incomplete or duplicated initial ranking")
    order = [positions[fingerprint(x["ref"])] for x in ranked]
    if sorted(order) != list(range(len(initial))):
        raise ValueError("Candidate pool changed after fusion")
    result = {}
    for depth in DEPTHS:
        indices = [i for i in order if i < depth] + list(range(depth, len(initial)))
        if depth == max(DEPTHS) and indices != order:
            raise ValueError("Archived full-depth ordering cannot be reproduced")
        result[depth] = [initial[i]["ref"].get("source_id") for i in indices]
    return result


def replay(run, dataset):
    """以共同有效题为母集。标签仅在排序完成后用于统计，不进入检索或重排。"""
    kind = "longmemeval-s"
    path = run / (kind + ".json")
    summary = json.loads((run / "summary.json").read_bytes())
    receipt = json.loads(path.read_bytes())
    protocol = receipt["protocol"]
    selection = protocol["evaluation"]["config"]["candidate"]
    if (digest(path) != summary["results"][kind]["receipt_sha256"]
            or digest(dataset) != protocol["dataset"] or protocol["kind"] != kind
            or protocol["split"] != "dev" or protocol["evaluation"]["track"] != "development"
            or selection["factory"] != SHARED_ADVANCED_FACTORY or selection["toml_sha256"] is not None
            or protocol["reranker_fusion_k"] is not None):
        raise ValueError("Expected verified shared Advanced development inputs")
    ids = {row["case"] for row in receipt["rows"]}
    if len(ids) != len(receipt["rows"]):
        raise ValueError("Duplicate development history")
    source = {raw["question_id"]: raw for raw in json.loads(dataset.read_bytes()) if raw["question_id"] in ids}
    stats = {depth: Counter() for depth in DEPTHS}
    totals = Counter(questions=len(ids))
    for row in receipt["rows"]:
        if len(row["arms"]) != 2 or not all(map(valid_arm, row["arms"].values())):
            continue
        arm = row["arms"][CONFIGURED]
        history_dir = run / "tasks" / kind / ("history-" + fingerprint(row["case"])[:20])
        question = json.loads((history_dir / "questions" / (fingerprint(row["index"])[:20] + ".json")).read_bytes())
        reranks = [a["rows"] for a in arm["auxiliary_audit"] if a["role"] == "rerank"]
        if (question["results"]["arms"][CONFIGURED]["context_sha256"] != arm["context_sha256"]
                or question["index"] != row["index"] or reranks != [max(DEPTHS)]):
            raise ValueError("Different archived context or rerank depth")
        prefixes = orders(question["recall"])
        totals["jointly_valid"] += 1
        case = source[row["case"]]
        _, history, _ = next(cases(kind, [case]))
        marks = marked_longmem_messages(case, history)
        if not marks:
            continue
        totals.update(annotated=1, marked_messages=len(marks))
        for depth, refs in prefixes.items():
            for k in (10, 50, 160):
                found = marks.intersection(refs[:k])
                stats[depth][f"hits_at_{k}"] += len(found)
                stats[depth][f"complete_questions_at_{k}"] += found == marks
    return {"mode": "offline_relative_order_only", "totals": totals, "depths": stats}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("dataset", type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.run, args.dataset), indent=2))
