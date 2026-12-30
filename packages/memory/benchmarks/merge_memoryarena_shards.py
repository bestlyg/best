"""核验完整冻结面板的分片回执，使用官方原始日志重算 MemoryArena 指标。"""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean
import subprocess
import sys
from unittest.mock import patch

from memoryarena_backend import MEMORY_CONTEXT_OPEN, MEMORY_QUERY_SEPARATOR
from official_memoryarena_math import (
    ACTION_CHECKPOINT, UPSTREAM, read_math_attempt, read_paper_result, reasoning_metrics, save, verify_reasoning_auxiliary,
)
from product_baseline import fingerprint
from smoke import digest


METHODS = ("long_context", "best-memory-hybrid")


def travel_screen_contract(protocol, expected, draw, travelers):
    """Verify per-shard control identity and return the common full-screen description."""
    from hy_memory_travel import METHOD as HY_MEMORY

    screen = protocol["screening"]
    common = {k: v for k, v in screen.items() if k not in {"control_sha256", "travelers"}}
    if (common != {**draw, "initial_state": "empty", "sampler_sha256": screen["sampler_sha256"]}
            or screen["travelers"] != sum(travelers[case] for case in expected)
            or protocol["external_memory"]["method"] != HY_MEMORY
            or protocol["evaluation"]["track"] != "development"
            or not protocol["evaluation"]["config"].get("candidate")):
        raise ValueError("Travel shard differs from the frozen development screen")
    # The configured runner derives this identity before changing the track to development.
    identity = {k: v for k, v in protocol.items()
                if k not in {"screening", "raw_logs", "engine_sha", "engine_commit", "engine_tree_sha"}}
    identity["evaluation"] = {**{k: v for k, v in protocol["evaluation"].items() if k != "commit"},
                              "track": "configured"}
    local_draw = {k: v for k, v in screen.items() if k != "control_sha256"}
    if screen["control_sha256"] != fingerprint([HY_MEMORY, identity, local_draw]):
        raise ValueError("Travel shard control fingerprint differs from the frozen arm")
    return {**common, "travelers": sum(travelers.values())}


def load_shards(paths, selected, key, panel_sha, split, dataset_sha, *, travel_screen=None, completed_papers=False):
    """核对已完结分片的原始编号、协议和冻结任务组。"""
    if completed_papers and (key != "papers" or split != "dev"):
        raise ValueError("Completed papers require the formal reasoning development panel")
    fields = {"raw_logs", key, "shard_count", "shard_index"}
    count = None if completed_papers else len(paths)
    shards, baseline = {}, None
    for path in paths:
        raw = path.read_bytes()
        receipt = json.loads(raw)
        protocol = receipt["protocol"]
        index = protocol["shard_index"]
        if count is None:
            count = protocol["shard_count"]
            if type(count) is not int or not 1 <= count <= len(selected):
                raise ValueError("Invalid formal reasoning shard count")
        expected = selected[index::count]
        if (protocol["upstream"] != UPSTREAM or protocol["dataset"] != dataset_sha
                or protocol["panel"] != panel_sha or protocol["split"] != split
                or protocol["smoke"] or protocol["shard_count"] != count
                or not 0 <= index < count or index in shards or protocol[key] != expected
                or "official_metrics" not in receipt or "jointly_valid" not in receipt):
            raise ValueError(f"Invalid, duplicate or incomplete shard: {path}")
        if list(dict.fromkeys(row["case"] for row in receipt["rows"])) != expected:
            raise ValueError(f"Shard does not cover its assigned groups: {path}")
        common = {name: value for name, value in protocol.items() if name not in fields}
        if travel_screen is not None:
            common["screening"] = travel_screen_contract(protocol, expected, *travel_screen)
        if baseline is None:
            baseline = common
        elif common != baseline:
            raise ValueError(f"Different execution protocol: {path}")
        shards[index] = (path, receipt, sha256(raw).hexdigest())
    if not shards or (not completed_papers and set(shards) != set(range(count))):
        raise ValueError("Missing shard indices")
    protocol = {**baseline, key: selected, "shards": [
        {"index": index, "receipt": str(path), "sha256": receipt_sha,
         "raw_logs": receipt["protocol"]["raw_logs"]}
        for index, (path, receipt, receipt_sha) in sorted(shards.items())
    ]}
    if completed_papers:
        protocol["planned_shards"] = count
        protocol["completed_papers"] = [case for position, case in enumerate(selected) if position % count in shards]
    return protocol, [receipt for _, (_, receipt, _) in sorted(shards.items())]


