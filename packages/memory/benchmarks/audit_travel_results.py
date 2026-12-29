"""离线核对旅行评估的提交、原生判分和模型交互回执。"""

import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from io import StringIO
import json
from math import isclose
from pathlib import Path
from statistics import fmean
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from auxiliary_models import AuxiliaryModels
from compare_screens import load_run
from evaluate import native
from evaluation_tiers import sample
from hy_memory_travel import METHOD as HY_MEMORY
from merge_memoryarena_shards import merge_travel
from official_memoryarena_travel import CANDIDATE, DELIVERY_CHECKPOINT, EXTERNAL_CONTEXTS, UPSTREAM, audit_agent_generation
from product_baseline import fingerprint
from product_report import group_interval, report
from replay_travel_screen import verify_plans
from smoke import digest
from travel_panels import DATA_PATH, ITINERARY_MANIFEST, ITINERARY_SEED, LEGACY_SEED, freeze_panel, itinerary_ids, usage_record
from travel_final_step import final_step_contract


def audit(root):
    """仅使用已完成的开发组。逐人 PS 与整组等权的 SPS 共用同一份行程划分。"""
    suite = json.loads(Path(__file__).with_name("product-v1.json").read_bytes())
    folder = root / "receipts"
    receipt = folder / "product-v1-travel-dev.json"
    result = report("travel", receipt, folder / "product-v1-travel-dev-audit.json", suite, root=root)
    doc = json.loads(receipt.read_bytes())
    p = doc["protocol"]
    panel = folder / "memoryarena-travel-panels-v1.json"
    upstream = root / "upstream/MemoryArena"
    git = ["git", "-C", str(upstream)]
    if (digest(receipt) != result["receipt_sha256"] or result["invalid"] or digest(panel) != p["panel"]
            or subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != p["upstream"]
            or subprocess.check_output([*git, "diff", "HEAD", "--name-only"])):
        raise ValueError("Expected verified complete travel receipts and official source")
    cases, split = freeze_panel(root / DATA_PATH, panel, LEGACY_SEED)
    selected = split["dev"]
    if p["groups"] != selected:
        raise ValueError("Different travel panel")
    sys.path.insert(0, str(upstream))
    from env.env_systems.travel_planner_env import data_loader, eval as official

    origins = itinerary_ids({key: cases[key] for key in selected})
    control, candidate = result["baseline"], result["candidate"]
    activity, scores = {}, {}
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        work = Path(tmp)
        rows, metrics, valid = merge_travel([doc], cases, selected, work)
        if rows != doc["rows"] or metrics != result["native_metrics"] or valid != result["valid"]:
            raise ValueError("Different travel grades or scores")
        for name in (control, candidate):
            logs = Path(p["raw_logs"]) / name
            activity[name] = verify_plans(logs, work, p, name, cases, set())
            # 官方评分只处理真值与提交的交集。逐组调用同一评分器，不改旅行者的原始顺序。
            scores[name] = {}
            for key in selected:
                data = [data_loader._convert_row(cases[key])]
                with patch.object(official, "load_travel_data", return_value=data):
                    scores[name][key] = official.evaluate(work / f"{name}-submission.jsonl")["sps"]
            if not isclose(fmean(scores[name].values()), metrics[name]["sps"]):
                raise ValueError("Group scores differ from official SPS")

    changes = defaultdict(list)
    for key in selected:
        changes[origins[key]].append(scores[candidate][key] - scores[control][key])
    diffs = [value for group in changes.values() for value in group]
    pairs = [(r["arms"][candidate]["correct"], r["arms"][control]["correct"]) for r in rows]
    return {
        "product": result, "auditor_sha256": digest(Path(__file__)), "activities": activity,
        "person": {"wins": sum(x > y for x, y in pairs), "losses": sum(x < y for x, y in pairs),
                   "both_pass": sum(x and y for x, y in pairs)},
        "sps_points": {"difference": fmean(diffs), "group_bootstrap_95": group_interval(changes),
                       "wins": sum(d > 0 for d in diffs), "losses": sum(d < 0 for d in diffs),
                       "ties": sum(d == 0 for d in diffs)},
    }


