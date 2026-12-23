"""只在已完成的开发评估后审计官方来源标注覆盖，不参与记忆形成或召回。"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from statistics import median


def marked_longmem_messages(case, history):
    """按每次出现的实际消息定位标注。同一会话 ID 在一份历史中可能出现多次。"""
    messages = (m for session in case["haystack_sessions"] for m in session if m["content"])
    return {item[1] for item, msg in zip(history, messages, strict=True) if msg.get("has_answer") is True}


def count_messages(counts, history, marked, arm, budget, *, preserve_order, all_sources):
    """先重建实际交付顺序，再按原文位置核对标注。无法解析的标注不算作召回遗漏。"""
    from replay_omni_contexts import from_history

    context = from_history(arm, history, budget, preserve_order=preserve_order)
    if (len(context) != arm["context_chars"]
            or hashlib.sha256(context.encode()).hexdigest() != arm["context_sha256"]):
        raise ValueError("Delivered context differs from evidence ranges")
    if not marked:
        counts["questions_without_marked_messages"] += 1
        return
    sources = {row[1]: (i, row) for i, row in enumerate(history) if row[4]}
    unresolved = marked - sources.keys()
    if unresolved:
        counts.update(unresolved_questions=1, unresolved_messages=len(unresolved))
        if "correct" in arm:
            counts["incorrect_unresolved"] += int(not arm["correct"])
        return
    ranges = arm["evidence_ranges"]
    delivered = {ref for ref in marked if ranges.get(ref) == [[0, len(sources[ref][1][4])]]}
    full = len(delivered)
    missing = len(marked - ranges.keys())
    complete = full == len(marked)
    counts.update(annotated_questions=1, marked_messages=len(marked), full_messages=full,
                  partial_messages=len(marked) - full - missing, missing_messages=missing,
                  questions_with_full_messages=int(complete))
    if "correct" in arm:
        counts.update(incorrect_with_full_messages=int(not arm["correct"] and complete),
                      incorrect_incomplete_messages=int(not arm["correct"] and not complete))
    if all_sources is not None:
        counts["all_sessions_incomplete_messages"] += int(all_sources and not complete)
    # 标注仅用于交付后的独立统计。纯召回回执没有答题和判分，不能推算对错。
    if complete:
        sessions = defaultdict(list)
        for ref in arm["evidence"]:
            if ref in marked:
                ordinal, row = sources[ref]
                sessions[row[0]].append(ordinal)
        comparable = any(len(order) > 1 for order in sessions.values())
        reversed_pair = any(order != sorted(order) for order in sessions.values())
        counts.update(questions_with_same_session_pair=int(comparable),
                      questions_with_inversion=int(reversed_pair))
        if "correct" in arm:
            counts["incorrect_with_inversion"] += int(reversed_pair and not arm["correct"])
    return delivered


def session_dependence(cases, rows, names):
    """在共同有效题上核对非空可见会话的交叉出现。分组只用于复核，不改变答题面板。"""
    from product_report import group_interval

    histories = set()
    owners = defaultdict(set)
    marked = defaultdict(set)
    differences = {}
    for row in rows:
        arms = row["arms"]
        if not all(type(a.get("correct")) is bool for a in arms.values()):
            continue
        key = row["case"]
        case = cases[key]
        differences[key] = arms[names[1]]["correct"] - arms[names[0]]["correct"]
        order = []
        for ref, messages in zip(case["haystack_session_ids"], case["haystack_sessions"], strict=True):
            visible = [(m["role"], m["content"]) for m in messages if m["content"]]
            if not visible:
                continue
            token = hashlib.sha256(json.dumps(visible).encode()).digest()
            order.append(token)
            owners[token].add(key)
            if ref in case["answer_session_ids"]:
                marked[token].add(key)
        histories.add(tuple(order))

    def components(tokens):
        # 同一会话可以是甲题的标注证据、乙题的背景。先连通所有相关题，再按整组重抽。
        groups = {k: k for k in differences}
        for token in tokens:
            linked = {groups[k] for k in owners[token]}
            if len(linked) > 1:
                label = min(linked)
                groups = {k: label if v in linked else v for k, v in groups.items()}
        deltas = defaultdict(list)
        for key, group in groups.items():
            deltas[group].append(differences[key])
        return {"groups": len(deltas), "largest": max(map(len, deltas.values())),
                "group_bootstrap_95": group_interval(deltas)}

    shared = [owners[t] for t in marked if len(owners[t]) > 1]
    return {"distinct_histories": len(histories), "shared_marked_sessions": sum(len(s) > 1 for s in marked.values()),
            "marked_also_in_other_histories": len(shared), "affected_questions": len(set().union(*shared)),
            "marked_to_any": components(marked), "any_to_any": components(owners),
            "independence_verified": False}


def run(receipt_path: Path, dataset_path: Path, *, message_panels: Path | None = None, session_overlap=False):
    """使用版本一致的官方出处标注统计实际结果中的来源 ID 覆盖。"""
    receipt = json.loads(receipt_path.read_bytes())
    protocol = receipt["protocol"]
    if protocol["split"] != "dev":
        raise ValueError("Evidence diagnostics are limited to the development panel")
    raw = dataset_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != protocol["dataset"]:
        raise ValueError("Dataset fingerprint differs from the evaluated snapshot")
    source = json.loads(raw)
    kind = protocol["kind"]
    if session_overlap and (kind != "longmemeval-s" or message_panels is None):
        raise ValueError("Session overlap requires a verified LongMemEval-S panel")
    if kind == "locomo":
        expected = {(c["sample_id"], str(i)): set(q["evidence"])
                    for c in source for i, q in enumerate(c["qa"])
                    if q["category"] in (1, 2, 3, 4)}
    elif kind == "longmemeval-s":
        expected = {(c["question_id"], "0"): set(c["answer_session_ids"]) for c in source}
    else:
        raise ValueError("Unknown dialogue evaluation")
    if len(receipt["rows"]) != protocol["questions"]:
        raise ValueError("Complete evaluation required for evidence diagnostics")
    names = protocol["profiles"]
    identities = {(row["case"], str(row["index"])) for row in receipt["rows"]}
    if len(set(names)) != 2 or len(names) != 2 or len(identities) != len(receipt["rows"]) or not identities <= expected.keys():
        raise ValueError("Invalid dialogue pair identities")
    message_stats = defaultdict(Counter)
    if message_panels is not None:
        from paired_round_report import report

        from omni_dialogue import PRODUCT, cases

        report(receipt_path, *names, message_panels)
        by_id = {c["question_id" if kind == "longmemeval-s" else "sample_id"]: c for c in source}
    stats = defaultdict(Counter)
    rounds = defaultdict(Counter)
    latency = defaultdict(list)
    changed = 0
    valid = 0
    for row in receipt["rows"]:
        arms = row["arms"]
        if set(arms) != set(names):
            raise ValueError("Dialogue arms differ from the frozen profiles")
        if not all(type(arm.get("correct")) is bool for arm in arms.values()):
            continue
        valid += 1
        if protocol.get("planning"):
            for name, arm in arms.items():
                if not re.fullmatch("[0-9a-f]{64}", arm["context_sha256"]):
                    raise ValueError("Invalid context digest")
                if "recall_stages" in arm:
                    count = sum(stage == "resolved" for stage, _ in arm["recall_stages"])
                    if not 1 <= count <= protocol["planning"]["max_rounds"]:
                        raise ValueError("Invalid retrieval round count")
                    rounds[name][count] += 1
                    latency[name].append(arm["recall_ms"])
            changed += arms[names[0]]["context_sha256"] != arms[names[1]]["context_sha256"]
        gold = expected[(row["case"], str(row["index"]))]
        if message_panels is not None:
            case = by_id[row["case"]]
            _, history, _ = next(cases(kind, [case]))
            marked = marked_longmem_messages(case, history) if kind == "longmemeval-s" else gold
        for name, arm in arms.items():
            if name == "everos" or name == (protocol.get("published_replay") or {}).get("profile"):
                # 外部 API 不发布原始对话 ID，不能用空数组当作未覆盖。
                continue
            got = set(arm["evidence"])
            if kind == "longmemeval-s":
                got = {ref.rsplit(":", 2)[0] for ref in got}
            if message_panels is not None:
                count_messages(message_stats[name], history, marked, arm, protocol["budget"],
                               preserve_order=name == PRODUCT,
                               all_sources=(bool(gold) and gold <= got) if kind == "longmemeval-s" else None)
            if not gold:
                continue
            covered = got & gold
            group = stats[name]
            group["annotated_questions"] += 1
            group["any_evidence"] += bool(covered)
            group["all_evidence"] += gold <= got
            group["covered_refs"] += len(covered)
            group["annotated_refs"] += len(gold)
            group["correct_with_all_evidence"] += arm["correct"] and gold <= got
            group["incorrect_with_all_evidence"] += not arm["correct"] and gold <= got
            group["incorrect_missing_evidence"] += not arm["correct"] and not gold <= got
    if valid < 100:
        raise ValueError("At least 100 jointly valid questions required")
    result = {"kind": kind, "jointly_valid": valid, "coverage_unit": "message-id" if kind == "locomo" else "session-id",
              "receipt_sha256": hashlib.sha256(receipt_path.read_bytes()).hexdigest(),
              "arms": stats}
    if protocol.get("planning"):
        result["planning"] = {"rounds": rounds, "changed_context": changed, "same_context": valid - changed,
                              "median_recall_ms": {k: median(v) for k, v in latency.items()}}
    if message_panels is not None:
        result["message_coverage"] = message_stats
        if session_overlap:
            result["session_overlap"] = session_dependence(by_id, receipt["rows"], names)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--message-panels", type=Path, help="Verify delivered message ranges on a frozen dialogue development panel")
    parser.add_argument("--session-overlap", action="store_true", help="Group LongMemEval-S by shared sessions")
    args = parser.parse_args()
    report = json.dumps(run(args.receipt, args.dataset, message_panels=args.message_panels,
                            session_overlap=args.session_overlap), ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(report)
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
