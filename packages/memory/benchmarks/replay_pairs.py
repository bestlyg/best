"""用原生开发轨迹的连续前缀检查 SDK 选材对工具对和完整轨迹的影响。无工具执行、生成或判分。"""

import argparse
from collections import Counter
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic

from agentmemorybench_adapter import AgentMemoryBenchMemory
from benchmark_online import messages_digest, read_checkpoint
from development_passages import PassageCache
from onnx_embedding import LocalE5
from product_baseline import (
    BUDGET, LIMIT, MODEL, WHOLE_EVIDENCE, PRODUCT, SEGMENTED_QUERY, evaluation, fingerprint, frozen_config, product_memory,
)
from product_report import timings
from replay_product_history import tool_delivery, tool_links


def pair_state(call, result, selected):
    """对已观察到返回的单次调用，区分完整交付、仅一端和两端均未入选。"""
    if call in selected:
        return "tool_pairs" if result in selected else "call_only"
    return "result_only" if result in selected else "absent"


def pair_transitions(edges, before, after):
    """按同一次调用跟踪两侧交付，区分补全一对和直接丢弃孤立端。两侧均未命中时不计。"""
    changes = Counter()
    for call, result in edges:
        if result is None:
            continue
        old, new = pair_state(call, result, before), pair_state(call, result, after)
        if old != "absent" or new != "absent":
            changes[f"{old}->{new}"] += 1
    return changes


def compare(session, candidate, steps):
    """复用适配器的输入边界，两套 SDK 观察相同记录，只将推荐版返回给原注入核对器。"""
    records_by_ref, links, trajectory = {}, {}, {}
    sizes = {}

    async def observe(access, space, records):
        await candidate.observe(access, space, records)
        result = await session.observe(access, space, records)
        records_by_ref.update((record.ref, record) for record in records)
        # 适配器一次写入一条完整轨迹。重复观察同一版本时不能把它当成两条不同的任务。
        first = records[0].ref
        links[first] = tool_links(records)
        sizes[first] = len(records)
        trajectory.update((record.ref, first) for record in records)
        return result

    async def sync_index(access, space):
        await candidate.sync_index(access, space)
        return await session.sync_index(access, space)

    async def recall(access, query, budget, *, limit, overhead):
        step = {"query_sha256": fingerprint(query)}
        edges = [edge for group in links.values() for edge in group]
        for name, sdk in (("before", session), ("after", candidate)):
            start = monotonic()
            hits = await sdk.recall(access, query, budget, limit=limit, overhead=overhead)
            step[name + "_ms"] = (monotonic() - start) * 1000
            delivered = {hit.ref: i for i, hit in enumerate(hits)}
            cost = sum(len(h.text) + overhead(h, i) for i, h in enumerate(hits))
            if (len(delivered) != len(hits) or cost > budget or len(hits) > limit
                    or any(h.spans or h.text != records_by_ref[h.ref].text for h in hits)):
                raise ValueError("Unexpected delivery or missing complete source")
            counts = tool_delivery(edges, delivered, set(), False)
            step[name] = {k: counts[k] for k in ("tool_pairs", "reversed_pairs", "call_only", "result_only",
                                                 "no_native_result", "with_unpaired_result")}
            groups = Counter(trajectory[ref] for ref in delivered)
            complete = sum(size == sizes[group] for group, size in groups.items())
            step[name].update(messages=len(hits), cost=cost, empty=int(not hits),
                              trajectories=len(groups), complete_trajectories=complete, with_complete=int(complete > 0))
            step[name + "_sha256"] = fingerprint([(asdict(h.ref), h.text) for h in hits])
            if name == "before":
                original = hits
                selected = set(delivered)
            else:
                step["transitions"] = pair_transitions(edges, selected, delivered)
                # 对同一条原文触发的多个调用，跨版本对齐精确请求和返回。缺少原生返回的动作不计。
                calls = Counter(call for call, _ in edges)
                step["shared_calls"] = {
                    fingerprint([asdict(call), asdict(result)]): pair_state(call, result, delivered)
                    for call, result in edges if calls[call] > 1 and result is not None
                }
                step["lost"] = len(selected - delivered.keys())
                step["added"] = len(delivered.keys() - selected)
                step["lost_user"] = sum(records_by_ref[r].speaker == "user" for r in selected - delivered.keys())
                step["added_user"] = sum(records_by_ref[r].speaker == "user" for r in delivered.keys() - selected)
        steps.append(step)
        return original

    return replace(session, observe=observe, sync_index=sync_index, recall=recall)


