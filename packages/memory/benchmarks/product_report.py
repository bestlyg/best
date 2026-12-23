"""汇总原生复核通过的冻结产品开发轮，旅行按官方输入的起始行程聚类。"""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import ceil, isclose, isfinite
from pathlib import Path
import random
from statistics import fmean, median

from product_baseline import fingerprint


def group_interval(deltas):
    """按完整历史、文档或环境抽样，保留原始组大小对逐题均值的影响。"""
    if len(deltas) < 2:
        return None
    units = [(sum(values), len(values)) for _, values in sorted(deltas.items())]
    rng = random.Random(20261213)
    samples = []
    for _ in range(10000):
        draws = rng.choices(units, k=len(units))
        samples.append(sum(d for d, _ in draws) / sum(n for _, n in draws))
    samples.sort()
    return [samples[249], samples[9749]]


def timings(values):
    """只统计实际存在的召回样本。公开上下文回放没有在线搜索延迟。"""
    if not values:
        return None
    if not all(isfinite(x) and x >= 0 for x in values):
        raise ValueError("Invalid latency")
    ordered = sorted(values)
    return {"n": len(values), "p50": median(ordered), "p95": ordered[ceil(len(values) * .95) - 1],
            "p99": ordered[ceil(len(values) * .99) - 1]}


def recall_timings(panel, doc, name, *, candidate):
    """按原生入口的记录位置取延迟，逐调用统计，统一换算为毫秒。"""
    if candidate and panel == "persona":
        elapsed = [row["recall_seconds"] * 1000 for row in doc["rows"]]
    elif candidate and panel == "travel":
        elapsed = doc["recall_ms"]
    else:
        elapsed = []
        for row in doc["rows"]:
            value = row["arms"][name].get("recall_ms")
            if value is not None:
                elapsed.extend(value if isinstance(value, list) else [value])
    if candidate and not elapsed:
        raise ValueError("Missing SDK timing records")
    return timings(elapsed)


def verify_audit(key, audit, receipt, digest, valid):
    """绑定运行器的原生重放报告与输入文件，禁止用其他版本或子集的复核证明本轮。"""
    memoryagent = "memory_profiles" in receipt["protocol"]
    if memoryagent or key in ("travel", "math", "search"):
        protocol = audit["protocol"]
        if (len(protocol["shards"]) != 1 or protocol["shards"][0]["sha256"] != digest
                or protocol["evaluation"] != receipt["protocol"]["evaluation"]
                or sorted(audit["rows"], key=identity) != sorted(receipt["rows"], key=identity)):
            raise ValueError("Audit has different source shards or rows")
        if memoryagent:
            from replay_planning import delivered

            counts = {name: sum(delivered(row["arms"][name]) for row in receipt["rows"])
                      for name in protocol["arms"]}
            grades = sum("error" not in arm for row in receipt["rows"] for arm in row["arms"].values())
            if (protocol["verified_native_grades"] != grades or grades < 2 * valid
                    or protocol["verified_bm25_retrievals"] != counts["bm25"]
                    or protocol["retrieval_replay"]["recommended"]["verified"] != counts["recommended"]
                    or audit["summary"]["valid"] != valid):
                raise ValueError("Incomplete native grades or retrieval replay")
        elif audit["jointly_valid"] != valid or audit["official_metrics"] != receipt["official_metrics"]:
            raise ValueError("Native sequence scores differ")
        return
    if audit["receipt_sha256"] != digest or audit["valid"] != valid:
        raise ValueError("Different native receipt or paired denominator")
    if key in ("alfworld", "os"):
        if (audit["partial"] or audit["injections"] != len(receipt["rows"])
                or len(audit["groups"]) != audit["injections"]
                or (key == "alfworld" and not audit["native_audit_sha256"])):
            raise ValueError("Incomplete online injection replay")
    elif key == "db":
        if audit["verified_arms"] < 2 * valid:
            raise ValueError("Incomplete database replay")
    elif audit["verified_grades"] < 2 * valid:
        raise ValueError("Incomplete grading replay")


def identity(row):
    if "family" in row:
        return row["id"]
    if "sessions" in row:
        return row["case"]
    return row.get("case"), row["index"]


