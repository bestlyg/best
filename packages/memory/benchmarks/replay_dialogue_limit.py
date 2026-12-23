"""固定原始召回候选，验证提高交付条数上限的独立影响。"""

import argparse
import asyncio
import json
import statistics
import subprocess
import time
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from best_memory import AccessContext, BestMemory, RecallTrace, SpaceRef
from development_passages import PassageCache
from omni_dialogue import cases, evidence_ranges, ingest, render_context
from omni_evidence_diagnostics import count_messages, marked_longmem_messages
from onnx_embedding import LocalE5
from product_baseline import BUDGET, E5_SHA, LIMIT, fingerprint, selection_digest
from smoke import digest


async def run(root, output, panel, dataset, encoder):
    """在两种交付上限下回读完整历史。标注只参与最后的覆盖诊断。"""
    started = time.perf_counter()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    sizes = (LIMIT, 2 * LIMIT)
    panel_file = root / "receipts" / f"omni-{panel}-panels-v1.json"
    manifest = json.loads(panel_file.read_bytes())
    dataset_sha = digest(dataset)
    chosen = {tuple(row) for row in manifest["panels"]["dev"]}
    if manifest["dataset_sha256"] != dataset_sha or len(chosen) != 120:
        raise ValueError("Changed dialogue panel")
    raw = json.loads(dataset.read_bytes())
    case_field = "sample_id" if panel == "locomo" else "question_id"
    originals = {case[case_field]: case for case in raw}
    rows, histories, timing = [], {}, defaultdict(list)
    for case, history, questions in cases(panel, raw):
        selected = [(index, query) for index, query, *_ in questions if (case, index) in chosen]
        if not selected:
            continue
        histories[case] = history
        space = SpaceRef("evaluation", case)
        access = AccessContext("evaluation", case, {space}, {space})
        encoder.cache.clear()
        async with BestMemory.recommended(encoder) as app:
            await ingest(app.engine, access, space, history, vectors=True)
            pipeline = app.engine.recall_strategy
            candidate_pool = pipeline.candidate_multiplier * LIMIT
            if candidate_pool % sizes[1]:
                raise ValueError("Candidate pool must stay identical in both arms")
            for index, query in selected:
                arms = {}
                traces = []
                order = sizes if len(rows) % 2 == 0 else tuple(reversed(sizes))
                for limit in order:
                    pipeline.candidate_multiplier = candidate_pool // limit
                    trace = RecallTrace()
                    t = time.perf_counter()
                    hits = await app.engine.recall(
                        access, query, BUDGET, limit=limit, trace=trace,
                        overhead=lambda item, _: len(item.occurred_at.isoformat() if item.occurred_at else "")
                        + len(item.speaker) + 4,
                    )
                    context, refs = render_context(hits, BUDGET, None)
                    timing[limit].append(1000 * (time.perf_counter() - t))
                    ranges = {key: [list(span) for span in spans]
                              for key, spans in evidence_ranges(hits, refs).items()}
                    arms[limit] = dict(
                        evidence=refs, evidence_ranges=ranges, selected=selection_digest(hits),
                        context_sha256=sha256(context.encode()).hexdigest(), context_chars=len(context),
                    )
                    traces.append(trace.stages[:-2])
                left, right = (arms[size]["evidence"] for size in sizes)
                if traces[0] != traces[1] or left != right[:len(left)]:
                    raise ValueError("Expected the original rankings and a delivery extension")
                rows.append(dict(case=case, index=index, arms=arms))
    if len(rows) != len(chosen) or {(r["case"], r["index"]) for r in rows} != chosen:
        raise ValueError("Incomplete dialogue panel")
    stats = {size: Counter() for size in sizes}
    for row in rows:
        case, index = row["case"], row["index"]
        original = originals[case]
        history = histories[case]
        marked = (set(original["qa"][int(index)]["evidence"]) if panel == "locomo"
                  else marked_longmem_messages(original, history))
        for size in sizes:
            count_messages(stats[size], history, marked, row["arms"][size], BUDGET,
                           preserve_order=True, all_sources=None)
    protocol = dict(
        commit=commit, dataset=dataset_sha, panel=digest(panel_file), ordered=fingerprint(sorted(chosen)),
        budget=BUDGET, limits=sizes, encoder=E5_SHA, candidate_pool=candidate_pool,
        histories=len(histories), formal=False,
    )
    changes = sum(len(r["arms"][sizes[0]]["evidence"]) != len(r["arms"][sizes[1]]["evidence"]) for r in rows)
    result = dict(protocol=protocol, rows=rows, stats=stats, changes=changes,
                  p50_ms={k: statistics.median(v) for k, v in timing.items()}, seconds=time.perf_counter() - started)
    path = output / f"{panel}.json"
    path.write_text(json.dumps(result), encoding="utf-8")
    print(panel, changes, stats, result["p50_ms"], result["seconds"], digest(path), flush=True)


async def main(root, out):
    out.mkdir(mode=0o700)
    encoder = LocalE5(root / "models/multilingual-e5-small", cache_queries=False)
    if encoder.manifest_sha256 != E5_SHA:
        raise ValueError("Unexpected multilingual E5 manifest")
    encoder.passage_cache = PassageCache(root / "receipts/development-passages")
    datasets = {
        "locomo": root / "upstream/OmniMemEval-ff13e4a5/data/locomo/locomo10.json",
        "longmemeval-s": root / "data/longmemeval-official/longmemeval_s_cleaned.json",
    }
    for panel, path in datasets.items():
        await run(root, out, panel, path, encoder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(main(args.root, args.output))

