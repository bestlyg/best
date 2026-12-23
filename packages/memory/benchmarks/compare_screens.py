"""逐题比较同一开发批次的两次候选运行。只读原件，不再次调用模型。"""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import fmean
import subprocess
from tempfile import TemporaryDirectory

from best_memory import TextSpan
from evaluate import DIALOGUE, INTERACTIVE, MAB, coverage, native, verify_runtime
from evaluation_tiers import DEVELOPMENT, TIERS, summarize, valid_arm
from official_memoryagentbench import CONTINUOUS_METRICS
from product_baseline import (
    EVIDENCE_PROFILES, PAIR_EVENTS, PAIRED_EVIDENCE, PRODUCT, SESSION_ORDER, SESSION_TIMELINE, TRAVEL_EVIDENCE, TRAVEL_FIELDS,
    TRAVEL_FIELD_PROJECTIONS, TRAVEL_ROLES,
    WINDOW_SELECTORS, fingerprint, frozen_settings,
    WINDOW_ABLATIONS, verify_windows,
)
from product_report import group_interval, recall_timings, travel_clusters


def load_run(directory, *, evidence_only=False):
    """只接受已结算的对应开发批次。原生错误保留在题目中，进程失败不能默默跳过。"""
    raw = (directory / "summary.json").read_bytes()
    run = json.loads(raw)
    if (run["tier"] not in DEVELOPMENT or run["phase"] != "development" or run["formal"]
            or run["evidence_only"] != evidence_only
            or run["failures"] or set(run["panels"]) != set(run["results"])
            or len(run["results"]) != len(run["panels"]) or not run["results"]):
        raise ValueError("Expected a completed development run")
    return run, sha256(raw).hexdigest()


def read_panel(directory, run, panel, arms):
    """使用运行器原本的汇总函数，重新绑定原件、选择清单、两臂和对照历史。"""
    path = directory / f"{panel}.json"
    stats = summarize(path, *arms)
    raw = path.read_bytes()
    doc = json.loads(raw)
    protocol = doc["protocol"]
    contract = protocol["evaluation"]
    selection = protocol["screening"]
    if contract["config"].get("candidate"):
        from configured_candidate import assembly_stats

        stats.update(assembly_stats(doc))
    if panel in MAB and protocol.get("auxiliary_manifest"):
        from auxiliary_models import auxiliary_receipt_summary

        _, stats["auxiliary_receipts"] = auxiliary_receipt_summary(directory / "auxiliary/manifest.json", doc, arms[1])
    if protocol.get("agentmemory", {}).get("shared_runtime"):
        from factcon_agentmemory import receipt_summary

        stats["baseline_auxiliary_receipts"] = receipt_summary(directory, doc)
    if (stats != {k: v for k, v in run["results"][panel].items() if k != "elapsed_seconds"}
            or sha256(raw).hexdigest() != stats["receipt_sha256"] or stats["panel"] != panel
            or stats["tier"] != run["tier"] or stats["rotation"] != run["rotation"]
            or contract["commit"] != run["commit"] or fingerprint(contract["config"]) != contract["config_sha256"]
            or selection.get("evidence_only")
            or selection.get("development_mode") != run.get("runtime", {}).get("development_mode")
            or selection["initial_state"] != ("pre-recall-snapshot" if selection.get("development_mode") == "compare"
                                               else "empty")):
        raise ValueError("Receipt does not match the run summary or SDK configuration")
    if "runtime" in run:
        verify_runtime(panel, protocol, run["runtime"])
    if stats["failed"] and (selection["method"] == "continuous-prefix" or panel == "travel"):
        raise ValueError("Cannot compare a broken online sequence or incomplete group")
    return doc, stats


def omitted_controls(directory, run, panels, root):
    """开发轮只能整项隔离缺少有效对照的固定历史面板，不能筛掉不利题、换序或拆开连续任务。"""
    if panels == run["panels"]:
        return {}
    if (not panels or not set(run["panels"]) <= set((*DIALOGUE, *MAB))
            or panels != [p for p in run["panels"] if p in panels]):
        raise ValueError("Expected the original fixed-history panel order")
    omitted = {}
    for panel in run["panels"]:
        if panel not in panels:
            arms = native(panel, root)[2]
            doc, stats = read_panel(directory, run, panel, arms)
            missing = sum(not valid_arm(row["arms"][arms[0]]) for row in doc["rows"])
            if not missing:
                raise ValueError("Cannot omit a complete control")
            omitted[panel] = {"failed_controls": missing, "attempted": stats["attempted"],
                              "receipt_sha256": stats["receipt_sha256"]}
    return omitted


