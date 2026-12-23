"""比较同一连续公开开发序列上独立运行并复判的两个 ALFWorld 装配。"""

import argparse
from hashlib import sha256
import json
from itertools import takewhile
from os.path import relpath
from pathlib import Path
from urllib.parse import quote

from auxiliary_models import auxiliary_receipt_summary
from benchmark_online import messages_digest, read_checkpoint
from official_alfworld import answer_generation_report
from paired_round_report import paired
from product_baseline import fingerprint
from product_report import recall_timings, timings
from replay_alfworld import summarize_candidate_memory


def load_run(receipt_path, audit_path):
    """独立复判须绑定同一原件，逐局验证顺序和两臂的原生判分。"""
    raw = receipt_path.read_bytes()
    receipt = read_checkpoint(raw)
    audit_raw = audit_path.read_bytes()
    audit = json.loads(audit_raw)
    protocol = receipt["protocol"]
    rows = receipt["rows"]
    screening = protocol["screening"]
    evaluation = protocol["evaluation"]
    if (protocol["mode"] != "online" or screening["formal"] or screening["initial_state"] != "empty"
            or screening["method"] != "continuous-prefix" or evaluation["track"] != "development"
            or protocol.get("baseline_auxiliary_roles") != ["embedding"]
            or evaluation["config_sha256"] != fingerprint(evaluation["config"])):
        raise ValueError("Comparison requires independent continuous development runs from empty memory")
    native = [{
        "index": row["index"],
        "arms": {name: {
            "correct": arm["correct"],
            "steps": arm["steps"],
            "actions": sum(message["role"] == "assistant" for message in arm["history"]),
        } for name, arm in row["arms"].items()},
    } for row in rows]
    count = len(rows)
    if (not count or audit["receipt_sha256"] != sha256(raw).hexdigest()
            or audit["valid"] != count or audit["attempted"] != count or audit["rows"] != native
            or audit["planned"] != len(protocol["panel"]) or audit["screening"] != screening["tier"]
            or audit["excluded_pending"] != (receipt["pending"] is not None)):
        raise ValueError("Native audit does not cover the supplied committed receipt")
    return protocol, rows, audit, sha256(audit_raw).hexdigest()


def shared_contract(protocol):
    """候选装配与派生摘要可不同，其余运行协议须相等。"""
    common = {key: value for key, value in protocol.items()
              if key not in ("evaluation", "candidate_assembly", "screening")}
    common["screening"] = {key: value for key, value in protocol["screening"].items() if key != "control_sha256"}
    evaluation = {key: value for key, value in protocol["evaluation"].items()
                  if key not in ("config", "config_sha256", "candidate_freeze_sha256")}
    evaluation["config"] = {key: value for key, value in protocol["evaluation"]["config"].items()
                            if key not in ("profile", "candidate", "preset_sdk_sha256", "factory_sha256", "sdk")}
    common["evaluation"] = evaluation
    return common


def compare(advanced_path, advanced_audit, candidate_path, candidate_audit, *, auxiliary_manifest):
    """只在共同原生复判前缀内统计差值、形成与在线耗时。"""
    advanced = load_run(advanced_path, advanced_audit)
    candidate = load_run(candidate_path, candidate_audit)
    before, after = (shared_contract(run[0]) for run in (advanced, candidate))
    if before != after:
        differences = sorted(key for key in before.keys() | after.keys() if before.get(key) != after.get(key))
        raise ValueError(f"ALFWorld comparison protocols differ: {', '.join(differences)}")
    if advanced[2]["replay_sha256"] != candidate[2]["replay_sha256"]:
        raise ValueError("ALFWorld native replay implementations differ")
    planned = len(before["panel"])
    baseline = before["baseline"]
    comparisons = []
    for left, right in zip(advanced[1], candidate[1]):
        arms = {
            "advanced": left["arms"]["best_memory"],
            "native_with_advanced": left["arms"][baseline],
            "candidate": right["arms"]["best_memory"],
            "native_with_candidate": right["arms"][baseline],
        }
        # 先核对未注入记忆的原生初始消息，再用实际请求摘要区分同输入的运行波动。
        initial = {messages_digest(list(takewhile(lambda row: row["role"] != "assistant", arm["history"])))
                   for arm in arms.values()}
        if len(initial) != 1:
            raise ValueError(f"ALFWorld initial messages differ for task {left['index']}")
        comparisons.append({"index": left["index"], "initial_messages_sha256": initial.pop(), "arms": {
            name: {"correct": arm["correct"], "steps": arm["steps"], "context_sha256": arm["initial_messages_sha"]}
            for name, arm in arms.items()
        }})

    report = {
        "scope": "continuous-development-prefix",
        "commit": before["evaluation"]["commit"],
        "baseline": baseline,
        "planned": planned,
        "common_verified": len(comparisons),
        "runs": {},
        "comparisons": {},
        "rows": comparisons,
    }
    for name, (protocol, rows, audit, audit_sha256) in (("advanced", advanced), ("candidate", candidate)):
        prefix = rows[:len(comparisons)]
        spec, auxiliary = auxiliary_receipt_summary(
            auxiliary_manifest, {"protocol": protocol, "rows": prefix}, "best_memory",
        )
        control_embeddings = [
            call for row in prefix for call in (
                *row["arms"][baseline]["auxiliary_audit"], *row["baseline_formation_auxiliary_audit"],
            )
        ]
        if spec.verified_roles(control_embeddings) != ({"embedding"} if control_embeddings else set()):
            raise ValueError("Native streamICL must use the shared embedding service")
        report["runs"][name] = {
            "verified": len(rows),
            "receipt_sha256": audit["receipt_sha256"],
            "audit_sha256": audit_sha256,
            "assembly_sha256": fingerprint(protocol["candidate_assembly"]),
            "configuration": protocol["evaluation"]["config"],
            "config_sha256": protocol["evaluation"]["config_sha256"],
            "memory": summarize_candidate_memory(prefix, protocol["candidate_assembly"]),
            "recall_ms": recall_timings("alfworld", {"rows": prefix}, "best_memory", candidate=False),
            "formation_update_ms": timings([row["update_ms"] for row in prefix if "update_ms" in row]),
            "native_generation": answer_generation_report(prefix, protocol["parameters"]),
            "auxiliary": auxiliary,
            "native_shared_embedding": {
                "requests": len(control_embeddings),
                "indexed": sum(call.get("indexed", 0) for call in control_embeddings),
                "retrieved": sum(call.get("retrieved", 0) for call in control_embeddings),
            },
        }
    for left, right in (
        ("advanced", "candidate"),
        ("native_with_advanced", "advanced"),
        ("native_with_candidate", "candidate"),
        ("native_with_advanced", "native_with_candidate"),
    ):
        scores = paired(comparisons, left, right)
        # 连续局共享历史。报告描述性胜平负，不把每一局当独立样本做显著性检验。
        scores.pop("mcnemar_p")
        scores["ties"] = scores["valid"] - scores["wins"] - scores["losses"]
        scores["delta_percentage_points"] = (scores["wins"] - scores["losses"]) * 100 / scores["valid"]
        report["comparisons"][f"{right}_vs_{left}"] = scores
    return report


