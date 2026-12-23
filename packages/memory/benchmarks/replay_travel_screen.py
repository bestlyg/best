"""离线重建 Quick、Standard 的完整旅行组提交与判分，只输出统计和摘要。"""

import argparse
import asyncio
from collections import defaultdict
from contextlib import redirect_stdout
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from best_memory import Evidence, SourceRef, SpaceRef, TextSpan
from best_memory.text import project_spans
from compare_screens import load_run, read_panel, travel_delivery_audit
from evaluate import native
from evaluation_tiers import sample
import merge_memoryarena_shards as replay
from official_memoryarena_travel import CANDIDATE, DELIVERY_CHECKPOINT
from product_baseline import (
    PAIRED_EVIDENCE, PRODUCT, SESSION_ORDER, TRAVEL_EVIDENCE, TRAVEL_FIELDS, TRAVEL_FIELD_OPTIONS,
    TRAVEL_FIELD_PROJECTIONS, TRAVEL_ROLES, TRAVEL_ROLE_LABELS,
    development, evaluation, fingerprint, selection_digest,
)
from travel_panels import freeze_panel
from smoke import digest


async def replay_reference(protocol, user_id, embedding, history, questions, rows):
    """用同一条前史重建实际交付和对照。角色标注只与未标注的字段组比较。"""
    from memoryarena_backend import ArenaMemory

    profile = protocol["evaluation"]["config"]["profile"]
    plugin = PAIRED_EVIDENCE.get(profile)

    async def reconstruct(*, session_order=False, evidence_plugin=None):
        """每次从空状态消费整条可见历史，按原生顺序收集实际交付。"""
        deliveries = []
        memory = ArenaMemory(user_id, embedding, protocol["budget"], protocol["limit"],
                             vector_project_matches=False, product=True, deliveries=deliveries,
                             logical_timestamps=True, session_order=session_order, evidence_plugin=evidence_plugin)
        await memory.start()
        try:
            for source, question in zip(history, questions, strict=True):
                await memory.add(source)
                await memory.wrap_user_prompt(question["query"])
        finally:
            await memory.close()
        return deliveries

    actual = await reconstruct(session_order=profile == SESSION_ORDER, evidence_plugin=plugin)
    if actual != [r["delivery"] for r in rows]:
        raise ValueError("Travel SDK did not reproduce the recorded delivery")
    control_plugin = TRAVEL_FIELDS if plugin == TRAVEL_ROLES else None
    deliveries = await reconstruct(evidence_plugin=control_plugin)
    reference = [dict(case=row["case"], index=row["index"], delivery=record)
                 for row, record in zip(rows, deliveries, strict=True)]
    audit = travel_delivery_audit(reference, rows, plugin=plugin)
    if audit["different_history"]:
        raise ValueError("Travel replay did not use the recorded history")
    changed = sum(a["delivery"]["context_sha256"] != b["delivery"]["context_sha256"]
                  for a, b in zip(reference, rows, strict=True))
    return dict(verified=len(rows), order_changed=audit["order"], selection_changed=audit["selection"],
                injection_changed=changed)


def travel_inputs(case, rounds):
    """按原生人员顺序逐步给出上一条可见记录与当前请求，不提前写入当前人的工具步骤。"""
    from run_travel import format_person_plan
    from env.env_systems.travel_planner_env.data_loader import _convert_row

    group = _convert_row(case)
    base = group["base_person"]
    source = json.dumps({
        "name": base["name"], "query": base["query"], "is_base_person": True,
        "final_plan": format_person_plan(base["name"], base["daily_plans"]),
    }, ensure_ascii=False)
    for query, turn in zip(group["questions"], rounds, strict=True):
        if query["name"] != turn["name"]:
            raise ValueError("Travel request differs from the native turn")
        yield source, query
        # 固定的原生模式关闭裁判反馈，末步未给出计划时上游写入空字符串。
        source = json.dumps({
            "name": turn["name"], "query": query["query"], "scratchpad": turn["scratchpad"],
            "final_plan": turn["scratchpad"][-1]["final_output"] or "",
        }, ensure_ascii=False)


