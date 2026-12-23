"""对已完整归档的开发历史执行原生双臂重答，后续可合并到同一冻结批次。"""

import argparse
import asyncio
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import takewhile
import json
import os
from pathlib import Path
import platform

from answer_dialogue_limit import audit, run
from answer_dialogue_memos import (
    MEMOS, add_answer_jobs, comparison_plan, frozen_inputs, prefetch_protocol, verify_prefetch_protocol,
)
from benchmark_order import candidate_first_questions
from compare_committed_dialogue import CANDIDATE_FIELDS, load_checkpoint
from configured_candidate import CONFIGURED
from evaluation_display import arm_names
from generation_gate import GenerationGate
from local_evaluation import write_json
from omni_dialogue import load_omni
from paired_round_report import paired
from product_baseline import fingerprint
from project_sota import shared_environment
from replay_dialogue_composition import frozen_rows
from replay_omni_contexts import verified_candidate_dialogue_context


# 首波于调度器升级前运行，旧入口只在并发参数的解析上有差异。
FIRST_WAVE_DRIVER = "013e85b36816735b31392e1a8cc729f8014772db87be071c975b48c238a7fbfb"


async def prepare(args, gate):
    """比对完整题单和竞品回执，并从已完成的连续历史复原原文。"""
    source_raw = args.source.read_bytes()
    source = json.loads(source_raw)
    memos_raw = args.prefetched_retrieval.read_bytes()
    memos = json.loads(memos_raw)
    frozen, histories, protocol, spec, _, host = await frozen_inputs(args, prefetch=True)
    if (fingerprint(source["protocol"]) != protocol["frozen_candidate_protocol_sha256"]
            or memos["worker"]["environment"]["host"] != host
            or not shared_environment(host, protocol["model"])):
        raise ValueError("Committed scoring requires the frozen SDK contract and native worker host")
    protocol["generation_gate_sha256"] = gate.identity
    verify_prefetch_protocol(memos["protocol"], prefetch_protocol(protocol), reuse=True)
    lookup = {(row["case"], row["index"]): row for row in memos["rows"]}
    if len(lookup) != len(memos["rows"]) or list(lookup) != list(frozen):
        raise ValueError("MemOS archive order differs from the full frozen question list")

    # 候选归档继续增长，合并已评分的历史时按稳定装配、完整题序和每条原文的指纹复核。
    protocol.pop("source_sha256")
    protocol.update(archive_mode="closed-development-histories-v1",
                    memos_receipt_sha256=sha256(memos_raw).hexdigest(),
                    frozen_order_sha256=fingerprint(list(frozen)))
    rows = frozen_rows(source, len(source["rows"]), allow_parallel=True)
    ready = {(row["case"], row["index"]): row for row in rows}
    planned_per_case = Counter(case for case, _ in frozen)
    written_per_case = Counter(case for case, _ in ready)
    completed = list(takewhile(lambda case: written_per_case[case] == planned_per_case[case], planned_per_case))
    start = args.skip_histories
    end = len(completed) if args.histories is None else start + args.histories
    if not 0 <= start < end <= len(completed):
        raise ValueError("Requested history range exceeds the committed prefix")
    completed = completed[start:end]
    selected = set(completed)
    approved = {}
    for key in frozen:
        if key[0] not in selected:
            continue
        row = ready[key]
        context = verified_candidate_dialogue_context(args.source, row, spec, protocol["budget"])
        approved[key] = frozen[key][0], context
    partial = {**memos, "histories": {case: memos["histories"][case] for case in completed},
               "rows": [lookup[key] for key in approved]}
    aligned, excluded = comparison_plan(partial, memos["protocol"], approved,
                                        {case: histories[case] for case in completed}, spec)
    first = candidate_first_questions(list(frozen), protocol["seed"])
    ordered = []
    for key, question, contexts, pools in aligned:
        arms = (CONFIGURED, MEMOS) if key in first else (MEMOS, CONFIGURED)
        ordered.append((key, question, {name: contexts[name] for name in arms}, pools))
    plan = {
        "formal": False, "scope": "complete histories in the frozen public development panel",
        "candidate_archive_sha256": sha256(source_raw).hexdigest(), "candidate_rows_at_snapshot": len(ready),
        "memos_archive_sha256": sha256(memos_raw).hexdigest(), "scoring_protocol": protocol,
        "total_planned": len(frozen), "wave_planned": len(approved), "ready": len(ordered),
        "excluded": excluded, "histories": completed,
    }
    return plan, ordered, host, source["protocol"]["evaluation"]


