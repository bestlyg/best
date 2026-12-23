"""在同一推荐装配内离线比较 E5 和 BGE-M3 的对话证据交付。"""

import argparse
import asyncio
from collections import Counter, defaultdict
from contextlib import AsyncExitStack
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
from time import perf_counter

from best_memory import AccessContext, BestMemory, SpaceRef
from development_passages import PassageCache
from evaluate import DIALOGUE, native
from evaluation_tiers import sample
from omni_dialogue import atomic_json, cases, evidence_ranges, ingest, render_context
from omni_evidence_diagnostics import count_messages, marked_longmem_messages
from onnx_embedding import LocalBgeM3, LocalE5
from product_baseline import BUDGET, E5_SHA, LIMIT, effective_config, fingerprint, frozen_config
from smoke import digest


def development_inputs(root, kind, tier, rotation):
    """复用官方开发面板和分层抽样。标注只保留给离线复核。"""
    cmd = native(kind, root)[0]
    data, panel = [Path(cmd[cmd.index(flag) + 1]) for flag in ("--dataset", "--panels")]
    manifest = json.loads(panel.read_bytes())
    if digest(data) != manifest["dataset_sha256"]:
        raise ValueError("Unexpected dialogue inputs")
    raw = json.loads(data.read_bytes())
    histories = {}
    features = {}
    for case, history, questions in cases(kind, raw):
        histories[case] = (history, {i: q for i, q, *_ in questions})
        length = sum(len(row[-1]) for row in history)
        features.update(((case, i), (category, length, len(q))) for i, q, _, category, _ in questions)
    ordered = list(map(tuple, manifest["panels"]["dev"]))
    options = argparse.Namespace(screen=tier, rotation=rotation)
    selected = sample(options, kind, [(key, *features[key]) for key in ordered])
    return histories, raw, selected, dict(options.selection, panel_sha256=digest(panel), dataset_sha256=digest(data))


async def run(root, output, kind, tier, rotation, encoders):
    """各臂索引相同的完整历史，逐题在同一 SDK 预算下召回。"""
    started = perf_counter()
    histories, raw, selected, protocol = development_inputs(root, kind, tier, rotation)
    groups = defaultdict(list)
    for case, index in selected:
        groups[case].append(index)
    rows = {}
    timings = defaultdict(list)
    for case, indices in groups.items():
        history, queries = histories[case]
        space = SpaceRef("evaluation", case)
        access = AccessContext("evaluation", case, {space}, {space})
        async with AsyncExitStack() as stack:
            apps = {}
            for name, encoder in encoders.items():
                encoder.cache.clear()
                app = await stack.enter_async_context(BestMemory.recommended(encoder))
                if effective_config(app.config, app.runtime.plan) != frozen_config():
                    raise ValueError("Unexpected SDK arrangement")
                await ingest(app.engine, access, space, history, vectors=True)
                apps[name] = app
            for index in indices:
                order = tuple(apps) if len(rows) % 2 == 0 else tuple(reversed(apps))
                arms = {}
                for name in order:
                    start = perf_counter()
                    hits = await apps[name].engine.recall(
                        access, queries[index], BUDGET, limit=LIMIT,
                        overhead=lambda item, _: len(item.occurred_at.isoformat() if item.occurred_at else "")
                        + len(item.speaker) + 4,
                    )
                    context, refs = render_context(hits, BUDGET, None)
                    timings[name].append(1000 * (perf_counter() - start))
                    arms[name] = dict(evidence=refs, context_chars=len(context),
                                      context_sha256=sha256(context.encode()).hexdigest(),
                                      evidence_ranges={key: [list(span) for span in spans]
                                                       for key, spans in evidence_ranges(hits, refs).items()})
                rows[case, index] = {"case": case, "index": index, "arms": arms, "arm_order": order}
        print(kind, len(rows), "/", len(selected), "paired delivery", flush=True)
    originals = {row["sample_id" if kind == "locomo" else "question_id"]: row for row in raw}
    stats = {name: Counter() for name in encoders}
    deltas = Counter()
    for case, index in selected:
        history = histories[case][0]
        source = originals[case]
        marked = (set(source["qa"][int(index)]["evidence"]) if kind == "locomo"
                  else marked_longmem_messages(source, history))
        per_question = {}
        for name, arm in rows[case, index]["arms"].items():
            counts = Counter()
            count_messages(counts, history, marked, arm, BUDGET, preserve_order=True, all_sources=None)
            stats[name].update(counts)
            per_question[name] = counts["questions_with_full_messages"]
        deltas[per_question["bge-m3"] - per_question["e5"]] += 1
    protocol.update(
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        sdk_sha256=fingerprint(frozen_config()), driver_sha256=digest(Path(__file__)),
        budget=BUDGET, limit=LIMIT, histories=len(groups), query_cache=False,
        encoders={name: encoder.manifest_sha256 for name, encoder in encoders.items()},
    )
    result = dict(protocol=protocol, stats=stats, complete_evidence_deltas=deltas,
                  recall_p50_ms={name: median(values) for name, values in timings.items()},
                  seconds=perf_counter() - started, rows=[rows[key] for key in selected])
    atomic_json(output / f"{kind}.json", result)


async def main(args):
    args.output.mkdir(mode=0o700)
    e5 = LocalE5(args.root / "models/multilingual-e5-small", cache_queries=False)
    if e5.manifest_sha256 != E5_SHA:
        raise ValueError("Unexpected E5 reference model")
    e5.passage_cache = PassageCache(args.root / "receipts/development-passages")
    bge = LocalBgeM3(args.root / "models/bge-m3")
    bge.cache_queries = False
    for kind in DIALOGUE:
        await run(args.root, args.output, kind, args.tier, args.rotation, {"e5": e5, "bge-m3": bge})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tier", choices=("quick", "dev-pool"), default="quick")
    parser.add_argument("--rotation", required=True)
    asyncio.run(main(parser.parse_args()))