def verify_delivery(protocol, key, case, rounds, rows, *, embedding=None, evidence_plugin=None):
    """用初始行程和已结束的原生工具步骤复原输入。先核对本次交付，再追加当轮输出。"""
    history, questions = [], []
    space = SpaceRef("memoryarena", f"data_{key}_{protocol['model']}_best-memory-hybrid")
    chain = None
    configured = bool(protocol["evaluation"]["config"].get("candidate"))
    if evidence_plugin is None:
        evidence_plugin = PAIRED_EVIDENCE.get(protocol["evaluation"]["config"]["profile"])
    field_projection = evidence_plugin in TRAVEL_FIELD_PROJECTIONS
    for (source, query), row in zip(travel_inputs(case, rounds), rows, strict=True):
        history.append(source)
        questions.append(query)
        chain = fingerprint([chain, source])
        record = row["delivery"]
        order = record["order"]
        if (row["index"] != len(history)
                or record["question_sha256"] != fingerprint(query["query"])
                or record["history_size"] != len(history) or record["history_sha256"] != chain
                or len(order) > protocol["limit"]):
            raise ValueError("Travel memory history differs from the native trajectory")
        if configured:
            # 自定义候选保留摘要。可以核验请求、预算和原生判分，无法凭摘要重建交付正文。
            if (type(record["chars"]) is not int or not 0 <= record["chars"] <= protocol["budget"]
                    or any(not re.fullmatch(r"[0-9a-f]{64}", value) for value in (
                        record["selection_sha256"], record["context_sha256"], *order))
                    or any(row[name] != record[name] for name in ("formation_calls", "recall_calls"))):
                raise ValueError("Invalid configured travel memory receipt")
            continue
        if len(set(order)) != len(order) or any(type(i) is not int or not 0 <= i < len(history) for i in order):
            raise ValueError("Invalid travel source order")
        spans = defaultdict(list)
        ids = {str(i) for i in order}
        for source_id, start, end in record["ranges"]:
            if not field_projection or source_id not in ids:
                raise ValueError("Unexpected projected travel source")
            spans[source_id].append(TextSpan(start, end))
        evidence = []
        for i in order:
            ref = SourceRef(space, "inline", str(i), "1")
            text = history[i]
            item = Evidence(ref, text, "Source", "agent", "agent", None, 0, (ref,))
            if field_projection:
                regions = spans[ref.source_id]
                if (not regions or any(b.end_char > len(text) for b in regions)
                        or any(a.end_char >= b.start_char for a, b in zip(regions, regions[1:]))):
                    raise ValueError("Invalid projected travel fields")
                original = json.loads(text)
                names = (*TRAVEL_FIELD_OPTIONS["fields"], *TRAVEL_FIELD_OPTIONS["optional"])
                # 用原生 JSON 解析独立核对属性。字段范围必须完全来自这个来源版本。
                rendered = "{" + ",".join(text[b.start_char:b.end_char] for b in regions) + "}"
                def unique(fields):
                    value = dict(fields)
                    if len(value) != len(fields):
                        raise ValueError("Duplicate projected field")
                    return value
                if (not set(TRAVEL_FIELD_OPTIONS["fields"]) <= original.keys()
                        or json.loads(rendered, object_pairs_hook=unique) != {
                            name: original[name] for name in names if name in original
                        } or len(regions) != sum(name in original for name in names)):
                    raise ValueError("Projected fields differ from the configured travel source schema")
                item = project_spans(item, regions)
            evidence.append(item)
        rendered = []
        for item in evidence:
            label = ""
            if evidence_plugin == TRAVEL_ROLES:
                original = json.loads(history[int(item.ref.source_id)])
                role = "baseline" if original.get("is_base_person") is True else "variant"
                label = TRAVEL_ROLE_LABELS[role]
            rendered.append(label + item.text)
        context = "\n".join(rendered)
        if (record["chars"] != sum(len(text) + 1 for text in rendered)
                or record["chars"] > protocol["budget"] or "</memory_context>" in context
                or record["selection_sha256"] != selection_digest(evidence)
                or record["context_sha256"] != fingerprint(context or "None")):
            raise ValueError("Travel memory delivery differs from the recorded SDK selection")
    if embedding is not None:
        return asyncio.run(replay_reference(protocol, space.space_id, embedding, history, questions, rows))