def unchanged_answers(directory, ordered, protocol):
    """只选择同一评分协议、同一题且入模正文相同的已判分单臂。"""
    prior, indexed, source = load_checkpoint(directory)
    endpoint = protocol["expected_endpoint_sha256"]
    # 入口源码可能因归档和调度变化而更新。复用时重新验证原生请求及裁判结果。
    execution_fields = CANDIDATE_FIELDS | {"driver_sha256"}
    if (not protocol["shared_gateway"] or prior.get("endpoint_sha256") != endpoint
            or fingerprint({k: v for k, v in prior.items() if k not in execution_fields
                            and k not in {"endpoint_sha256", "unchanged_answer_reuse"}})
            != fingerprint({k: v for k, v in protocol.items() if k not in execution_fields})):
        raise ValueError("Unchanged answer reuse requires the same native scoring protocol and gateway")
    reused = {}
    counts = dict.fromkeys((MEMOS, CONFIGURED), 0)
    for key, _, contexts, pools in ordered:
        row = indexed.get(key)
        if row is None:
            continue
        if row["arm_order"] != list(contexts):
            raise ValueError("Unchanged answer reuse requires the same arm order")
        for name in contexts:
            arm = row["arms"][name]
            if (type(arm.get("correct")) is bool and "error" not in arm
                    and arm["context_sha256"] == pools[name]["context_sha256"]):
                # 当前回执重新标记复用，原回执中此前的标记由原摘要承担。
                reused.setdefault(key, {})[name] = {k: v for k, v in arm.items() if k != "reused_answer"}
                counts[name] += 1
    return reused, {"source": {**source, "driver_sha256": prior["driver_sha256"]}, "reused_by_arm": counts,
                    "fully_reused": sum(len(arms) == len(counts) for arms in reused.values())}


async def audit_checkpoints(args, output, ordered, protocol, official):
    """固定在途回执的原字节，复用原生复核逻辑拼接已经落盘的配对。"""
    planned = {key for key, *_ in ordered}
    selected = set()
    snapshots = []
    for index, checkpoint in enumerate(args.resume_native_from, 1):
        raw = checkpoint.read_bytes()
        rows = json.loads(raw)["rows"]
        keys = {(row["case"], row["index"]) for row in rows}
        if not keys or len(keys) != len(rows) or selected & keys or not keys <= planned:
            raise ValueError("Empty, overlapping or out-of-scope dialogue checkpoint")
        selected.update(keys)
        snapshot = args.output / f"checkpoint-{index:02d}.json"
        snapshot.write_bytes(raw)
        snapshots.append(snapshot)
    subset = [entry for entry in ordered if entry[0] in selected]
    endpoint = json.loads(args.source.read_bytes())["protocol"]["base_url"]
    if fingerprint(endpoint) != protocol["expected_endpoint_sha256"]:
        raise ValueError("Checkpoint archive uses a different model endpoint")
    await run(output, subset, protocol, official, endpoint, resume_from=snapshots,
              checkpoint_drivers=(FIRST_WAVE_DRIVER,), resume_only=True)
    return subset