def verify_math_actions(agent, paper, native, attempt, tokenizer, *, inspect_step=None):
    """按原生题目后缀定位外层记忆。旧工具输入可能完整包含上一轮的记忆标签。"""
    path = Path(attempt["directory"]) / ACTION_CHECKPOINT
    if digest(path) != attempt.get("actions_sha256"):
        raise ValueError("Mathematical action journal differs from receipt")
    actions = json.loads(path.read_bytes())["actions"]
    lengths = []
    tasks = zip(paper["questions"], paper["backgrounds"], paper["answers"], strict=True)
    for entry, log, (question, background, gold) in zip(actions, native, tasks, strict=True):
        # 官方 build_prompt 只依赖题目和背景，不初始化模型或调用裁判。
        query = agent.build_prompt(None, task=question, background=background)
        suffix = MEMORY_QUERY_SEPARATOR + query
        action = entry["action"]
        prompt = action["input"]
        # 动作日志中是 MathAgent.act 去除末尾空白的输入，指纹则覆盖去除前的请求。
        if not prompt.startswith(MEMORY_CONTEXT_OPEN) or not prompt.endswith(suffix.rstrip()):
            raise ValueError("Mathematical action differs from the frozen task")
        body = prompt[len(MEMORY_CONTEXT_OPEN):-len(suffix.rstrip())]
        original = MEMORY_CONTEXT_OPEN + body + suffix
        if sha256(original.encode()).hexdigest() != entry["prompt_sha256"]:
            raise ValueError("Mathematical prompt fingerprint differs")
        response = action["answer"] if action["type"] == "final" else action["result"]
        if (log["query"] != question or log["ground_truth"] != gold or log["response"] != response
                or log["observation"]["final"] != response or log["judge_result"]["is_correct"] is not log["is_correct"]):
            raise ValueError("Mathematical action or grade differs from native log")
        # 保留官方记录的统计口径，另计完整外层内容和实际受预算限制的正文。
        logged = prompt.split("<memory_context>")[1].split("</memory_context>")[0]
        if log["memory_context"] != logged:
            raise ValueError("Native memory context differs from action")
        if inspect_step is not None:
            inspect_step(body, question, action, log["observation"]["tool_info"])
        full = "\n" + body + "\n"
        lengths.append({
            "partial": logged != full,
            "full_tokens": len(tokenizer.encode(full, disallowed_special=())),
            "body_tokens": len(tokenizer.encode(body, disallowed_special=())),
        })
    return lengths


def verified_math_arm(runner, protocol, row, name, paper, tokenizer, *, inspect_step=None):
    """按论文与方法绑定已提交的原始日志，完整结算与只读交付诊断共用。"""
    cfg = {"memory": {"memory_system_name": name}, "agent": {"model_name": protocol["model"]},
           "output": {"json_output_dir": protocol["raw_logs"]}}
    paper_key = sha256(row["case"].encode()).hexdigest()[:16]
    length = len(paper["questions"])
    if protocol.get("attempt_log_version") == 1:
        attempt = row["attempts"][name][-1]
        root = Path(protocol["raw_logs"]).resolve() / paper_key / name
        if attempt["status"] != "valid" or not Path(attempt["directory"]).resolve().is_relative_to(root):
            raise ValueError("Invalid committed mathematical attempt")
        native, _ = read_math_attempt(runner, cfg, paper_key, length, attempt)
    else:
        native = read_paper_result(runner, cfg, paper_key, length)
    if (len(native) != length or any(not item.get("response") for item in native)
            or [bool(item["is_correct"]) for item in native] != row["arms"][name]):
        raise ValueError("Official mathematical logs differ from receipt")
    lengths = None
    if tokenizer is not None:
        lengths = verify_math_actions(runner.MathAgent, paper, native, row["attempts"][name][-1], tokenizer,
                                      inspect_step=inspect_step)
        cap = protocol["reference_tokens" if name == "long_context" else "memory_token_budget"]
        if cap is not None and any(x["body_tokens"] > cap for x in lengths):
            raise ValueError("Delivered mathematical memory exceeds token budget")
    return native, lengths


