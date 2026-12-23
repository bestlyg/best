"""汇总两臂均取得布尔判分的题目，保留双方都答错的有效配对。"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from math import comb
from pathlib import Path

from benchmark_order import check_arm_order


def ranges_covered(required, offered):
    """按来源线性扫描已合并、按原文排序的区间，不为长文逐字符建集合。"""
    for ref, spans in required.items():
        available = offered.get(ref, ())
        i = 0
        for start, end in spans:
            while i < len(available) and available[i][1] <= start:
                i += 1
            if i == len(available) or available[i][0] > start or available[i][1] < end:
                return False
    return True


def paired(rows, left: str, right: str):
    """在同一问题上比较有效判分并计算双侧精确 McNemar p 值。"""
    complete = [
        row for row in rows
        if all(type(row["arms"].get(name, {}).get("correct")) is bool for name in (left, right))
    ]
    counts = Counter((row["arms"][left]["correct"], row["arms"][right]["correct"]) for row in complete)
    wins = counts[False, True]
    losses = counts[True, False]
    discordant = wins + losses
    p = min(1.0, 2 * sum(comb(discordant, k) for k in range(min(wins, losses) + 1)) / (2 ** discordant))
    stats = {
        "attempted": len(rows), "valid": len(complete),
        "baseline_correct": counts[True, False] + counts[True, True],
        "candidate_correct": counts[False, True] + counts[True, True],
        "wins": wins, "losses": losses, "mcnemar_p": p,
        "invalid": len(rows) - len(complete),
    }
    pairs = [(r["arms"][left], r["arms"][right]) for r in complete]
    if pairs and all(a.get("context_sha256") and b.get("context_sha256") for a, b in pairs):
        same = [(a, b) for a, b in pairs if a["context_sha256"] == b["context_sha256"]]
        evidence = {
            "changed_contexts": len(pairs) - len(same),
            "same_context_grade_differences": sum(a["correct"] != b["correct"] for a, b in same),
        }
        if all("evidence_ranges" in a and "evidence_ranges" in b for a, b in pairs):
            # 映射比较忽略来源排序。纯重排可能改变模型输入，但没有带入新的原文区间。
            changes = {}
            for a, b in pairs:
                before, after = a["evidence_ranges"], b["evidence_ranges"]
                if before == after:
                    kind = "unchanged"
                elif ranges_covered(before, after):
                    kind = "added"
                elif ranges_covered(after, before):
                    kind = "removed"
                else:
                    kind = "mixed"
                group = changes.setdefault(kind, Counter())
                group.update(pairs=1, wins=int(b["correct"] and not a["correct"]),
                             losses=int(a["correct"] and not b["correct"]))
            evidence["changed_ranges"] = len(pairs) - changes.get("unchanged", {}).get("pairs", 0)
            evidence["range_changes"] = changes
        stats["evidence"] = evidence
    return stats


def audited_dialogue(doc, receipt_sha, audit_path, valid):
    """绑定原生复核。按历史重抽共同有效题，另用所有已知的单侧判分约束缺失结果。"""
    from product_report import group_interval, timings

    raw = audit_path.read_bytes()
    audit = json.loads(raw)
    protocol, rows = doc["protocol"], doc["rows"]
    left, right = protocol["profiles"]
    if (len(rows) != protocol["questions"] or valid < 100 or "screening" in protocol
            or audit["receipt_sha256"] != receipt_sha or audit["valid"] != valid):
        raise ValueError("Expected an audited, complete dialogue panel with at least 100 valid pairs")
    configured = protocol.get("evaluation", {}).get("track") == "configured"
    digest_only = 0
    if configured:
        from configured_candidate import assembly_stats

        assembly = assembly_stats(doc)
        if audit["candidate_assembly_sha256"] != assembly["candidate_assembly_sha256"]:
            raise ValueError("Audit and report disagree about the configured assembly")
        arms = [row["arms"][right] for row in rows]
        digest_only = sum(
            not {"source_delivery", "candidate_delivery"} & arm.keys() and arm.get("error_stage") != "recall"
            for arm in arms
        )
        if digest_only != audit["digest_only_contexts"]:
            raise ValueError("Audit and report disagree about replayable contexts")
    deltas = defaultdict(list)
    correct, missing = Counter(), Counter()
    contexts = grades = 0
    for row in rows:
        for name in (left, right):
            arm = row["arms"][name]
            if "error" in arm:
                if "correct" in arm:
                    raise ValueError("A failed dialogue cannot also have a grade")
                missing[name] += 1
            elif type(arm["correct"]) is bool:
                grades += 1
                correct[name] += arm["correct"]
            else:
                raise ValueError("Expected a boolean dialogue grade")
            contexts += arm.get("error_stage") != "recall"
        a, b = (row["arms"][name] for name in (left, right))
        if "error" not in a and "error" not in b:
            deltas[row["case"]].append(b["correct"] - a["correct"])
    if grades != audit["verified_grades"] or contexts - digest_only != audit["verified_contexts"]:
        raise ValueError("Incomplete native dialogue verification")
    lines = ["", "## 原生复核与不确定性", "",
             f"复核文件 SHA-256 为 `{hashlib.sha256(raw).hexdigest()}`。"
             f"已核对 {contexts - digest_only} 次上下文和 {grades} 个判分。"
             f"运行提交为 `{protocol['engine_commit']}`。",
             "", "| 方法 | 缺判分 | 召回 p50 / p95（毫秒） | 答题 / 判分请求 |",
             "| --- | ---: | ---: | ---: |"]
    for name in (left, right):
        attempts = [pair[name] for row in rows for pair in (*row.get("previous_attempts", ()), row["arms"])]
        latency = timings([row["arms"][name]["recall_ms"] for row in rows
                           if row["arms"][name].get("recall_ms") is not None])
        elapsed = f"{latency['p50']:.2f} / {latency['p95']:.2f}" if latency else "无在线计时"
        # 早期回执只存最终交换摘要，无法由成功条数推算真实请求及重试数。
        calls = []
        for stage, skipped in (("answer", {"recall"}), ("judge", {"recall", "answer"})):
            counts = [a.get(stage + "_calls") for a in attempts if a.get("error_stage") not in skipped]
            calls.append("未知" if None in counts else str(sum(counts)))
        lines.append(f"| {name} | {missing[name]} | {elapsed} | {' / '.join(calls)} |")
    lines.extend(["", "请求数含已记录的重试与补跑。召回耗时只统计每题最后一次记录。"])
    if configured:
        actual = assembly["candidate_assembly"]
        launch = protocol["evaluation"]["config"]["candidate"]
        attempts = [pair[right] for row in rows for pair in (*row.get("previous_attempts", ()), row["arms"])]
        formation = sum(attempt["formation_calls"] for attempt in attempts)
        recall = sum(attempt["recall_calls"] for attempt in attempts)
        processors = ", ".join(actual["eager_processors"]) or "无"
        lines.extend([
            "",
            f"候选入口 `{launch['factory'] or launch['preset'] or 'BestMemory(config_file=...)'}`。"
            f"实际装配指纹为 `{assembly['candidate_assembly_sha256']}`，"
            f"存储 `{actual['storage']}`，召回 `{actual['recall']}`，即时处理器 {processors}。",
            f"候选形成和召回分别发起 {formation} 次和 {recall} 次宿主模型请求，含已记录的补跑。",
        ])
        if digest_only:
            lines.append(f"候选另有 {digest_only} 次交付只保留摘要，可复核已取得的原生判分。")
    interval = group_interval(deltas)
    if interval:
        lines.append(f"按 {len(deltas)} 份完整历史有放回重抽 10,000 次，共同有效题的准确率差 "
                     f"95% 区间为 [{interval[0]*100:+.2f}, {interval[1]*100:+.2f}] 个百分点。")
    else:
        lines.append("只有一份历史，无法估计跨历史区间。")
    if missing:
        difference = correct[right] - correct[left]
        low, high = difference - missing[left], difference + missing[right]
        lines.append(f"保留所有已知判分，只让缺失项分别取错或对。按全部 {len(rows)} 题计算，"
                     f"候选减对照的准确率差可能落在 [{100*low/len(rows):+.2f}, {100*high/len(rows):+.2f}] "
                     "个百分点内。此范围仅描述缺失的影响，不能作为置信区间或全量成绩。")
    return lines


def report(receipt: Path, left: str, right: str, panels: Path | None = None, *, omni_audit: Path | None = None):
    """输出可核验的分母、差异和原回执指纹。"""
    raw = receipt.read_bytes()
    doc = json.loads(raw)
    rows = doc["rows"]
    keys = {(row["case"], row["index"]) for row in rows}
    if len(keys) != len(rows):
        raise ValueError("Repeated question in receipt")
    stats = paired(rows, left, right)
    valid = stats["valid"]
    if left == right:
        raise ValueError("Comparison requires distinct arms")
    if omni_audit and not panels:
        raise ValueError("Dialogue verification requires the frozen panel")
    status = "未核验冻结面板，仅供诊断"
    if panels is not None:
        protocol = doc["protocol"]
        data = panels.read_bytes()
        if hashlib.sha256(data).hexdigest() != protocol["panel"] or protocol["profiles"] != [left, right]:
            raise ValueError("Panel or arms differ from the frozen run")
        panel = json.loads(data)
        splits = panel["panels"]
        if protocol["split"] == "full":
            if (set(splits) != {"full"} or panel["count"] != protocol["questions"]
                    or panel["kind"] != protocol["kind"] or panel["seed"] != protocol["seed"]):
                raise ValueError("Full panel metadata differs from the run")
        elif {r[0] for r in splits["dev"]} & {r[0] for r in splits["holdout"]}:
            raise ValueError("Development and holdout histories overlap")
        expected = splits[protocol["split"]]
        if (len(expected) != protocol["questions"] or len(expected) != len(set(map(tuple, expected)))
                or not keys <= set(map(tuple, expected)) or protocol["dataset"] != panel["dataset_sha256"]):
            raise ValueError("Question set or dataset differs from the frozen run")
        if protocol.get("arm_order") is not None:
            check_arm_order(protocol["arm_order"], rows, expected, protocol["seed"], [left, right])
        status = f"{protocol['split']} 面板已尝试 {len(keys)}/{len(expected)} 题"
        if len(keys) != len(expected) or valid < 100:
            status += "，未达到完整配对轮次要求"
        elif protocol["split"] == "full":
            status += "，全量复测，题集含已用样本"
            if valid < len(expected):
                status += "，部分问题缺少有效判分，仅报告共同有效子集"
        elif protocol["split"] == "dev":
            status += "，仅用于开发选型"
        elif protocol["kind"] == "longmemeval-s":
            isolation = panel.get("evidence_isolation", {})
            if isolation.get("fingerprint") == "nonempty-role-content-v1":
                status += "，面板按可见对话的证据会话隔离，允许共享背景"
            else:
                status += "，仅确认问题历史标识隔离，未确认可见证据隔离"
        else:
            status += "，留出验证"
    histories = Counter(row["case"] for row in rows if all(
        type(row["arms"].get(name, {}).get("correct")) is bool for name in (left, right)
    ))
    first = Counter(row["arm_order"][0] if "arm_order" in row else next(iter(row["arms"])) for row in rows)
    lines = [
        f"# 配对评估：{receipt.stem}", "",
        f"- 原始回执 SHA256: `{hashlib.sha256(raw).hexdigest()}`",
        f"- {status}。计划与环境见回执 protocol。",
        f"- 共同有效题来自 {len(histories)} 个历史标识，单个历史最多贡献 {max(histories.values(), default=0)} 题。",
        f"- 已尝试 {stats['attempted']} 道，共同有效 {valid} 道，无效 {stats['invalid']} 道。",
        f"- 全部尝试中，回执记录 {left} 先执行 {first[left]} 次，{right} 先执行 {first[right]} 次。",
        "",
        f"| 题类 | 共同有效 | {left} | {right} | 候选独胜/独负 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    if valid:
        lines.append(f"| 全部 | {valid} | {stats['baseline_correct']}/{valid} "
                     f"({stats['baseline_correct']/valid:.2%}) | {stats['candidate_correct']}/{valid} "
                     f"({stats['candidate_correct']/valid:.2%}) | {stats['wins']}/{stats['losses']} |")
        for category in sorted({str(row.get("category")) for row in rows}):
            group = paired([row for row in rows if str(row.get("category")) == category], left, right)
            n = group["valid"]
            lines.append(f"| {category} | {n} | {group['baseline_correct']}/{n} | "
                         f"{group['candidate_correct']}/{n} | {group['wins']}/{group['losses']} |")
        diff = (stats["candidate_correct"] - stats["baseline_correct"]) / valid * 100
        lines.extend(["", f"配对差值为 {diff:+.2f} 个百分点。双侧精确 McNemar p = {stats['mcnemar_p']:.4f}。"])
    if evidence := stats.get("evidence"):
        lines.append(f"两臂有 {evidence['changed_contexts']} 题的上下文不同。相同上下文中，"
                     f"有 {evidence['same_context_grade_differences']} 题的判分不同。")
        if "changed_ranges" in evidence:
            lines.append(f"忽略来源顺序，有 {evidence['changed_ranges']} 题的交付区间不同。")
            labels = {"unchanged": "不变", "added": "只增加", "removed": "只删减", "mixed": "同时增删"}
            lines.extend(["", "| 交付原文变化 | 配对 | 候选独胜 / 独负 |", "| --- | ---: | ---: |"])
            for key, label in labels.items():
                if group := evidence["range_changes"].get(key):
                    lines.append(f"| {label} | {group['pairs']} | {group['wins']} / {group['losses']} |")
            lines.extend(["", "按交付结果分组，仅用于诊断，不能据此推断因果关系。"])
    if len(histories) < valid:
        lines.append("同一历史下的问题可能相关。逐题 p 值仅作描述，不能据此断言跨历史显著领先。")
    if omni_audit:
        lines.extend(audited_dialogue(doc, hashlib.sha256(raw).hexdigest(), omni_audit, valid))
    lines.extend(["", "报告只覆盖本次配对环境，公开排名须另行验证。", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--panels", type=Path, help="Frozen dialogue panel used by the runner")
    parser.add_argument("--omni-audit", type=Path, help="Completed replay_omni_contexts.py audit")
    args = parser.parse_args()
    value = report(args.receipt, args.baseline, args.candidate, args.panels, omni_audit=args.omni_audit)
    if args.output:
        args.output.write_text(value)
    else:
        print(value)


if __name__ == "__main__":
    main()