def sequence_report(key, doc, audit, spec, result):
    """按原生整组进度比较。分母以任务有效单位计，抽样保留完整轨迹和商品类别。"""
    rows = doc["rows"]
    names = result["baseline"], result["candidate"]
    if key == "shopping":
        summary = doc["summary"]
        if (doc["split"] != "dev" or doc["smoke"] or audit["split"] != "dev" or audit["smoke"]
                or audit["receipt_sha256"] != result["receipt_sha256"] or audit["summary"] != summary
                or audit.get("verified_memory_requests") != 6 * sum(a["valid"] for r in rows for a in r["arms"].values())
                or audit["recomputed_rewards"] != 6 * (2 * len(rows) + audit["previous_attempts"])):
            raise ValueError("Incomplete shopping replay")
        valid = [r for r in rows if all(a["valid"] for a in r["arms"].values())]
        # 首次购买共享动作，只把随后的五步计入最低配对数。官方 PS 仍按六步计算。
        units = 5 * len(valid)
        if units != summary["steps_after_opening"] or units != audit["steps_after_opening"]:
            raise ValueError("Shopping paired steps differ")
        metrics = summary["arms"]
    else:
        if key == "math":
            valid = [r for r in rows if r["jointly_valid"]]
            units = sum(r["sessions"] for r in valid)
            if (sum(r["sessions"] for r in rows) != spec["paired_units"]
                    or any(len(audit["action_audit"][n][r["case"]]) != r["sessions"] for r in valid for n in names)
                    or any(not doc["official_metrics"]["by_task"][t]["jointly_valid"] for t in ("math", "phys"))):
                raise ValueError("Incomplete reasoning audit")
        else:
            valid = [r for r in rows if all(type(a.get("correct")) is bool for a in r["arms"].values())]
            units = len(valid)
        if doc["jointly_valid"] != units:
            raise ValueError("Native sequence denominator differs")
        verify_audit(key, audit, doc, result["receipt_sha256"], units)
        metrics = doc["official_metrics"]
    if units < 100:
        raise ValueError("Insufficient jointly valid pairs")
    elapsed = [t for r in rows for t in (r if key == "math" else r["arms"][names[1]]).get("recall_ms", ())]
    if not elapsed:
        raise ValueError("Missing SDK timing records")
    scores = {}
    for name in names:
        arms = [r["arms"][name] for r in valid]
        if key == "math":
            scores[name] = [fmean(a) for a in arms]
            success = metrics[name]["overall_average_passrate"]
        elif key == "shopping":
            scores[name] = [fmean(s["reward"] for s in a["scores"]) for a in arms]
            success = metrics[name]["sr"]
        else:
            scores[name] = [a["progress"] for a in arms]
            success = metrics[name]["sr"]
        progress = metrics[name][spec["metric"]]
        if not isclose(fmean(scores[name]), progress, abs_tol=1e-12):
            raise ValueError("Group progress differs from native score")
        result["arms"][name] = {"sr": success, "ps": progress, "answer_and_judge_calls": None,
                                "recall_ms": timings(elapsed) if name == names[1] else None}
    deltas = defaultdict(list)
    for row, base, candidate in zip(valid, scores[names[0]], scores[names[1]], strict=True):
        deltas[row["family"] if key == "shopping" else row["case"]].append(candidate - base)
    return {**result, "attempted": spec["paired_units"], "valid": units, "invalid": spec["paired_units"] - units,
            "sequences": len(rows), "valid_sequences": len(valid), "groups": len(deltas),
            "group_bootstrap_95": group_interval(deltas), "native_metrics": metrics,
            "difference": fmean(value for group in deltas.values() for value in group)}


def travel_clusters(root, protocol):
    """仅用与运行协议一致的官方行程确定重抽分组，拒绝用任务组编号替代。"""
    from travel_panels import DATA_PATH, DATA_SHA, itinerary_ids, load_cases

    if protocol["dataset"] != DATA_SHA:
        raise ValueError("Different travel dataset for clustered intervals")
    cases = load_cases(root / DATA_PATH)
    return itinerary_ids({k: cases[k] for k in protocol["groups"]})


def verify_protocol(key, protocol, suite):
    """过程诊断和完整报告共用冻结协议。原生日志路径随检出位置变化，由各任务单独校验。"""
    contract = protocol["evaluation"]
    spec = suite["panels"][key]
    frozen = {k: v for k, v in protocol.items() if k != "raw_logs"}
    if (contract["track"] != "product" or contract["commit"] != suite["commit"]
            or contract["config_sha256"] != suite["config_sha256"]
            or fingerprint(contract["config"]) != suite["config_sha256"]
            or fingerprint(frozen) != spec["protocol_sha256"]):
        raise ValueError("Changed SDK, model, panel or runner protocol")
    return spec


