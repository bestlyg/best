"""从离线开发原件核对双通道排名，区分未召回、条数截断和实际字符不足。"""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import asyncio
import json
from pathlib import Path

from best_memory import AccessContext, BestMemory, RecallTrace, SpaceRef
from development_passages import PassageCache
from evaluate import DIALOGUE, coverage, native, verify_runtime
from omni_dialogue import cases, evidence_ranges, ingest, render_context
from omni_evidence_diagnostics import marked_longmem_messages
from onnx_embedding import LocalE5
from product_baseline import (
    BUDGET, LIMIT, MODEL, PAIRED_EVIDENCE, PRODUCT, development, evaluation, experiment_config, experiment_registry, fingerprint,
    selection_digest,
)
from replay_product_history import budget_rejections


async def replay_query(engine, access, query, saved):
    """先重现实际交付。单独读取通道以观察被条数上限截去的后缀，不给 SDK 标注信息。"""
    charges = {}
    trace = RecallTrace()

    def measure(item, index):
        overhead = len(item.occurred_at.isoformat() if item.occurred_at else "") + len(item.speaker) + 4
        charges.setdefault(item.ref, (index, len(item.text) + overhead))
        return overhead

    hits = await engine.recall(access, query, BUDGET, limit=LIMIT, trace=trace, overhead=measure)
    context, refs = render_context(hits, BUDGET, None)
    if (refs != saved["evidence"] or sha256(context.encode()).hexdigest() != saved["context_sha256"]
            or fingerprint(evidence_ranges(hits, refs)) != fingerprint(saved["evidence_ranges"])
            or selection_digest(hits) != saved["selection_sha256"]):
        raise ValueError("Different SDK delivery on dialogue replay")
    ranked = dict(trace.stages)["ranked"]
    rejected, stopped = budget_rejections(charges, hits, ranked, BUDGET, LIMIT)
    pipe = engine.recall_strategy
    scope = access.narrow(access.read_spaces)
    channels = [await r.search_scoped(scope, query, LIMIT * pipe.candidate_multiplier, None)
                for r in pipe.retrievers]
    fused = sorted(await pipe.fusion.fuse(query, channels), key=lambda c: -c.score)
    if len(fused) != ranked or [c.ref for c in fused[:len(charges)]] != list(charges):
        raise ValueError("Replayed ranks differ from the original budget traversal")
    ranks = [{c.ref.source_id: i for i, c in enumerate(group, 1)} for group in (*channels, fused)]
    return set(refs), {k.source_id for k in rejected}, stopped, ranks


async def audit(root, directory, panel):
    """只接受原提交、完整开发抽样、普通预算和未经裁剪的全文来源。"""
    summary = json.loads((directory / "summary.json").read_bytes())
    path = directory / f"{panel}.json"
    doc = json.loads(path.read_bytes())
    p = doc["protocol"]
    verify_runtime(panel, p, summary["runtime"])
    cmd = native(panel, root)[0]
    data = Path(cmd[cmd.index("--dataset") + 1])
    stats = coverage(path, data, Path(cmd[cmd.index("--panels") + 1]))
    if (summary["failures"] or not summary["evidence_only"] or summary["formal"]
            or stats != {k: v for k, v in summary["results"][panel].items() if k != "elapsed_seconds"}):
        raise ValueError("Incomplete offline dialogue run")
    embedding = root / "models/multilingual-e5-small"
    contract = evaluation(PRODUCT, MODEL, embedding, BUDGET, LIMIT)
    profile = p["evaluation"]["config"]["profile"]
    plugin = PAIRED_EVIDENCE.get(profile)
    if plugin not in (None, "speaker.bm25", "measured.query", "best_rank.fusion", "relative.fusion",
                      "bigram.features", "contextual.chunk"):
        raise ValueError("Ranking replay requires the default budget composer")
    if p["evaluation"] != development(contract, session_order=False, evidence_plugin=plugin):
        raise ValueError("Expected the matching retrieval experiment checkout")
    encoder = LocalE5(embedding, cache_queries=False)
    if namespace := p["screening"].get("passage_cache"):
        encoder.passage_cache = PassageCache(root / "receipts/development-passages")
        if encoder.passage_cache.namespace != namespace:
            raise ValueError("Different passage cache runtime")
    groups = defaultdict(dict)
    for row in doc["rows"]:
        groups[row["case"]][row["index"]] = row["arms"][PRODUCT]
    key = "sample_id" if panel == "locomo" else "question_id"
    selected = {c[key]: c for c in json.loads(data.read_bytes()) if c[key] in groups}
    counts, misses = Counter(), []
    requests = 0
    for case, history, questions in cases(panel, selected.values()):
        space = SpaceRef("evaluation", case)
        access = AccessContext("evaluation", case, {space}, {space})
        encoder.cache.clear()
        config = experiment_config(evidence_plugin=plugin)
        async with BestMemory(config, experiment_registry(encoder), environ={}) as app:
            await ingest(app.engine, access, space, history, vectors=True)
            available = {row[1] for row in history if row[4]}
            for index, query, *_ in questions:
                if index not in groups[case]:
                    continue
                shown, rejected, stopped, ranks = await replay_query(app.engine, access, query, groups[case][index])
                requests += 1
                marked = (set(selected[case]["qa"][int(index)]["evidence"]) if panel == "locomo"
                          else marked_longmem_messages(selected[case], history))
                # 与消息覆盖报告一致，有标注无法定位时整题排除在可定位消息分母之外。
                if not marked <= available:
                    counts["unresolved_questions"] += 1
                    continue
                counts["selected"] += len(marked & shown)
                for ref in sorted(marked - shown):
                    if ref not in ranks[-1]:
                        reason = "not_retrieved"
                    elif ref in rejected:
                        reason = "characters"
                    elif stopped:
                        reason = "limit"
                    else:
                        raise ValueError("Unexplained exclusion from delivered evidence")
                    counts[reason] += 1
                    misses.append({"reason": reason, "ranks": [m.get(ref) for m in ranks]})
    marked_stats = stats["message_coverage"]
    if (requests != stats["attempted"] or counts["selected"] != marked_stats.get("full_messages", 0)
            or len(misses) != marked_stats.get("missing_messages", 0)
            or marked_stats.get("partial_messages", 0)
            or counts["unresolved_questions"] != marked_stats.get("unresolved_questions", 0)):
        raise ValueError("Replayed evidence differs from annotation totals")
    return {"formal": False, "panel": panel, "commit": contract["commit"], "requests": stats["attempted"],
            "auditor_sha256": sha256(Path(__file__).read_bytes()).hexdigest(), "receipt_sha256": stats["receipt_sha256"],
            "counts": counts, "rank_order": ["lexical", "vector", "fused"], "misses": misses}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=DIALOGUE)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    args = parser.parse_args()
    result = asyncio.run(audit(args.root, args.run_dir, args.panel))
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result["counts"]))
