"""用原生摘要评分器和 JSON 输出约束，对冻结面板的双臂原答案统一重判。"""

from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path

from benchmark_env import execution_environment
from benchmark_order import check_arm_order
from memoryagentbench_summary import JUDGE_RUNTIME, SUMMARY_METRIC, SummaryJudge
from memoryagentbench_tree import TREE_PROFILES
from official_memoryagentbench import ANSWER_EXCHANGE, context_shard, jointly_valid, load_inputs, load_official, official_conversation
from omni_dialogue import atomic_json, digest


ANSWER_FIELDS = ("answer", "answer_exchange", "finish_reason", "evidence", "context_chars", "recall_ms")


def load_answers(path, panel_path, config_path, dataset, upstream):
    """核对官方原始面板、执行环境和两臂完整答案，包括原判分无效的题。"""
    source = json.loads(path.read_bytes())
    protocol = source["protocol"]
    panel = json.loads(panel_path.read_bytes())
    split = protocol["split"]
    selected = context_shard(panel["panels"][split], protocol["shard_count"], protocol["shard_index"])
    rows = {(row["case"], row["index"]): row for row in source["rows"]}
    arms = protocol["arms"]
    if (protocol["answer_exchange"] != ANSWER_EXCHANGE
            or protocol["primary_metric"] != SUMMARY_METRIC or protocol["panel_mode"] != "official-full"
            or protocol["smoke"] or protocol["panel_sha"] != digest(panel_path)
            or protocol["dataset"] != digest(dataset) or protocol["config"] != digest(config_path)
            or protocol["questions"] != len(selected) or len(set(arms)) != 2
            or len(rows) != len(source["rows"]) or rows.keys() != set(map(tuple, selected))
            or protocol["execution_environment"] != execution_environment()
            or any(digest(upstream / name) != value for name, value in protocol["official_files"].items())):
        raise ValueError("Frozen answers differ from the official summary protocol")
    if "arm_order" in protocol:
        check_arm_order(protocol["arm_order"], source["rows"], panel["panels"][split], protocol["arm_order_seed"], arms)
    required = {name: set(ANSWER_FIELDS) for name in arms}
    for name in arms:
        if name in TREE_PROFILES:
            required[name].update(("context_sha256", "summary_generations", "summary_lineage"))
        elif "evidence_ranges" in protocol:
            required[name].update(("context_sha256", "evidence_ranges"))
    for row in rows.values():
        if set(row["arms"]) != set(arms) or any(
            not isinstance(arm.get("answer"), str) or not required[name] <= arm.keys()
            for name, arm in row["arms"].items()
        ):
            raise ValueError("Every frozen summary question must contain both original answers")
    runtime = protocol["judge_runtime"]
    expected = {**JUDGE_RUNTIME, "max_tokens": runtime["max_tokens"],
                "model": protocol["model"], "base_url": protocol["base_url"]}
    if runtime not in (expected, {**expected, "response_format": "json_object"}):
        raise ValueError("Frozen answers use a different native judge runtime")
    return protocol, selected, rows


def answer_fields(arm):
    """重判只替换评分相关字段，保留可从官方原文回放的证据位置和原始回答。"""
    fields = (*ANSWER_FIELDS, "context_sha256", "evidence_ranges", "recall_stages", "planning_exchanges",
              "passage_decisions", "summary_generations", "summary_lineage")
    return {key: arm[key] for key in fields if key in arm}


def replay(args, protocol, selected, source, config, cases):
    """重判全部原答案，断点续跑只处理缺失或无效的评分。"""
    module, normalize, *_ = load_official(args.upstream)
    rows = {}
    if args.output.exists():
        existing = json.loads(args.output.read_bytes())
        if existing["protocol"] != protocol:
            raise ValueError("Summary replay uses a different frozen protocol")
        rows = {(row["case"], row["index"]): row for row in existing["rows"]}
        if len(rows) != len(existing["rows"]) or not rows.keys() <= source.keys():
            raise ValueError("Summary replay has invalid question identities")
        for key, row in rows.items():
            if (row.get("arm_order") != source[key].get("arm_order")
                    or set(row["arms"]) != set(protocol["arms"])
                    or any(answer_fields(arm) != answer_fields(source[key]["arms"][name])
                           for name, arm in row["arms"].items())):
                raise ValueError("Summary replay answer differs from the frozen source")
    secret = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model API key: ")
    runtime = protocol["judge_runtime"]
    judge = SummaryJudge(runtime["model"], runtime["base_url"], secret, max_tokens=runtime["max_tokens"],
                         json_output=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    last_case, questions = None, None
    try:
        for case, index in selected:
            key = case, index
            previous = rows.get(key)
            if previous and jointly_valid(previous, protocol["arms"], SUMMARY_METRIC):
                continue
            if last_case != case:
                _, questions, _ = official_conversation(module, normalize, config, cases[case])
                last_case = case
            _, gold, qa_id = questions[index]
            keypoints = cases[case]["metadata"]["keypoints"]
            original = source[key]
            row = {"case": case, "index": index, "category": original["category"], "arms": {}}
            if "arm_order" in original:
                row["arm_order"] = original["arm_order"]
            if previous is not None:
                row["previous_attempts"] = [*previous.get("previous_attempts", []), previous["arms"]]
            for name, original_arm in original["arms"].items():
                prior = previous["arms"][name] if previous else {}
                if type(prior.get("score")) in (int, float) and 0 <= prior["score"] <= 1:
                    row["arms"][name] = prior
                    continue
                arm = answer_fields(original_arm)
                try:
                    arm.update(judge.score(arm["answer"], gold, keypoints, qa_id))
                except Exception as error:
                    arm.update(error=type(error).__name__, error_stage="judge", judge_attempts=judge.last_attempts)
                row["arms"][name] = arm
            rows[key] = row
            atomic_json(args.output, {"protocol": protocol, "rows": list(rows.values())})
            print(len(rows), "/", len(selected), case[-8:], index,
                  {name: arm.get("score", arm.get("error")) for name, arm in row["arms"].items()}, flush=True)
    finally:
        judge.close()
    valid = sum(jointly_valid(row, protocol["arms"], SUMMARY_METRIC) for row in rows.values())
    print(json.dumps({"attempted": len(rows), "jointly_valid": valid}), flush=True)
    if valid != len(selected):
        raise RuntimeError("Official summary scorer still has invalid verdicts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("upstream", "config", "dataset", "panel", "answer-receipt", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve() in {p.resolve() for p in (args.answer_receipt, args.config, args.dataset, args.panel)}:
        parser.error("Summary replay requires an independent output path")
    config, cases = load_inputs(args.upstream, args.config, args.dataset)
    protocol, selected, source = load_answers(args.answer_receipt, args.panel, args.config, args.dataset, args.upstream)
    protocol = {**protocol, "answer_receipt_sha": digest(args.answer_receipt),
                "summary_replay_sha": digest(Path(__file__)),
                "judge_exchanges": "prompt-response-sha256-v1",
                "summary_replay_adapter_sha": digest(Path(__file__).with_name("memoryagentbench_summary.py")),
                "judge_runtime": {**protocol["judge_runtime"], "response_format": "json_object"}}
    replay(args, protocol, selected, source, config, cases)


if __name__ == "__main__":
    main()