def audit_external(root, directory):
    """重评共享模型下的 Hy-Memory 原生开发配对，核对双方模型和工具步骤。"""
    run, summary_sha = load_run(directory)
    receipt = directory / "travel.json"
    receipt_sha = digest(receipt)
    doc = json.loads(receipt.read_bytes())
    protocol = doc["protocol"]
    raw_logs = directory / "travel-native-logs"
    cmd, _, _ = native("travel", root)
    upstream, dataset, panel_file = (Path(cmd[cmd.index(flag) + 1]) for flag in ("--upstream", "--dataset", "--panel"))
    probe = protocol.get("validation_probe")
    if probe:
        panel_file = panel_file.with_name(ITINERARY_MANIFEST)
    git = ["git", "-C", str(upstream)]
    stats = run["results"]["travel"]
    if (stats["receipt_sha256"] != receipt_sha or protocol["evaluation"]["commit"] != run["commit"]
            or Path(protocol["raw_logs"]).resolve() != raw_logs.resolve()
            or protocol["dataset"] != digest(dataset) or protocol["panel"] != digest(panel_file)
            or protocol["upstream"] != UPSTREAM
            or subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != UPSTREAM
            or subprocess.check_output([*git, "diff", "HEAD", "--name-only"])):
        raise ValueError("Travel results differ from the frozen source, panel or summary")
    cases, panel = freeze_panel(dataset, panel_file, ITINERARY_SEED if probe else LEGACY_SEED)
    split = "validation" if probe else "dev"
    args = argparse.Namespace(screen=run["tier"], rotation=run["rotation"], split=split, validation_probe=bool(probe))
    selected = sample(args, "travel", [
        (key, "travel", len(cases[key]["questions"]), len(json.dumps(cases[key]["questions"]))) for key in panel[split]
    ])
    if (protocol["split"] != split or protocol["groups"] != selected
            or any(protocol["screening"][key] != value for key, value in args.selection.items())):
        raise ValueError("Travel selection differs from the frozen screen")
    if probe:
        (group,) = selected
        itinerary = itinerary_ids({group: cases[group]})[group]
        run_sha = fingerprint(str(directory.resolve()))
        marker = usage_record(panel_file.parent, split).with_name(f"probe-{itinerary}")
        if probe != {"group": group, "itinerary": itinerary, "run_sha256": run_sha} or marker.read_text() != run_sha:
            raise ValueError("Travel validation probe does not match the itinerary reservation")
    if protocol.get("generation_gate") != run["runtime"].get("generation_gate"):
        raise ValueError("Travel gateway differs from the archived runtime")
    return {**verify_external_receipt(receipt, doc, cases, upstream, stats=stats), "summary_sha256": summary_sha}