def verify_plans(folder, temp, protocol, name, cases, reused, *, candidate_rows=None, embedding=None):
    """从完整人员轮次核对计划。每步对应一次原生模型调用，不推断 HTTP 重试。"""
    from env.env_systems.travel_planner_env.combination import combine

    model = protocol["model"]
    plans = {}
    audits = []
    steps = new_steps = 0
    for key in protocol["groups"]:
        path = folder / f"generated_plan_{key}.json"
        data = json.loads(path.read_bytes())
        meta = data["metadata"]
        rounds = data["scratchpads"]
        order = list(range(1, len(cases[key]["questions"]) + 1))
        if (meta["model_name"] != model or meta["memory_system"] != name
                or meta["max_steps"] != protocol["max_steps"] or meta["judgement_mode"] != protocol["judgement_mode"]
                or [r["person_idx"] for r in data[f"{model}_sole-planning_results"]] != order
                or [r["round"] for r in rounds] != order):
            raise ValueError("Different travel plan or incomplete group")
        for turn in rounds:
            count = turn["total_steps"]
            if not 0 < count <= meta["max_steps"] or [s["step_idx"] for s in turn["scratchpad"]] != list(range(count)):
                raise ValueError("Incomplete travel agent steps")
            steps += count
            if key not in reused:
                new_steps += count
        if candidate_rows is not None:
            rows = [r for r in candidate_rows if r["case"] == key]
            audit = verify_delivery(protocol, key, cases[key], rounds, rows, embedding=embedding)
            if audit is not None:
                audits.append(audit)
        plans[key] = digest(path)
    submission = Path(combine(model, str(folder), str(temp / name)))
    if submission.read_bytes() != (folder / "submission" / submission.name).read_bytes():
        raise ValueError("Travel plans differ from the scored submission")
    result = {"plans": plans, "submission_sha256": digest(submission), "steps": steps,
              "new_steps": new_steps}
    if audits:
        result["same_history"] = {k: sum(a[k] for a in audits) for k in audits[0]}
    if new_steps:
        usage_file = folder / "stats_results/usage_stats.json"
        usage = json.loads(usage_file.read_bytes())
        result["usage_sha256"] = digest(usage_file)
        result["usage"] = {k: usage[k] for k in ("total_input_tokens", "total_output_tokens", "duration_seconds")}
    return result


