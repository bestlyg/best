"""比较两次已复核的原生对话批次，定位同一上下文上的判分波动。"""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from paired_round_report import paired
from product_report import group_interval


CANDIDATE_FIELDS = {"advanced_archive_mode", "advanced_configuration", "concurrency",
                    "frozen_candidate_protocol_sha256"}
ARMS = ("memos-oss", "configured")


def load_checkpoint(directory):
    """将离线复核绑定原生回执，并重新核对有效分母。"""
    raw = (directory / "native.json").read_bytes()
    audit_raw = (directory / "verification.json").read_bytes()
    receipt, audit = json.loads(raw), json.loads(audit_raw)
    protocol, rows = receipt["protocol"], receipt["rows"]
    digest = sha256(raw).hexdigest()
    if (audit["receipt_sha256"] != digest or audit["formal"] is not False
            or protocol["formal"] is not False or protocol["archive_mode"] != "closed-development-histories-v1"):
        raise ValueError("Expected independently verified native dialogue development receipts")
    grades = paired(rows, *ARMS)
    for key in ("attempted", "valid", "invalid", "baseline_correct", "candidate_correct", "wins", "losses"):
        if audit[key] != grades[key]:
            raise ValueError("Dialogue verification does not match the graded rows")
    indexed = {(row["case"], row["index"]): row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError("Duplicate question in native dialogue receipt")
    descriptor = {"receipt_sha256": digest, "verification_sha256": sha256(audit_raw).hexdigest(),
                  "candidate_configuration_sha256": protocol["advanced_configuration"],
                  "attempted": len(rows), "valid": grades["valid"]}
    return protocol, indexed, descriptor


def compare(previous, current):
    """同题先核对原生对照上下文；只有四侧都有判分时才进入版本差值。"""
    old, before, old_id = load_checkpoint(previous)
    new, after, new_id = load_checkpoint(current)
    if ({key: value for key, value in old.items() if key not in CANDIDATE_FIELDS}
            != {key: value for key, value in new.items() if key not in CANDIDATE_FIELDS}):
        raise ValueError("Native dialogue protocols differ outside candidate configuration and concurrency")
    common = before.keys() & after.keys()
    if not common:
        raise ValueError("Native dialogue receipts do not share any questions")
    joint_by_history = defaultdict(Counter)
    deltas = {name: defaultdict(list) for name in (*ARMS, "relative_to_control")}
    by_arm = {name: {"same_context": Counter(), "changed_context": Counter()} for name in ARMS}
    for key in sorted(common):
        a, b = before[key], after[key]
        if (a["arm_order"] != b["arm_order"]
                or a["arms"][ARMS[0]]["context_sha256"] != b["arms"][ARMS[0]]["context_sha256"]):
            raise ValueError("Original dialogue arm order or competitor context has changed")
        complete = 0
        for name in ARMS:
            baseline, candidate = a["arms"][name], b["arms"][name]
            earlier, later = baseline.get("correct"), candidate.get("correct")
            if type(earlier) is not bool or type(later) is not bool:
                continue
            same = baseline["context_sha256"] == candidate["context_sha256"]
            bucket = by_arm[name]["same_context" if same else "changed_context"]
            bucket.update(pairs=1, previous_correct=earlier, current_correct=later,
                          wins=int(later and not earlier), losses=int(earlier and not later))
            if earlier != later:
                answer_changed = baseline["answer"] != candidate["answer"]
                bucket["changed_answer_grade_changes" if answer_changed else "same_answer_grade_changes"] += 1
            complete += 1
        if complete == len(ARMS):
            history = key[0]
            group = joint_by_history[history]
            group["pairs"] += 1
            shifts = {}
            for name in ARMS:
                earlier = a["arms"][name]["correct"]
                later = b["arms"][name]["correct"]
                group.update({f"previous_{name}_correct": earlier, f"current_{name}_correct": later,
                              f"{name}_wins": later and not earlier, f"{name}_losses": earlier and not later})
                shifts[name] = later - earlier
                deltas[name][history].append(shifts[name])
            deltas["relative_to_control"][history].append(shifts[ARMS[1]] - shifts[ARMS[0]])
    joint = Counter()
    for group in joint_by_history.values():
        joint.update(group)
    # 相对变化只描述两次运行的分差变化。竞品上下文相同，模型和裁判输出仍可能变化。
    joint_interval = {name: group_interval(values) for name, values in deltas.items()}
    return {"formal": False, "previous": old_id, "current": new_id, "overlapping_questions": len(common),
            "joint_histories": len(joint_by_history), "joint": joint, "joint_by_history": dict(joint_by_history),
            "joint_group_bootstrap_95": joint_interval, "by_arm": by_arm}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", required=True, type=Path, help="Earlier audited native dialogue directory")
    parser.add_argument("--current", required=True, type=Path, help="Later audited native dialogue directory")
    parser.add_argument("--output", required=True, type=Path, help="New JSON report")
    args = parser.parse_args()
    value = compare(args.previous, args.current)
    with args.output.open("x") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