def verify_external_receipt(receipt, doc, cases, upstream, *, stats=None):
    """Independently verify a completed native Hy-Memory receipt after checking its frozen scope."""
    directory = receipt.parent
    protocol = doc["protocol"]
    selected = protocol["groups"]
    raw_logs = directory / f"{receipt.stem}-native-logs"
    if Path(protocol["raw_logs"]).resolve() != raw_logs.resolve():
        raise ValueError("Travel raw logs differ from the receipt directory")
    deliveries = defaultdict(list)
    for row in doc["rows"]:
        deliveries[f"data_{row['case']}_{protocol['model']}_{CANDIDATE}"].append(row["delivery"])
    checkpoint = raw_logs / DELIVERY_CHECKPOINT
    if (digest(checkpoint) != doc["delivery_checkpoint_sha256"]
            or json.loads(checkpoint.read_bytes()) != {"protocol_sha256": fingerprint(protocol), "deliveries": deliveries}):
        raise ValueError("Travel delivery checkpoint differs")

    external = raw_logs / "hy-memory-receipt.json"
    manifest = directory / "auxiliary/manifest.json"
    worker = protocol["external_memory"]
    if (worker["method"] != HY_MEMORY or worker["model"] != protocol["model"]
            or worker.get("generation_gate") != protocol.get("generation_gate")
            or digest(external) != doc["external_memory_receipt"]["sha256"]
            or digest(manifest) != worker["auxiliary_manifest"]
            or worker["auxiliary_manifest"] != protocol["auxiliary_manifest"]):
        raise ValueError("Hy-Memory auxiliary or external receipt differs")
    external_doc = json.loads(external.read_bytes())
    models = json.loads(manifest.read_bytes())
    auxiliary = AuxiliaryModels(**models["configuration"])
    auxiliary.verify_catalog({"data": models["registered"]})
    external_calls = external_doc["generation"]
    if any(call["model"] != protocol["model"]
           or any(call[key] != value for key, value in worker["generation"].items()) for call in external_calls):
        raise ValueError("Hy-Memory generation differs from the frozen policy")

    sys.path.insert(0, str(upstream))
    if archives := doc.get("external_context_archives"):
        from env.env_systems.travel_planner_env.data_loader import _convert_row

        expected = {f"data_{key}_{protocol['model']}_{HY_MEMORY}": _convert_row(cases[key])["questions"]
                    for key in selected}
        if archives.keys() != expected.keys():
            raise ValueError("External Travel contexts do not cover the selected groups")
        for user, queries in expected.items():
            path = raw_logs / EXTERNAL_CONTEXTS / f"{fingerprint(user)}.json"
            record = json.loads(path.read_bytes())
            if (digest(path) != archives[user] or record["user_id"] != user
                    or [r["question_sha256"] for r in record["rounds"]] != [fingerprint(q["query"]) for q in queries]):
                raise ValueError("Archived external Travel context differs from the native requests")
    methods = HY_MEMORY, CANDIDATE
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        work = Path(tmp)
        activities = {
            name: verify_plans(raw_logs / name, work, protocol, name, cases, set(),
                               candidate_rows=doc["rows"] if name == CANDIDATE else None)
            for name in methods
        }
        rows, metrics, valid = merge_travel([doc], cases, selected, work, methods=methods)
    usage_sha = doc.get("resumed", {}).get("candidate_usage_sha256")
    if usage_sha is not None and activities[CANDIDATE].get("usage_sha256") != usage_sha:
        raise ValueError("Travel candidate usage differs from the restored checkpoint")
    if (rows != doc["rows"] or metrics != doc["official_metrics"] or valid != doc["jointly_valid"]
            or (stats is not None and valid != stats["valid"])):
        raise ValueError("Official Travel scores differ from the completed receipt")

    settings = protocol["generation"]["agent"]
    final_response = protocol.get("agent_final_response")
    if final_response and final_response != final_step_contract(protocol["max_steps"]):
        raise ValueError("Unknown Travel final-response ablation")
    gateway = {}
    for name in methods:
        log = raw_logs / f"{name}-gateway.jsonl"
        calls = [json.loads(line) for line in log.read_bytes().splitlines()]
        if calls != doc["generation_audit"][name]:
            raise ValueError("Travel gateway transcript differs from its receipt or settings")
        generation = audit_agent_generation(calls, settings, protocol["model"])
        if stats is not None and settings.get("retry_empty_stop") and generation != stats["native_generation"][name]:
            raise ValueError("Travel generation counts differ from the archived summary")
        if protocol.get("generation_gate") and any(
            not 0 <= call["admission_ms"] <= call["elapsed_ms"] for call in calls
        ):
            raise ValueError("Travel generation admission time differs from the gateway receipt")
        verified = 0
        prior = None
        expected_final = set()
        if final_response:
            step = 0
            for group in selected:
                plan = json.loads((raw_logs / name / f"generated_plan_{group}.json").read_bytes())
                for turn in plan["scratchpads"]:
                    step += turn["total_steps"]
                    if turn["total_steps"] == final_response["step"]:
                        expected_final.add(step)
        for call in calls:
            if bool(call.get("final_response")) != (verified + 1 in expected_final) or (
                call.get("final_response") and call.get("tool_calls")
            ):
                raise ValueError("Travel final-response step differs from the native trajectory")
            if call["attempt"] == 2:
                if prior is None or prior["request_sha256"] != call["request_sha256"]:
                    raise ValueError("Unmatched Travel gateway retry")
            elif call["attempt"] != 1 or prior is not None:
                raise ValueError("Missing matching Travel gateway retry")
            if call["verified_response"] and call["response_model"] == protocol["model"]:
                verified += 1
                prior = None
            elif call["attempt"] == 1 and "error" in call and call.get("http_status", 503) in {502, 503, 504}:
                prior = call
            else:
                raise ValueError("Unverified Travel gateway response")
        if prior or verified != activities[name]["steps"]:
            raise ValueError("Travel gateway responses do not match the native steps")
        reasons = Counter(call["finish_reason"] for call in calls if call.get("finish_reason") is not None)
        gateway[name] = {"requests": len(calls), "verified": verified, "sha256": digest(log),
                         "finish_reasons": dict(reasons), "without_finish_reason": len(calls) - sum(reasons.values())}
        if settings.get("retry_empty_stop"):
            gateway[name]["empty_stop_retries"] = generation["empty_stop_retries"]
        if settings.get("retry_empty_length"):
            gateway[name]["empty_length_retries"] = generation["empty_length_retries"]
        if final_response:
            gateway[name]["final_response_steps"] = len(expected_final)
    return {"receipt_sha256": digest(receipt), "groups": selected,
            "valid": valid, "verified_grades": 2 * valid, "official_metrics": metrics,
            "gateway": gateway, "activities": activities, "agent": settings,
            "auxiliary_roles": {HY_MEMORY: sorted(auxiliary.verified_roles(external_doc["auxiliary"])),
                                CANDIDATE: sorted(auxiliary.verified_roles(doc["auxiliary_audit"]))}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--run-dir", type=Path, help="Completed shared-auxiliary Hy-Memory development run")
    args = parser.parse_args()
    result = audit_external(args.root, args.run_dir) if args.run_dir else audit(args.root)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