def verify_remainder(left, right):
    """原序、版本与整段坐标必须保留。新窗口只能追加到完整交付之后。"""
    original = left["evidence"]
    if (right["evidence"][:len(original)] != original
            or any(left["evidence_ranges"][k] != right["evidence_ranges"][k] for k in original)):
        raise ValueError("Remainder windows displaced original evidence")


def delivery_change(panel, candidate, a, b):
    """按最早变化的位置分组。旧回执没有摘要时不能据相同来源推断交付相同。"""
    if panel == "persona":
        left, right = a.get("delivery"), b.get("delivery")
        if not left or not right:
            return "unrecorded"
        if left["selected_sha256"] != right["selected_sha256"]:
            return "selection"
        if left["ordered_sha256"] != right["ordered_sha256"]:
            return "order"
    else:
        left, right = a["arms"][candidate], b["arms"][candidate]
        if left["evidence_ranges"] != right["evidence_ranges"]:
            return "selection"
        if left["evidence"] != right["evidence"]:
            return "order"
    if left["context_sha256"] != right["context_sha256"]:
        return "rendering"
    return "unchanged"


def verify_timeline_delivery(original, ordered):
    """核对实际交付对应推荐版原选材按观察时间得到的完整渲染。"""
    if (not original.get("selection_sha256") or original["selection_sha256"] != ordered.get("selection_sha256")
            or original["evidence_ranges"] != ordered["evidence_ranges"]
            or original["timeline_delivery_sha256"] != fingerprint([ordered["evidence"], ordered["context_sha256"]])):
        raise ValueError("Expected the original evidence in chronological order")


def travel_delivery_audit(before, after, *, plugin=None):
    """区分相同历史上的选材与复序。分叉后的交互只参与原生计分。"""
    divergence = {}
    counts = {"unchanged": 0, "order": 0, "selection": 0, "different_history": 0}
    if plugin == TRAVEL_ROLES:
        counts["rendering"] = 0
    for a, b in zip(before, after, strict=True):
        case, index = a["case"], a["index"]
        x, y = a["delivery"], b["delivery"]
        if x["question_sha256"] != y["question_sha256"]:
            raise ValueError("Different travel question")
        for record in (x, y):
            order = record["order"]
            if (record["history_size"] != index or len(set(order)) != len(order)
                    or any(type(i) is not int or not 0 <= i < index for i in order)):
                raise ValueError("Invalid travel history references")
        if plugin is None and y["order"] != sorted(y["order"]):
            raise ValueError("Travel experiment did not restore source order")
        if x["history_sha256"] != y["history_sha256"]:
            if index == 1:
                raise ValueError("Different initial travel plan")
            divergence.setdefault(case, index)
            counts["different_history"] += 1
            continue
        changed = (set(x["order"]) != set(y["order"])
                   or sorted(x["ranges"]) != sorted(y["ranges"]))
        if plugin not in TRAVEL_FIELD_PROJECTIONS and (x["ranges"] or y["ranges"]):
            raise ValueError("Only the field experiment changes travel ranges")
        if case in divergence or changed != (x["selection_sha256"] != y["selection_sha256"]):
            raise ValueError("Travel selection or history chain is inconsistent")
        if changed:
            if plugin not in TRAVEL_EVIDENCE or plugin == "session.compose":
                raise ValueError("Fixed selection changed on shared history")
            counts["selection"] += 1
        elif x["order"] != y["order"]:
            counts["order"] += 1
        elif x["context_sha256"] != y["context_sha256"]:
            if plugin != TRAVEL_ROLES:
                raise ValueError("Different travel rendering without a change in order")
            counts["rendering"] += 1
        else:
            counts["unchanged"] += 1
    return {**counts, "first_different_history": divergence}