def report(key, path, audit_path, suite, *, root=Path.home() / "best-memory-eval"):
    """产品登记逐项核对运行协议。新增任务只登记冻结清单，不改变 SDK 行为。"""
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    doc = json.loads(raw)
    protocol = doc["protocol"]
    spec = verify_protocol(key, protocol, suite)
    expected = spec["expected"]
    names = spec["baseline"], spec["candidate"]
    rows = doc["rows"]
    if (len(rows) != expected or len(set(map(identity, rows))) != expected or doc.get("pending")
            or any(set(row["arms"]) != set(names) for row in rows)):
        raise ValueError("Product report requires a complete unique paired panel")
    proof = audit_path.read_bytes()
    audit = json.loads(proof)
    result = {"track": "product", "panel": key, "split": "public-development",
              "commit": suite["commit"], "config_sha256": suite["config_sha256"],
              "protocol_sha256": spec["protocol_sha256"], "receipt_sha256": digest,
              "audit_sha256": sha256(proof).hexdigest(), "metric": spec["metric"]}
    if key in ("math", "shopping", "search"):
        result.update(arms={}, baseline=names[0], candidate=names[1])
        return sequence_report(key, doc, audit, spec, result)
    memoryagent = "memory_profiles" in protocol
    field = "correct"
    if memoryagent:
        from official_memoryagentbench import CONTINUOUS_METRICS, jointly_valid

        if protocol["primary_metric"] != spec["metric"] or protocol["arms"] != list(names):
            raise ValueError("Product report metric or arms differ from native protocol")
        if spec["metric"] in CONTINUOUS_METRICS:
            field = "score"
        valid = [row for row in rows if jointly_valid(row, names, spec["metric"])]
    else:
        valid = [r for r in rows if all(type(r["arms"][n].get("correct")) is bool for n in names)]
    if len(valid) < 100:
        raise ValueError("Insufficient jointly valid pairs")
    verify_audit(key, audit, doc, digest, len(valid))
    if key in ("os", "alfworld"):
        by_task = {row["index"]: group for row, group in zip(rows, audit["groups"], strict=True)}
    if key == "travel":
        origins = travel_clusters(root, protocol)
        result.update(group_unit="itinerary", valid_task_groups=len({row["case"] for row in valid}))
    deltas = defaultdict(list)
    for row in valid:
        base, candidate = (row["arms"][n][field] for n in names)
        if key in ("os", "alfworld"):
            group = by_task[row["index"]]
        elif key == "travel":
            group = origins[row["case"]]
        else:
            group = row["case"].split(":", 1)[0] if memoryagent else str(row["case"])
        deltas[group].append(candidate - base)
    result = {**result, "attempted": expected, "valid": len(valid), "invalid": expected - len(valid),
              "retried_pairs": sum(bool(r.get("previous_attempts")) for r in rows),
              "groups": len(deltas), "group_bootstrap_95": group_interval(deltas),
              "arms": {}, "baseline": names[0], "candidate": names[1]}
    for name in names:
        attempts = [pair[name] for r in rows for pair in (*r.get("previous_attempts", ()), r["arms"])]
        calls = None
        if key != "travel":
            calls = sum(a.get("answer_calls", 0) for a in attempts)
            if memoryagent:
                # 同一次返回若在模型校验时失败，原生适配器会同时留下响应和错误记录。
                calls += sum(len({(c["judge_index"], c["attempt"])
                                  for c in a.get("judge_usage", a.get("judge_attempts", ()))}) for a in attempts)
            else:
                calls += sum(a.get("judge_calls", 0) for a in attempts)
            if calls < len(valid):
                raise ValueError("Incomplete model invocation counts")
        latency = recall_timings(key, doc, name, candidate=name == names[1])
        scores = [r["arms"][name][field] for r in valid]
        if field == "score":
            mean = fmean(scores)
            if audit["summary"]["mean_scores"][name] != mean:
                raise ValueError("Mean score differs from the native audit")
            values = {"mean_score": mean}
        else:
            correct = sum(scores)
            values = {"correct": correct, "accuracy": correct / len(valid)}
        result["arms"][name] = {**values, "recall_ms": latency, "answer_and_judge_calls": calls}
    result["difference"] = fmean(value for group in deltas.values() for value in group)
    if key == "travel":
        result["native_metrics"] = doc["official_metrics"]
    return result


if __name__ == "__main__":
    suite = json.loads(Path(__file__).with_name("product-v1.json").read_bytes())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=suite["panels"])
    parser.add_argument("receipt", type=Path)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    args = parser.parse_args()
    print(json.dumps(report(args.panel, args.receipt, args.audit, suite, root=args.root), indent=2, allow_nan=False))