def merge_math(shards, cases, selected, directory, *, action_audit=None):
    """重新读取每个有效论文双臂的完整官方会话日志和通过情况。"""
    import run_math as runner
    from env.env_systems.formal_reasoning_env import eval as official_eval

    rows = {}
    logs = {name: {} for name in METHODS}
    tokenizer = None
    if action_audit is not None:
        import tiktoken
        tokenizer = tiktoken.encoding_for_model("gpt-4o-mini")
        action_audit.update({name: {} for name in METHODS})
    for shard in shards:
        verify_reasoning_auxiliary(shard)
        protocol = shard["protocol"]
        valid = 0
        for row in shard["rows"]:
            case = row["case"]
            length = len(cases[case]["questions"])
            if case in rows or row["sessions"] != length or type(row["jointly_valid"]) is not bool:
                raise ValueError("Invalid mathematical group in shard")
            rows[case] = row
            if not row["jointly_valid"]:
                continue
            for name in METHODS:
                native, lengths = verified_math_arm(runner, protocol, row, name, cases[case], tokenizer)
                if action_audit is not None:
                    action_audit[name][case] = lengths
                logs[name][case] = native
            valid += length
        if valid != shard["jointly_valid"]:
            raise ValueError("Invalid mathematical shard denominator")
    metrics = reasoning_metrics(official_eval, logs, directory, combined="physics_dataset" in shards[0]["protocol"])
    ordered = [rows[case] for case in selected]
    return ordered, metrics, sum(row["sessions"] for row in ordered if row["jointly_valid"])


def merge_travel(shards, cases, selected, directory, *, methods=None):
    """合并完整旅行组的原生提交，核对逐人判分并重新计算官方 PS/SPS/SR。"""
    from env.env_systems.travel_planner_env import data_loader, eval as official_eval

    if methods is None:
        from hy_memory_travel import METHOD as HY_MEMORY
        from official_memoryarena_travel import CANDIDATE

        external = shards[0]["protocol"].get("external_memory")
        if external is not None and external["method"] != HY_MEMORY:
            raise ValueError("Unexpected external travel method")
        methods = (HY_MEMORY, CANDIDATE) if external is not None else METHODS
    rows, groups = {}, {}
    submissions = {name: {} for name in methods}
    for shard in shards:
        protocol = shard["protocol"]
        grouped = {case: [] for case in protocol["groups"]}
        for row in shard["rows"]:
            if set(row["arms"]) != set(methods):
                raise ValueError("Unexpected travel arms")
            grouped[row["case"]].append(row)
        valid = 0
        for case, group in grouped.items():
            count = len(cases[case]["questions"])
            if [row["index"] for row in group] != list(range(1, count + 1)) or case in rows:
                raise ValueError("Invalid travel group in shard")
            rows[case] = group
            if all(type(row["arms"][name]["correct"]) is bool for row in group for name in methods):
                groups[case] = data_loader._convert_row(cases[case])
                valid += count
            elif any(row["arms"][name]["correct"] is not None for row in group for name in methods):
                raise ValueError("Partially valid travel group")
        if valid != shard["jointly_valid"]:
            raise ValueError("Invalid travel shard denominator")
        for name in methods:
            path = (Path(protocol["raw_logs"]) / name / "submission" / f"{protocol['model']}_submission.jsonl")
            for line in path.read_text().splitlines():
                item = json.loads(line)
                case = str(item["id"])
                if case not in grouped or case in submissions[name]:
                    raise ValueError("Invalid or repeated official travel submission")
                if case in groups:
                    submissions[name][case] = item
    directory.mkdir(parents=True, exist_ok=True)
    metrics = {}
    common = [groups[case] for case in selected if case in groups]
    model = shards[0]["protocol"]["model"]
    with patch.object(official_eval, "load_travel_data", return_value=common):
        truth, _, _ = official_eval.load_ground_truth()
        for name in methods:
            if set(submissions[name]) != set(groups):
                raise ValueError("Missing complete travel submissions")
            path = directory / f"{name}-submission.jsonl"
            path.write_text("".join(json.dumps(submissions[name][case], ensure_ascii=False) + "\n"
                                    for case in selected if case in groups))
            plans = official_eval.load_submissions(path)
            for case, group in groups.items():
                for row in rows[case]:
                    pair = group["id"], row["index"]
                    if pair not in plans or official_eval.check_person_full_pass(truth[pair], plans[pair]) != row["arms"][name]["correct"]:
                        raise ValueError("Official travel score differs from receipt")
            metrics[name] = official_eval.evaluate(str(path), model_name=model, memory_system=name)
    return [row for case in selected for row in rows[case]], metrics, sum(len(rows[case]) for case in groups)