def renumber_tool_ids(history):
    """仅在诊断副本上按首次出现顺序重编号，保留调用与结果之间的引用关系。"""
    copy = deepcopy(history)
    ids = {}
    for message in copy:
        for call in message.get("tool_calls", ()):
            if "id" in call:
                call["id"] = ids.setdefault(call["id"], len(ids))
        if "tool_call_id" in message:
            message["tool_call_id"] = ids.setdefault(message["tool_call_id"], len(ids))
    return copy


def online_trajectory(panel, before, after):
    """按整条原生轨迹定位首次分叉。第 i 题的输出只影响第 i+1 题及以后。"""
    first = first_non_id = None
    changes = Counter()
    for position, (left, right) in enumerate(zip(before, after, strict=True), 1):
        a, b = (row["arms"]["best_memory"] for row in (left, right))
        histories = [row["traces"]["best_memory"] if panel == "os" else arm["history"]
                     for row, arm in ((left, a), (right, b))]
        starts = [h[:next((j for j, m in enumerate(h) if m["role"] == "assistant"), len(h))]
                  for h in histories]
        if starts[0] != starts[1]:
            raise ValueError("Different native initial messages for the same task")
        if a["initial_messages_sha"] != b["initial_messages_sha"]:
            changes["injection"] += 1
            if not first:
                changes["shared_history_injection"] += 1
        if histories[0] == histories[1]:
            continue
        # ID 即使只是重命名，也属于实际输入。禁止用归一化结果复用对照或判定同一历史。
        ids_only = renumber_tool_ids(histories[0]) == renumber_tool_ids(histories[1])
        changes["tool_ids_only" if ids_only else "other"] += 1
        if position < len(before):
            first = first or position + 1
            if not ids_only:
                first_non_id = first_non_id or position + 1
    return {"first_different_history": first, "first_difference_beyond_ids": first_non_id,
            "shared_prefix_requests": first - 1 if first else len(before),
            "changed_injections": changes["injection"],
            "changed_injections_on_shared_prefix": changes["shared_history_injection"],
            "trajectories_differ_only_in_tool_ids": changes["tool_ids_only"],
            "trajectories_differ_beyond_ids": changes["other"]}