def write_report(path, output, report, advanced, candidate):
    """在同一运行目录提供比分、实际交付、时延和可点击的原件入口。"""
    lines = [
        "# ALFWorld 连续开发复验",
        "",
        f"SDK 提交 `{report['commit'][:12]}`。计划 {report['planned']} 局，四方共同原生复判 "
        f"{report['common_verified']} 局。同期原生对照为 `{report['baseline']}`。",
        "",
        "| 对照 | 对照成功 | 候选成功 | 候选减对照 | 胜／平／负 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    labels = {
        "candidate_vs_advanced": "候选装配 vs Advanced",
        "advanced_vs_native_with_advanced": "Advanced vs 同期原生竞品",
        "candidate_vs_native_with_candidate": "候选装配 vs 同期原生竞品",
        "native_with_candidate_vs_native_with_advanced": "两次原生竞品复跑",
    }
    for name, scores in report["comparisons"].items():
        n = scores["valid"]
        lines.append(f"| {labels[name]} | {scores['baseline_correct']}/{n} | {scores['candidate_correct']}/{n} "
                     f"| {scores['delta_percentage_points']:+.2f} 个百分点 "
                     f"| {scores['wins']}／{scores['ties']}／{scores['losses']} |")
    lines.extend(["", "以下耗时均为毫秒。生成客户端使用非流式响应，首 Token 无测量值。", "",
                  "| 装配 | 发布记录（处理器） | 入模局数（证据层） | 在线召回 P50／P95／P99 | 局后更新 P95 |",
                  "| --- | ---: | ---: | ---: | ---: |"])
    for name, label in (("advanced", "Advanced"), ("candidate", "候选")):
        run = report["runs"][name]
        memory = run["memory"]
        formed = "、".join(f"{key} {activity['records']}" for key, activity in memory["processor_activity"].items())
        delivered = "、".join(f"{layer} {n}" for layer, n in memory["episodes_delivering_each_layer"].items())
        timings_by_stage = run["recall_ms"]
        recall = "／".join(f"{timings_by_stage[key]:.2f}" for key in ("p50", "p95", "p99")) if timings_by_stage else "—"
        formation = run["formation_update_ms"]
        update_p95 = f"{formation['p95']:.2f}" if formation else "—"
        lines.append(f"| {label} | {formed or '—'} | {delivered or '—'} | {recall} | {update_p95} |")
    links = [("汇总、配置和实际收件", output), ("Advanced 原始回执", advanced[0]), ("Advanced 原生复判", advanced[1]),
             ("候选原始回执", candidate[0]), ("候选原生复判", candidate[1])]
    lines.extend(["", " · ".join(f"[{label}]({quote(relpath(source, path.parent))})" for label, source in links)])
    with path.open("x", encoding="utf-8") as report_file:
        report_file.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--advanced", nargs=2, required=True, type=Path, metavar=("RECEIPT", "AUDIT"))
    parser.add_argument("--candidate", nargs=2, required=True, type=Path, metavar=("RECEIPT", "AUDIT"))
    parser.add_argument("--auxiliary-manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", type=Path, help="Write a linked Chinese Markdown report")
    args = parser.parse_args()
    report = compare(*args.advanced, *args.candidate, auxiliary_manifest=args.auxiliary_manifest)
    with args.output.open("x") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    if args.report:
        write_report(args.report, args.output, report, args.advanced, args.candidate)


if __name__ == "__main__":
    main()