def merge_search(shards, cases, selected, upstream, tokenizer):
    """核验双臂当前尝试的原生日志与裁判结果，再按组汇总。"""
    from official_memoryarena_search import (
        ARMS, BASELINES, SEARCH_ROOT, summarize, verify_search_arm, verify_search_auxiliary,
    )

    sys.path.insert(0, str(upstream / SEARCH_ROOT))
    from evaluate_with_openai import parse_judge_response

    rows = {}
    arms = tuple(shards[0]["protocol"]["arms"])
    if len(arms) != 2 or arms[0] not in BASELINES or arms[1] != ARMS[1]:
        raise ValueError("Unexpected progressive-search memory methods")
    for shard in shards:
        native_root = Path(shard["protocol"]["raw_logs"]).resolve()
        verify_search_auxiliary(native_root.parent / "auxiliary/manifest.json", shard)
        for row in shard["rows"]:
            case = row["case"]
            if case in rows or set(row["arms"]) != set(arms):
                raise ValueError("Duplicate or incomplete progressive-search group")
            rows[case] = row
            for name, arm in row["arms"].items():
                verify_search_arm(case, name, arm, cases[case]["questions"], native_root, parse_judge_response,
                                  input_budget=shard["protocol"]["agent_input_budget"], tokenizer=tokenizer,
                                  tool_omission_policy=shard["protocol"].get("tool_omission_policy"))
        valid, metrics = summarize(shard["rows"], arms)
        if valid != shard["jointly_valid"] or metrics != shard["official_metrics"]:
            raise ValueError("Progressive-search shard totals differ")
    ordered = [rows[case] for case in selected]
    valid, metrics = summarize(ordered, arms)
    return ordered, metrics, valid