def verify(directory, root):
    """按原生开发池复现分层取样，拒绝残缺组、错误顺序及与回执不符的逐人和组级分数。"""
    run, summary_sha = load_run(directory)
    cmd, _, arms = native("travel", root)
    doc, stats = read_panel(directory, run, "travel", arms)
    p = doc["protocol"]
    if (settings := p.get("generation", {}).get("agent", {})).get("retry_empty_stop"):
        from official_memoryarena_travel import audit_agent_generation

        receipts = {name: audit_agent_generation(calls, settings, p["model"])
                    for name, calls in doc["generation_audit"].items()}
        if receipts.keys() != set(arms) or receipts != stats["native_generation"]:
            raise ValueError("Travel generation receipts differ from the archived summary")
    upstream, dataset, path = (Path(cmd[cmd.index(flag) + 1]) for flag in ("--upstream", "--dataset", "--panel"))
    git = ["git", "-C", str(upstream)]
    if (subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != replay.UPSTREAM
            or subprocess.check_output([*git, "diff", "HEAD", "--name-only"])
            or p["harness_sha"] != digest(Path(__file__).with_name("official_memoryarena_travel.py"))):
        raise ValueError("Travel runner or official source differs")
    cases, panel = freeze_panel(dataset, path, json.loads(path.read_bytes())["seed"])
    args = argparse.Namespace(screen=run["tier"], rotation=run["rotation"])
    selected = sample(args, "travel", [
        (key, "travel", len(cases[key]["questions"]), len(json.dumps(cases[key]["questions"])))
        for key in panel["dev"]
    ])
    if any(p["screening"][k] != v for k, v in args.selection.items()):
        raise ValueError("Different travel development selection")
    # 整批命中和按组命中互斥。按旅客统计复用数，按实际原生步骤统计新增工作。
    selection = p["screening"]
    groups = selection.get("group_controls", {})
    reused = set(groups)
    if "control_receipt_sha256" in selection:
        if groups:
            raise ValueError("Conflicting travel control records")
        reused = set(selected)
    if (not reused <= set(selected) or sum(len(cases[k]["questions"]) for k in reused) != stats["reused"]
            or any(source["plan_sha256"] != stats["plans"][k] for k, source in groups.items())):
        raise ValueError("Different travel reuse count or plan")
    resumed = doc.get("resumed", {}).get("candidate_plans", {})
    if not set(resumed) <= set(selected) or (resumed and "delivery_checkpoint_sha256" not in doc):
        raise ValueError("Different resumed travel groups")
    if "delivery_checkpoint_sha256" in doc:
        checkpoint_path = Path(p["raw_logs"]) / DELIVERY_CHECKPOINT
        raw = checkpoint_path.read_bytes()
        checkpoint = json.loads(raw)
        deliveries = defaultdict(list)
        for row in doc["rows"]:
            deliveries[f"data_{row['case']}_{p['model']}_{CANDIDATE}"].append(row["delivery"])
        if (fingerprint(p) != checkpoint["protocol_sha256"] or deliveries != checkpoint["deliveries"]
                or digest(checkpoint_path) != doc["delivery_checkpoint_sha256"]):
            raise ValueError("Travel delivery checkpoint differs from the completed receipt")
    protocol, shards = replay.load_shards([directory / "travel.json"], selected, "groups",
                                          digest(path), "dev", digest(dataset))
    if protocol["shards"][0]["sha256"] != stats["receipt_sha256"]:
        raise ValueError("Travel receipt changed during replay")
    embedding = None
    profile = p["evaluation"]["config"]["profile"]
    configured = bool(p["evaluation"]["config"].get("candidate"))
    if profile != PRODUCT and not configured:
        from onnx_embedding import LocalE5

        model = root / "models/multilingual-e5-small"
        contract = evaluation(PRODUCT, p["model"], model, p["budget"], p["limit"],
                              overrides=(p["memory_token_budget"] is not None,))
        plugin = PAIRED_EVIDENCE.get(profile)
        if (p["trajectory_clock"] != "ordinal" or (profile != SESSION_ORDER and plugin not in TRAVEL_EVIDENCE)
                or development(contract, session_order=profile == SESSION_ORDER, evidence_plugin=plugin) != p["evaluation"]
                or p["backend_sha"] != digest(Path(__file__).with_name("memoryarena_backend.py"))):
            raise ValueError("Travel experiment requires the original SDK and adapter")
        embedding = LocalE5(model, cache_queries=False)
    sys.path.insert(0, str(upstream))
    with TemporaryDirectory() as tmp:
        temp = Path(tmp)
        activities = {name: verify_plans(Path(p["raw_logs"]) / name, temp, p, name, cases,
                                         reused if name == arms[0] else set(resumed),
                                         candidate_rows=doc["rows"] if name == arms[1] else None, embedding=embedding)
                      for name in arms}
        rows, scores, valid = replay.merge_travel(shards, cases, selected, temp)
    if (rows != doc["rows"] or scores != doc["official_metrics"] or valid != stats["valid"]
            or activities[arms[0]]["plans"] != stats["plans"]
            or any(activities[arms[1]]["plans"][key] != sha for key, sha in resumed.items())):
        raise ValueError("Different travel control, scores or paired denominator")
    extra = {}
    if embedding is not None:
        extra["same_history"] = activities[arms[1]].pop("same_history")
    if resumed:
        extra["resumed"] = doc["resumed"]
    return {**extra, "formal": False, "tier": run["tier"], "panel": "travel", "summary_sha256": summary_sha,
            "verified_memory_requests": len(rows),
            **({"reconstructed_memory_deliveries": 0} if configured else {}),
            "receipt_sha256": stats["receipt_sha256"], "units_sha256": stats["units_sha256"],
            "auditor_sha256": digest(Path(__file__)), "replay_sha256": digest(Path(replay.__file__)),
            "groups": len(selected), "valid": valid, "verified_grades": 2 * valid,
            "official_metrics": scores, "activities": activities}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    with redirect_stdout(sys.stderr):
        report = verify(options.run_dir, options.root)
    if options.output:
        with options.output.open("x") as stream:
            json.dump(report, stream, allow_nan=False)
    else:
        print(json.dumps(report, indent=2, allow_nan=False))