async def main(args):
    gate = GenerationGate(args.generation_gate)
    plan, ordered, host, evaluation = await prepare(args, gate)
    protocol = plan["scoring_protocol"]
    reused = {}
    if args.reuse_unchanged_from:
        reused, selection = unchanged_answers(args.reuse_unchanged_from, ordered, protocol)
        protocol["unchanged_answer_reuse"] = selection
    _, candidate_name = arm_names((MEMOS, CONFIGURED), evaluation["config"])
    contexts = [{"unit": list(key), "arms": pools} for key, _, _, pools in ordered]
    if args.audit_only:
        saved = json.loads((args.output / "plan.json").read_bytes())
        for key in plan.keys() - {"candidate_archive_sha256", "candidate_rows_at_snapshot"}:
            if plan[key] != saved[key]:
                raise ValueError(f"Committed scoring plan changed: {key}")
        if contexts != json.loads((args.output / "checked-contexts.json").read_bytes()):
            raise ValueError("Committed scoring contexts changed")
    else:
        args.output.mkdir(mode=0o700)
        write_json(args.output / "plan.json", plan)
        write_json(args.output / "checked-contexts.json", contexts)
        panel_name = {"locomo": "LoCoMo", "longmemeval-s": "LongMemEval-S"}[protocol["kind"]]
        summary = (f"# {panel_name} 原生开发配对\n\n"
                   f"已归档 {plan['wave_planned']}/{plan['total_planned']} 道冻结题，"
                   f"来自 {len(plan['histories'])} 份完整历史。两臂上下文已核验 {plan['ready']} 对。\n\n"
                   f"候选为 {candidate_name}，候选提交 `{evaluation['commit']}`，"
                   f"配置指纹 `{evaluation['config_sha256']}`。\n\n")
        if freeze := evaluation.get("candidate_freeze_sha256"):
            summary += f"统一候选冻结指纹 `{freeze}`。\n\n"
        (args.output / "report.md").write_text(summary + "[阶段计划](plan.json) · [上下文摘要](checked-contexts.json)\n",
                                               encoding="utf-8")
    if args.prepare_only:
        print(json.dumps(plan, ensure_ascii=False))
        return 0
    if not ordered:
        raise ValueError("No verified shared-model contexts to score")

    target = args.output / "native.json"
    official = load_omni(args.omni)
    if args.audit_checkpoints:
        ordered = await audit_checkpoints(args, target, ordered, protocol, official)
    elif not args.audit_only:
        all_reusable = protocol.get("unchanged_answer_reuse", {}).get("fully_reused") == len(ordered)
        endpoint = (json.loads(args.source.read_bytes())["protocol"]["base_url"]
                    if all_reusable else os.environ["MODEL_ENDPOINT"])
        if (fingerprint(endpoint) != protocol["expected_endpoint_sha256"] or host != platform.node()
                or not (gate.directory / "limit").is_file()):
            raise ValueError("Committed scoring requires the same host, gateway and initialized gate")
        gate.metrics = args.output / "generation.jsonl"
        await run(target, ordered, protocol, official, endpoint, generation_gate=gate,
                  resume_from=args.resume_native_from, checkpoint_drivers=(FIRST_WAVE_DRIVER,),
                  reused=reused)
    proof = await audit(target, ordered, protocol, official, profiles=(MEMOS, CONFIGURED),
                        endpoint_sha256=protocol["expected_endpoint_sha256"], reused=reused)
    report = {"planned": plan["wave_planned"], "retrieval_excluded": plan["excluded"], **proof}
    if args.audit_only:
        if report != json.loads((args.output / "verification.json").read_bytes()):
            raise ValueError("Committed scoring verification differs from the archived report")
    else:
        by_history = ""
        if args.audit_checkpoints:
            rows_by_history = defaultdict(list)
            for row in json.loads(target.read_bytes())["rows"]:
                rows_by_history[row["case"]].append(row)
            report["by_history"] = {case: paired(rows, MEMOS, CONFIGURED)
                                    for case, rows in rows_by_history.items()}
            by_history = f"\n\n| 历史 | 共同有效 / 已答 | {candidate_name} | 原生 MemOS OSS | 差值（百分点） |\n"
            by_history += "| --- | ---: | ---: | ---: | ---: |\n"
            for case, row in report["by_history"].items():
                valid = row["valid"]
                advanced, memos = row["candidate_correct"], row["baseline_correct"]
                values = (f"{advanced}/{valid} | {memos}/{valid} | {(advanced-memos)/valid*100:+.2f}"
                          if valid else "— | — | —")
                by_history += f"| {case} | {valid}/{row['attempted']} | {values} |\n"
        write_json(args.output / "verification.json", report)
        valid = report["valid"]
        if args.audit_checkpoints:
            scores = f"核验 {report['attempted']}/{plan['wave_planned']} 道已落盘题，共同有效 {valid} 对。"
        else:
            scores = f"共同有效 {valid}/{plan['wave_planned']} 对。"
        if valid:
            advanced, competitor = report["candidate_correct"], report["baseline_correct"]
            scores += (f"{candidate_name} {advanced}/{valid}，原生 MemOS OSS {competitor}/{valid}，"
                       f"差 {(advanced-competitor)/valid*100:+.2f} 个百分点。")
        if saved := report.get("resumed_from"):
            scores += f"其中 {saved['completed_pairs']} 对从同一冻结批次的检查点恢复。"
        if selection := protocol.get("unchanged_answer_reuse"):
            scores += (f"两臂均复用 {selection['fully_reused']} 对，"
                       f"合计复用 {proof['reused_arms']} 个带判分回执。"
                       f"本轮新生成请求 {sum(proof['live_calls'].values())} 次。")
        (args.output / "report.md").write_text(summary + scores + by_history + "\n\n"
                                               "[阶段计划](plan.json) · [原生回执](native.json) · "
                                               "[独立复核](verification.json)\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "panels", "dataset", "omni", "auxiliary-config", "prefetched-retrieval", "generation-gate", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--count", type=int, required=True, help="Count in the full frozen question list")
    parser.add_argument("--histories", type=int, help="Number of complete histories to include")
    parser.add_argument("--skip-histories", type=int, default=0, help="Number of complete histories assigned to earlier waves")
    add_answer_jobs(parser)
    parser.add_argument("--resume-native-from", type=Path, action="append",
                        help="Verified non-overlapping checkpoints; repeat for independent history waves")
    parser.add_argument("--reuse-unchanged-from", type=Path,
                        help="Reuse verified answers and grades from an earlier native development directory")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--prepare-only", action="store_true")
    modes.add_argument("--audit-only", action="store_true")
    modes.add_argument("--audit-checkpoints", action="store_true", help="Verify and merge saved pairs without generating")
    parser.set_defaults(published_archive=None)
    options = parser.parse_args()
    if options.resume_native_from and (options.prepare_only or options.audit_only):
        parser.error("--resume-native-from requires live scoring or --audit-checkpoints")
    if options.audit_checkpoints and not options.resume_native_from:
        parser.error("An offline audit requires at least one --resume-native-from checkpoint")
    if options.audit_checkpoints and options.reuse_unchanged_from:
        parser.error("Checkpoint merging does not select answers from a different development round")
    raise SystemExit(asyncio.run(main(options)))