def search_diagnostics(rows, cases, protocol):
    """仅分析已核验的当前尝试。官方分数只取共同有效组，全组界限保留所有已知的单步判分。"""
    from official_memoryarena_search import scored_judgment
    from product_report import group_interval

    baseline, candidate = protocol["arms"]
    paired = [r for r in rows if all("error" not in arm for arm in r["arms"].values())]
    report = {"paired_steps": sum(cases[r["case"]]["questions"] for r in paired), "arms": {}}
    bounds = {}
    for name in (baseline, candidate):
        counts = Counter()
        failures = Counter()
        bounds[name] = {"ps": [], "sr": []}
        for row in rows:
            arm = row["arms"][name]
            if "error" in arm:
                failures[arm["error"]] += 1
            counts["previous_attempts"] += len(row.get("previous_attempts", {}).get(name, ()))
            steps = arm.get("steps", ())
            counts["judge_responses"] += len(steps)
            # 中断时没有可核实的整条轨迹。解析失败时仅对应那一步未知，终题可能已成功判分。
            grades = [s["judgment"]["correct"] if scored_judgment(s["judgment"]) else None for s in steps]
            if not steps:
                grades = [None] * cases[row["case"]]["questions"]
            unknown = grades.count(None)
            passed = grades.count(True)
            counts["unknown_steps"] += unknown
            counts["unknown_finals"] += grades[-1] is None
            bounds[name]["ps"].append((passed / len(grades), (passed + unknown) / len(grades)))
            bounds[name]["sr"].append((grades[-1] is True, grades[-1] is not False))
            if protocol.get("agent_input_budget") is not None:
                for step in steps:
                    for call in step["transport_inputs"]:
                        counts["agent_responses"] += 1
                        counts["calls_with_omissions"] += bool(call["omitted_tool_indices"])
                        counts["unmetered_inputs"] += call["prompt_tokens"] is None
                        counts["reported_prompt_tokens"] += call["prompt_tokens"] or 0
        report["arms"][name] = {**counts, "failures": dict(failures)}
    for metric, field in (("ps", "progress"), ("sr", "correct")):
        deltas = {r["case"]: [r["arms"][candidate][field] - r["arms"][baseline][field]] for r in paired}
        # 与官方指标相同，每组权重相等。对照上界对应差值下界，反之亦然。
        control, treatment = bounds[baseline][metric], bounds[candidate][metric]
        report[metric] = {
            "group_bootstrap_95": group_interval(deltas),
            "all_group_difference_bounds": [
                fmean(b[i] - a[1 - i] for a, b in zip(control, treatment, strict=True)) for i in (0, 1)
            ],
        }
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", choices=("math", "travel", "search"), required=True)
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--physics-dataset", type=Path)
    parser.add_argument("--tokenizer", type=Path, help="Original Qwen tokenizer for progressive search")
    parser.add_argument("--panel", required=True, type=Path)
    parser.add_argument("--paper-reserve", type=Path)
    parser.add_argument("--split", choices=("dev", "holdout", "validation", "test"), default="dev")
    parser.add_argument("--development-screen", action="store_true",
                        help="Independently verify a complete screened Travel development run")
    parser.add_argument("--completed-papers", action="store_true",
                        help="Regrade available complete formal reasoning development shards")
    parser.add_argument("--receipt", action="append", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.split in ("validation", "test") and args.task != "travel":
        parser.error("Only the itinerary panel provides these splits")
    if args.development_screen and (args.task != "travel" or args.split != "dev"):
        parser.error("A merged development screen requires the Travel development split")
    if args.completed_papers and (args.task != "math" or args.split != "dev"):
        parser.error("Completed papers require the formal reasoning development split")
    if args.physics_dataset and args.task != "math":
        parser.error("Physics dataset requires the native formal reasoning runner")
    if args.paper_reserve and (args.task != "math" or args.split != "holdout" or not args.physics_dataset):
        parser.error("The sealed paper reserve requires the combined holdout panel")
    if (args.task == "search") != bool(args.tokenizer):
        parser.error("Supply --tokenizer only and always for progressive search")
    inputs = [args.panel, args.dataset, *args.receipt,
              *(path for path in (args.physics_dataset, args.paper_reserve, args.tokenizer) if path is not None)]
    if args.output.resolve() in {path.resolve() for path in inputs}:
        parser.error("Merged output must differ from the frozen inputs")
    upstream = args.upstream.resolve()
    if subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip() != UPSTREAM:
        raise ValueError("Unexpected official MemoryArena source")
    if subprocess.check_output(["git", "-C", str(upstream), "diff", "HEAD", "--name-only"], text=True).strip():
        raise ValueError("Official MemoryArena source changed")
    options = {}
    panel_data = json.loads(args.panel.read_text())
    if args.task == "search":
        from official_memoryarena_search import ToolTokenizer, verify_answer_protocol
        from prepare_memoryarena_search_panel import DATASET_SHA, NATIVE_SHA

        if digest(args.dataset) != DATASET_SHA or (panel_data["dataset_sha256"], panel_data["native_sha256"]) != (
            DATASET_SHA, NATIVE_SHA
        ):
            raise ValueError("Unexpected progressive-search data or frozen panel")
        cases = {group["native_id"]: group for group in panel_data["panels"][args.split]}
        selected = list(cases)
        protocol, shards = load_shards(args.receipt, selected, "groups", digest(args.panel), args.split, DATASET_SHA)
        protocol["search_verifier_sha"] = digest(Path(__file__).with_name("official_memoryarena_search.py"))
        verify_answer_protocol(protocol)
        rows, metrics, valid = merge_search(shards, cases, selected, upstream, ToolTokenizer(args.tokenizer))
        options["search_diagnostics"] = search_diagnostics(rows, cases, protocol)
    else:
        if args.task == "math":
            from official_memoryarena_math import freeze_panel, sealed_paper_panel
            key, merger = "papers", merge_math
            cases, panel = freeze_panel(args.dataset, args.panel, panel_data["seed"],
                                        physics_dataset=args.physics_dataset)
            if args.paper_reserve:
                panel = sealed_paper_panel(args.paper_reserve, args.panel, panel, cases)
        else:
            from travel_panels import freeze_panel
            key, merger = "groups", merge_travel
            cases, panel = freeze_panel(args.dataset, args.panel, panel_data["seed"])
        if args.split not in panel["questions"]:
            raise ValueError("Split is absent from the frozen native panel")
        selected = panel[args.split]
        travel_screen = None
        if args.development_screen:
            from evaluation_tiers import sample

            screen = json.loads(args.receipt[0].read_bytes())["protocol"]["screening"]
            if screen["tier"] != "dev-pool":
                raise ValueError("Travel requires the complete frozen development pool")
            settings = argparse.Namespace(screen="dev-pool", rotation=screen["rotation"])
            selected = sample(settings, "travel", [
                (case, "travel", len(cases[case]["questions"]), len(json.dumps(cases[case]["questions"])))
                for case in selected
            ])
            travel_screen = settings.selection, {case: len(cases[case]["questions"]) for case in selected}
        protocol, shards = load_shards(args.receipt, selected, key, digest(args.panel), args.split, digest(args.dataset),
                                      travel_screen=travel_screen, completed_papers=args.completed_papers)
        if protocol.get("physics_dataset") != panel.get("physics_dataset_sha"):
            raise ValueError("Physics dataset differs from the frozen formal reasoning panel")
        if protocol.get("paper_reserve_sha256") != panel.get("paper_reserve_sha256"):
            raise ValueError("Receipt differs from the sealed formal reasoning paper reserve")
        sys.path.insert(0, str(upstream))
        directory = args.output.parent / f"{args.output.stem}-native-logs"
        if args.task == "math" and protocol.get("action_checkpoint_version") == 1:
            options["action_audit"] = {}
        if args.completed_papers:
            selected = protocol["completed_papers"]
        if travel_screen is not None:
            from audit_travel_results import verify_external_receipt

            audits = [verify_external_receipt(Path(shard["receipt"]), doc, cases, upstream)
                      for shard, doc in zip(protocol["shards"], shards, strict=True)]
            if any(shard["sha256"] != audited["receipt_sha256"]
                   for shard, audited in zip(protocol["shards"], audits, strict=True)):
                raise ValueError("A Travel shard changed during independent replay")
            options["native_shard_audits"] = audits
        rows, metrics, valid = merger(shards, cases, selected, directory, **options)
    save(args.output, {**options, "protocol": {**protocol, "merge_runner_sha": digest(Path(__file__))},
                       "rows": rows, "official_metrics": metrics, "jointly_valid": valid})
    summary = {"groups": len(selected), "jointly_valid": valid, "official_metrics": metrics}
    if args.completed_papers:
        summary.update(planned_papers=len(protocol["papers"]), planned_shards=protocol["planned_shards"])
    print(json.dumps(summary), flush=True)
    if args.completed_papers:
        return
    if valid < 100:
        raise RuntimeError("Fewer than 100 jointly valid sessions across complete shards")
    if args.physics_dataset and any(not item["jointly_valid"] for item in metrics["by_task"].values()):
        raise RuntimeError("Combined round requires valid math and physics papers")


if __name__ == "__main__":
    main()