def replay(root, key, count, *, reserve_unpaired=False, reserve_complete=False, request_expansion=None,
           cache_passages=True, evidence_plugin=None):
    """使用已冻结的原始问题顺序，不让早先轮次的判分或未来轨迹决定当前选材。"""
    start = monotonic()
    raw = (root / f"receipts/product-v1-{key}-dev.json").read_bytes()
    doc = json.loads(raw) if key == "os" else read_checkpoint(raw)
    protocol, rows = doc["protocol"], doc["rows"]
    spec = json.loads(Path(__file__).with_name("product-v1.json").read_bytes())["panels"][key]
    panel = protocol["panel"] if key == "os" else [r["index"] for r in protocol["panel"]]
    if (fingerprint(protocol) != spec["protocol_sha256"] or len(rows) != spec["expected"]
            or [r["index"] for r in rows] != panel or not 1 <= count <= len(rows)):
        raise ValueError("Unexpected development panel or prefix")
    embedding = root / "models/multilingual-e5-small"
    contract = evaluation(PRODUCT, MODEL, embedding, protocol["budget"], protocol["limit"])
    cache = PassageCache(root / "receipts/development-passages") if cache_passages else None
    base = AgentMemoryBenchMemory(dict(profile=PRODUCT, embedding_dir=embedding, budget=BUDGET, limit=LIMIT),
                                  replay_cache=cache)
    steps = []
    try:
        options = dict(pairs=evidence_plugin is None, evidence_plugin=evidence_plugin, reserve_unpaired=reserve_unpaired,
                       reserve_complete=reserve_complete, request_expansion=request_expansion)
        encoder = LocalE5(embedding, cache_queries=False)
        encoder.passage_cache = cache
        context = product_memory(encoder, **options)
        other = base.runner.run(context.__aenter__())
        try:
            base.memory = compare(base.memory, other, steps)
            for i, row in enumerate(rows[:count]):
                best = row["arms"]["best_memory"]
                history = row["traces"]["best_memory"] if key == "os" else best["history"]
                end = next((j for j, m in enumerate(history) if m["role"] == "assistant"), len(history))
                injected = base.use_memory(protocol["bench"], history[:end])
                if len(steps) != i + 1 or messages_digest(injected) != best["initial_messages_sha"]:
                    raise ValueError(f"Historical control differs at step {i}")
                steps[-1]["valid"] = all(type(a["correct"]) is bool for a in row["arms"].values())
                if type(best["correct"]) is bool and i + 1 < count:
                    base.update_memory(protocol["bench"], history, {})
        finally:
            base.runner.run(context.__aexit__(None, None, None))
    finally:
        base.close()
    valid = [step for step in steps if step["valid"]]
    summary = {k: sum(s[k] for s in valid) for k in ("added", "lost", "added_user", "lost_user")}
    summary["transitions"] = sum((s["transitions"] for s in valid), Counter())
    for name in ("before", "after"):
        totals = Counter()
        for step in valid:
            totals.update(step[name])
        summary[name] = dict(totals, recall_ms=timings([s[name + "_ms"] for s in valid]))
    return {"formal": False, "panel": key, "prefix": count, "valid": len(valid), "steps": steps,
            "receipt_sha256": sha256(raw).hexdigest(), "protocol_sha256": fingerprint(protocol),
            "commit": contract["commit"], "control": contract["config"], "candidate_sdk": frozen_config(**options),
            "sdk_sha256": [fingerprint(frozen_config()), fingerprint(frozen_config(**options))],
            "passages": {"namespace": cache.namespace, "encoded": cache.encoded, "reused": cache.reused} if cache else None,
            "answer_calls": 0, "summary": summary, "elapsed_seconds": monotonic() - start}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", choices=("db", "os", "alfworld"))
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--reserve-unpaired", action="store_true")
    parser.add_argument("--reserve-complete", action="store_true", help="Keep pairs already selected by ordinary budgeting")
    parser.add_argument("--no-passage-cache", action="store_true", help="Recompute every historical E5 batch in each arm")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--evidence-plugin", choices=(*WHOLE_EVIDENCE, SEGMENTED_QUERY),
                      help="Replace pair composition with one isolated SDK experiment")
    mode.add_argument("--expand-requests", dest="request_expansion", action="store_const", const="weighted",
                      help="Score missing requests using the default expansion weight")
    mode.add_argument("--append-requests", dest="request_expansion", action="store_const", const="append",
                      help="Rank missing requests after direct hits before composing pairs")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Expected a new output file")
    if args.evidence_plugin and (args.reserve_complete or args.reserve_unpaired):
        parser.error("Reservations require pair composition")
    result = replay(args.root, args.key, args.count, reserve_unpaired=args.reserve_unpaired, reserve_complete=args.reserve_complete,
                    request_expansion=args.request_expansion, cache_passages=not args.no_passage_cache,
                    evidence_plugin=args.evidence_plugin)
    with args.output.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
    print({k: result[k] for k in ("panel", "prefix", "valid", "passages", "summary", "elapsed_seconds")})