def paired(panel, arms, old, new, *, root=Path.home() / "best-memory-eval", session_order=False, pairs=False,
           evidence_plugin=None):
    """固定两轮共有的有效题，逐题比较候选。在线前缀作为一条序列，旅行保留整组指标。"""
    (left, before), (right, after) = old, new
    p, q = left["protocol"], right["protocol"]
    shared = ("control_sha256", "control_history_sha256", "units_sha256", "plans")
    experiment = session_order or pairs or evidence_plugin is not None
    fields = (evidence_plugin == TRAVEL_ROLES and panel == "travel"
              and p["evaluation"]["config"]["profile"] == EVIDENCE_PROFILES[TRAVEL_FIELDS])
    if experiment:
        # 一次只更换一个 SDK 插件。对照必须来自指定原件，成对选材仅用于带关联标识的轨迹。
        if ((pairs and p["screening"]["method"] != "continuous-prefix")
                or (evidence_plugin and (panel not in (*DIALOGUE, *MAB, *INTERACTIVE, "travel")
                                         or (panel == "travel" and evidence_plugin not in TRAVEL_EVIDENCE)
                                         or evidence_plugin not in PAIRED_EVIDENCE.values()))
                or p["evaluation"]["config"] != frozen_settings(evidence_plugin=TRAVEL_FIELDS if fields else None)
                or q["evaluation"]["config"] != frozen_settings(session_order=session_order, pairs=pairs,
                                                               evidence_plugin=evidence_plugin)
                or p["evaluation"]["commit"] != q["evaluation"]["commit"]
                or q["screening"]["control_receipt_sha256"] != (
                    p["screening"]["control_receipt_sha256"] if fields else before["receipt_sha256"]
                )
                or after["reused"] != before["attempted"]):
            raise ValueError("Expected a single SDK experiment on the original control")
    elif p["evaluation"]["config"] != q["evaluation"]["config"]:
        raise ValueError("Different SDK configuration")
    if (any(before.get(k) != after.get(k) for k in shared) or p.get("primary_metric") != q.get("primary_metric")):
        raise ValueError("Different controls, history, selection, configuration or scoring")
    if evidence_plugin in WINDOW_SELECTORS:
        search = next(b["options"] for b in q["evaluation"]["config"]["sdk"]["bindings"] if b["name"] == "search")
    online = p["screening"]["method"] == "continuous-prefix"
    if panel == "travel":
        if (p["dataset"] != q["dataset"] or p["groups"] != q["groups"]
                or p["groups"] != p["screening"]["units"]):
            raise ValueError("Different travel inputs")
        origins = travel_clusters(root, p)
    metric = p.get("primary_metric", "traveler_pass_rate" if panel == "travel" else "accuracy")
    field = "score" if metric in CONTINUOUS_METRICS else "correct"
    control, candidate = arms
    deltas = defaultdict(list)
    delivery = defaultdict(Counter)
    scores = []
    for a, b in zip(left["rows"], right["rows"], strict=True):
        if (any(a.get(k) != b.get(k) for k in ("case", "index", "arm_order"))
                or a["arms"][control] != b["arms"][control]):
            raise ValueError("Changed case, execution order or control observation")
        if evidence_plugin and not online and panel != "travel":
            # 只有显式窗口实验可把同一来源缩小为原文中的有序区间。两侧仍须独立重建渲染。
            left_arm, right_arm = a["arms"][candidate], b["arms"][candidate]
            if evidence_plugin == SESSION_TIMELINE:
                if all(arm.get("selection_sha256") for arm in (left_arm, right_arm)) or all(
                        valid_arm(arm) for arm in (left_arm, right_arm)):
                    verify_timeline_delivery(left_arm, right_arm)
            if evidence_plugin == "session.compose":
                if any(valid_arm(arm) and not arm.get("selection_sha256") for arm in (left_arm, right_arm)):
                    raise ValueError("Missing selection for contiguous delivery")
                if "selection_sha256" in left_arm and "selection_sha256" in right_arm and (
                        left_arm["selection_sha256"] != right_arm["selection_sha256"]
                        or left_arm["evidence_ranges"] != right_arm["evidence_ranges"]):
                    raise ValueError("Contiguous delivery changed selection")
            if all("evidence" in arm for arm in (left_arm, right_arm)):
                lhs, rhs = left_arm["evidence"], right_arm["evidence"]
                if evidence_plugin == "remainder.compose":
                    verify_remainder(left_arm, right_arm)
                common = set(lhs) & set(rhs)
                for k in common:
                    old_ranges = left_arm["evidence_ranges"][k]
                    new_ranges = right_arm["evidence_ranges"][k]
                    if old_ranges == new_ranges:
                        continue
                    if evidence_plugin not in WINDOW_SELECTORS or len(old_ranges) != 1 or old_ranges[0][0] != 0:
                        raise ValueError("SDK experiment changed shared evidence ranges")
                    verify_windows(tuple(TextSpan(a, b) for a, b in new_ranges), old_ranges[0][1],
                                   search["span_chars"], search["max_spans_per_ref"])
                if evidence_plugin == "density.compose" and (
                        lhs[:1] != rhs[:1] or [k for k in lhs if k in common] != [k for k in rhs if k in common]):
                    raise ValueError("Density composition changed the lead hit or shared rank")
        # 即便后面的回答或裁判失败，也不能忽略已发生的选材差异。
        if session_order and panel in ("persona", *DIALOGUE, *MAB):
            lhs, rhs = (row if panel == "persona" else row["arms"][candidate] for row in (a, b))
            for row, record in ((a, lhs), (b, rhs)):
                delivered = record.get("delivery") is not None if panel == "persona" else "evidence" in record
                if (delivered != bool(record.get("selection_sha256"))
                        or (not delivered and valid_arm(row["arms"][candidate]))):
                    raise ValueError("Session ordering requires verified selections")
            if lhs.get("selection_sha256") and rhs.get("selection_sha256"):
                actual = rhs["delivery"] if panel == "persona" else rhs
                order = actual["ordered_sha256"] if panel == "persona" else actual["evidence"]
                if (lhs["selection_sha256"] != rhs["selection_sha256"]
                        or delivery_change(panel, candidate, a, b) not in ("order", "unchanged")
                        or lhs.get("session_delivery_sha256") != fingerprint([order, actual["context_sha256"]])):
                    raise ValueError("Expected the original selection in its exact session slots and rendering")
        if not all(valid_arm(x) for row in (a, b) for x in row["arms"].values()):
            continue
        x, y = (row["arms"][candidate][field] for row in (a, b))
        group = "sequence" if online else a["case"]
        if panel in MAB:
            group = group.split(":", 1)[0]
        elif panel == "travel":
            group = origins[group]
        deltas[group].append(y - x)
        scores.append((x, y))
        if panel in ("persona", *DIALOGUE, *MAB):
            change = delivery_change(panel, candidate, a, b)
            group_stats = delivery[change]
            group_stats.update(pairs=1, improved=int(y > x), regressed=int(y < x))
            if change != "unrecorded":
                answer_changed = a["arms"][candidate]["answer"] != b["arms"][candidate]["answer"]
                group_stats.update(answer_changed=int(answer_changed),
                                   score_changed_same_answer=int(not answer_changed and y != x))
    if not scores:
        raise ValueError("No jointly valid candidates on the same control")
    result = {k: before[k] for k in ("units_sha256", "control_sha256", "control_history_sha256", "attempted")}
    result.update(metric=metric, candidate=candidate, control=control, valid=len(scores),
                  excluded=before["attempted"] - len(scores), groups=len(deltas),
                  config_sha256=p["evaluation"]["config_sha256"],
                  improved=sum(y > x for x, y in scores), regressed=sum(y < x for x, y in scores),
                  difference=fmean(y - x for x, y in scores), group_bootstrap_95=group_interval(deltas))
    if delivery:
        result["delivery"] = dict(delivery)
    if online:
        result["trajectory"] = online_trajectory(panel, left["rows"], right["rows"])
    if experiment:
        result["before_config_sha256"] = result.pop("config_sha256")
        result["after_config_sha256"] = q["evaluation"]["config_sha256"]
        fixed = session_order or evidence_plugin in ("session.compose", SESSION_TIMELINE)
        result["comparison"] = ("interactive-trajectory" if not delivery else
                                "fixed-selection" if fixed else "evidence-selection")
        if fields:
            result["comparison"] = "source-role-rendering"
    if panel == "travel":
        result.update(group_unit="itinerary", valid_task_groups=len(origins))
        if session_order or evidence_plugin:
            result["trajectory"] = travel_delivery_audit(left["rows"], right["rows"], plugin=evidence_plugin)
    for i, (side, stats) in enumerate((("before", before), ("after", after))):
        result[side] = {"score": fmean(pair[i] for pair in scores), "failed_pairs": stats["failed"],
                        "receipt_sha256": stats["receipt_sha256"], "reused": stats["reused"],
                        "saved_calls": stats["saved_calls"]}
        if panel == "travel":
            result[side]["native_metrics"] = stats["native_metrics"][candidate]
    return result


def replay_native(panel, directory, root, *, evidence_only=False):
    """在原生 Python 环境中重放判分或注入。仅传递离线依赖，不传模型凭据和服务地址。"""
    cmd, pythonpath, _ = native(panel, root)
    env = dict(PATH=os.environ["PATH"], PYTHONPATH=pythonpath, PYTHONDONTWRITEBYTECODE="1",
               PYTHONHASHSEED="0", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", TOKENIZERS_PARALLELISM="false",
               NLTK_DATA=str(root / "nltk-memoryagentbench"), TIKTOKEN_CACHE_DIR=str(root / "assets/tiktoken"))
    if panel in (*DIALOGUE, *MAB):
        script = ["benchmarks/replay_screen_grades.py", "--panel", panel]
        if evidence_only:
            script.append("--evidence-only")
    elif panel == "persona":
        script = ["benchmarks/replay_persona.py"]
    elif panel == "travel":
        script = ["benchmarks/replay_travel_screen.py"]
    else:
        script = ["benchmarks/replay_product_history.py", panel]
    with TemporaryDirectory() as temp:
        output = Path(temp) / "audit.json"
        subprocess.run([cmd[0], *script, "--run-dir", directory,
                        "--root", root, "--output", output], check=True, env=env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        return json.loads(output.read_bytes())


def replay_same_history(panel, directory, root, summary_sha, result):
    """确认每次注入都对应本轮相同历史的重放。"""
    audit = replay_native(panel, directory, root)
    if (audit["summary_sha256"] != summary_sha or audit["receipt_sha256"] != result["after"]["receipt_sha256"]
            or audit["same_history"]["verified"] != result["attempted"] or audit["valid"] != result["valid"]):
        raise ValueError("Online replay does not match the paired run")
    return {**audit["same_history"], "auditor_sha256": audit["auditor_sha256"]}


def message_changes(before, after):
    """逐题核对同一组可定位标注。命中数相同时也可能有一条新增、一条丢失。"""
    if before.keys() != after.keys():
        raise ValueError("Different eligible question identities")
    messages, questions = defaultdict(list), defaultdict(list)
    for key, (gold, left) in before.items():
        marked, right = after[key]
        if gold != marked:
            raise ValueError("Different marked messages")
        messages[key[0]].extend((ref in right) - (ref in left) for ref in gold)
        questions[key[0]].append((right == gold) - (left == gold))
    result = {}
    for name, groups in (("full_messages", messages), ("complete_questions", questions)):
        counts = Counter(change for values in groups.values() for change in values)
        result[name] = {"groups": len(groups), "eligible": sum(counts.values()), "improved": counts[1],
                        "regressed": counts[-1], "ties": counts[0], "group_bootstrap_95": group_interval(groups)}
    return result


def contiguous_delivery(panel, data, before, after):
    """从原始历史逐条切出已选的连续段，独立复核组装器的段边界、段内顺序和段间优先级。"""
    from omni_dialogue import cases

    wanted = {row["case"] for row in before}
    histories = {case: h for case, h, _ in cases(panel, json.loads(data.read_bytes())) if case in wanted}
    counts = Counter(requests=len(before), adjacent=0, already_together=0, reversed=0, changed=0)
    for a, b in zip(before, after, strict=True):
        x, y = (r["arms"][PRODUCT] for r in (a, b))
        if ((a["case"], a["index"]) != (b["case"], b["index"])
                or x["selection_sha256"] != y["selection_sha256"] or x["evidence_ranges"] != y["evidence_ranges"]):
            raise ValueError("Changed question or evidence in contiguous delivery")
        rank = {ref: i for i, ref in enumerate(x["evidence"])}
        blocks = []
        last = None
        for session, ref, *_ in histories[a["case"]]:
            if ref not in rank:
                last = None
                continue
            if last is not None and last[0] == session:
                distance = rank[ref] - rank[last[1]]
                counts.update(adjacent=1, already_together=int(distance == 1), reversed=int(distance < 0))
                blocks[-1].append(ref)
            else:
                blocks.append([ref])
            last = session, ref
        blocks.sort(key=lambda block: min(rank[ref] for ref in block))
        if y["evidence"] != [ref for block in blocks for ref in block]:
            raise ValueError("Unexpected grouping of contiguous dialogue messages")
        counts["changed"] += x["evidence"] != y["evidence"]
    return dict(counts)


def window_changes(before, after):
    """核对窗口策略改变后，旧选材的原文是否仍完整保留。合并后的区间按覆盖关系计数。"""
    totals = Counter()
    for a, b in zip(before, after, strict=True):
        if (a["case"], a["index"]) != (b["case"], b["index"]):
            raise ValueError("Changed window comparison input")
        left, right = (row["arms"][PRODUCT] for row in (a, b))
        old, new = left["evidence_ranges"], right["evidence_ranges"]
        lost = extended = 0
        for ref, ranges in old.items():
            current = new.get(ref, ())
            missing = sum(not any(i <= start < end <= j for i, j in current) for start, end in ranges)
            lost += missing
            extended += not missing and current != ranges
        totals.update(requests=1, changed=left["context_sha256"] != right["context_sha256"],
                      changed_order=left["evidence"] != right["evidence"], missing_ranges=lost,
                      affected_requests=bool(lost), old_ranges=sum(map(len, old.values())), extended_refs=extended,
                      before_chars=left["context_chars"], after_chars=right["context_chars"])
    return dict(totals)


def compare_evidence(before, after, panels=None, *, root=Path.home() / "best-memory-eval"):
    """复核固定历史的离线证据。整批运行时和题单必须一致，仅允许替换一个登记的 SDK 插件。"""
    a, first = load_run(before, evidence_only=True)
    b, second = load_run(after, evidence_only=True)
    profile = b["runtime"]["evaluation"]["config"]["profile"]
    baseline = a["runtime"]["evaluation"]["config"]["profile"]
    if baseline != PRODUCT and (PAIRED_EVIDENCE.get(baseline), PAIRED_EVIDENCE.get(profile)) not in WINDOW_ABLATIONS:
        raise ValueError("Expected a registered single-factor comparison")
    keys = panels or a["panels"]
    if (profile not in PAIRED_EVIDENCE or any(a[k] != b[k] for k in ("commit", "tier", "rotation", "jobs", "panels"))
            or len(set(keys)) != len(keys) or not set(keys) <= set(a["panels"]) & set((*DIALOGUE, *MAB))):
        raise ValueError("Expected matched offline fixed-history runs")
    report = {"formal": False, "evidence_only": True, "commit": a["commit"], "tier": a["tier"],
              "rotation": a["rotation"], "experiment": profile, "summary_sha256": [first, second], "panels": {}}
    if baseline != PRODUCT:
        report["baseline"] = baseline
    for panel in keys:
        cmd = native(panel, root)[0]
        data = Path(cmd[cmd.index("--dataset") + 1])
        pool = Path(cmd[cmd.index("--panels") + 1])
        inputs, hits, results = [], [], {}
        grouped = []
        for name, directory, run, plugin in (("before", before, a, PAIRED_EVIDENCE.get(baseline)),
                                             ("after", after, b, PAIRED_EVIDENCE[profile])):
            path = directory / f"{panel}.json"
            marked = {}
            stats = (coverage(path, data, pool, message_hits=marked) if panel in DIALOGUE
                     else replay_native(panel, directory, root, evidence_only=True))
            raw = path.read_bytes()
            doc = json.loads(raw)
            p = doc["protocol"]
            verify_runtime(panel, p, run["runtime"])
            if (stats != {k: v for k, v in run["results"][panel].items() if k != "elapsed_seconds"}
                    or stats["receipt_sha256"] != sha256(raw).hexdigest()
                    or p["evaluation"]["config"] != frozen_settings(evidence_plugin=plugin)
                    or p["evaluation"]["commit"] != run["commit"] or p["screening"]["initial_state"] != "empty"
                    or (stats["panel"], stats["tier"], p["screening"]["rotation"]) != (panel, run["tier"], run["rotation"])):
                raise ValueError("Offline evidence differs from the run summary or frozen configuration")
            inputs.append({k: v for k, v in p.items() if k != "evaluation"})
            grouped.append(doc["rows"])
            hits.append(marked)
            results[name] = dict(stats, recall_ms=recall_timings(panel, doc, PRODUCT, candidate=True))
        if inputs[0] != inputs[1]:
            raise ValueError("Different offline protocol or history")
        if PAIRED_EVIDENCE[profile] == "remainder.compose":
            for x, y in zip(*grouped, strict=True):
                verify_remainder(x["arms"][PRODUCT], y["arms"][PRODUCT])
        if baseline != PRODUCT:
            results["windows"] = window_changes(*grouped)
        if panel in DIALOGUE:
            if PAIRED_EVIDENCE[profile] == "session.compose":
                results["contiguous"] = contiguous_delivery(panel, data, *grouped)
            if PAIRED_EVIDENCE[profile] == SESSION_TIMELINE:
                changes = Counter()
                for x, y in zip(*grouped, strict=True):
                    verify_timeline_delivery(x["arms"][PRODUCT], y["arms"][PRODUCT])
                    changes[delivery_change(panel, PRODUCT, x, y)] += 1
                results["timeline"] = dict(changes)
            results.update(message_changes(*hits))
        else:
            # 对原生分块仅报告实际交付变化。参考答案和判分不能用于定义离线命中。
            changes = Counter()
            for x, y in zip(*grouped, strict=True):
                if (x["case"], x["index"]) != (y["case"], y["index"]):
                    raise ValueError("Different native question order")
                left, right = (row["arms"][PRODUCT] for row in (x, y))
                changes[delivery_change(panel, PRODUCT, x, y)] += 1
                changes["added_refs"] += len(set(right["evidence"]) - set(left["evidence"]))
                changes["lost_refs"] += len(set(left["evidence"]) - set(right["evidence"]))
                changes["before_chars"] += left["context_chars"]
                changes["after_chars"] += right["context_chars"]
            results["delivery"] = changes
        report["panels"][panel] = results
    return report


def compare(before, after, panels=None, *, root=Path.home() / "best-memory-eval"):
    """默认逐项核对全部面板。局部复跑必须显式指定范围，不自动取交集或合并不同指标。"""
    a, first = load_run(before)
    b, second = load_run(after)
    if (a["tier"], a["rotation"]) != (b["tier"], b["rotation"]):
        raise ValueError("Different development tier or rotation")
    if not panels and set(a["panels"]) != set(b["panels"]):
        raise ValueError("Specify panels for a partial rerun")
    keys = panels or a["panels"]
    if len(keys) != len(set(keys)) or set(keys) - (set(a["panels"]) & set(b["panels"]) & set(TIERS[a["tier"]])):
        raise ValueError("Invalid panel selection")
    report = {"formal": False, "tier": a["tier"], "rotation": a["rotation"],
              "before": {"commit": a["commit"], "summary_sha256": first},
              "after": {"commit": b["commit"], "summary_sha256": second}, "panels": {}}
    experiment = None
    if "paired_summary_sha256" in b:
        if "runtime" not in a or "runtime" not in b:
            raise ValueError("Missing frozen experiment runtime")
        # 两个旅行实验分别复用同一个原生对照，允许直接比较字段组与角色标注。
        experiment = b["runtime"]["evaluation"]["config"]["profile"]
        siblings = (keys == ["travel"] and experiment == EVIDENCE_PROFILES[TRAVEL_ROLES]
                    and a["runtime"]["evaluation"]["config"]["profile"] == EVIDENCE_PROFILES[TRAVEL_FIELDS]
                    and a.get("paired_summary_sha256") == b["paired_summary_sha256"])
        if ((not siblings and b["paired_summary_sha256"] != first)
                or a["jobs"] != b["jobs"] or a["commit"] != b["commit"]):
            raise ValueError("Different experiment baseline or schedule")
        omitted = omitted_controls(before, a, b["panels"], root)
        if omitted != b.get("omitted_controls", {}) or (omitted and keys != b["panels"]):
            raise ValueError("Different incomplete controls or partial recovery")
        if omitted:
            report["omitted_controls"] = omitted
        if experiment not in (SESSION_ORDER, PAIR_EVENTS, *PAIRED_EVIDENCE):
            raise ValueError("Unknown SDK experiment")
        report["experiment"] = experiment
    for key in keys:
        arms = native(key, root)[2]
        result = paired(key, arms, read_panel(before, a, key, arms), read_panel(after, b, key, arms),
                        root=root, session_order=experiment == SESSION_ORDER, pairs=experiment == PAIR_EVENTS,
                        evidence_plugin=PAIRED_EVIDENCE.get(experiment))
        if ((experiment == SESSION_ORDER and key in INTERACTIVE)
                or (key == "travel" and experiment in (SESSION_ORDER, *PAIRED_EVIDENCE))):
            result["trajectory"]["same_history"] = replay_same_history(key, after, root, second, result)
        if experiment == PAIR_EVENTS or (experiment in PAIRED_EVIDENCE and key in INTERACTIVE):
            audit = replay_native(key, after, root)
            if (audit["summary_sha256"] != second or audit["receipt_sha256"] != result["after"]["receipt_sha256"]
                    or audit["injections"] != result["attempted"] or audit["valid"] != result["valid"]):
                raise ValueError("SDK injection replay differs from the online run")
            result["trajectory"]["verified_injections"] = audit["injections"]
        report["panels"][key] = result
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--panels", nargs="+", choices=TIERS["quick"])
    parser.add_argument("--evidence-only", action="store_true", help="Compare offline dialogue or MemoryAgentBench evidence")
    args = parser.parse_args()
    run = compare_evidence if args.evidence_only else compare
    print(json.dumps(run(args.before, args.after, args.panels, root=args.root), indent=2, allow_nan=False))
