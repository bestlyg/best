"""在冻结开发轨迹上离线对比超长来源交付。只使用已经发生的可见历史，不向 SDK 传递判分。"""

import argparse
import asyncio
from dataclasses import asdict, replace
import json
from pathlib import Path
import subprocess
from time import monotonic

from audit_arena_delivery import search_groups
from best_memory import AccessContext, Source, SourceRef, SpaceRef, WaitFor
from best_memory.text import SPAN_SEPARATOR, terms
from development_passages import PassageCache
from memoryarena_backend import trajectory_timestamp
from onnx_embedding import LocalE5
from product_baseline import (
    BUDGET, LIMIT, WINDOW, WINDOW_SELECTORS, fingerprint, frozen_config, product_memory, selection_digest, verify_windows,
)
from product_report import timings, verify_protocol
from smoke import digest


async def compare_group(embedding, key, history, questions, recorded, before, after, plugin):
    """每次只追加上一步，双臂各自建库。独立核对已交付全文、版本、范围与实际计费。"""
    space = SpaceRef("replay", key)
    access = AccessContext("replay", key, frozenset({space}), frozenset({space}))
    steps = []
    if plugin:
        bindings = frozen_config(evidence_plugin=plugin)["bindings"]
        search = next(b["options"] for b in bindings if b["name"] == "search")
    async with (
        product_memory(embedding, overflow=before) as base,
        product_memory(embedding, overflow=after, evidence_plugin=plugin) as candidate,
    ):
        for i, (text, query, native) in enumerate(zip(history, questions[1:], recorded[1:], strict=True)):
            source = Source(SourceRef(space, "inline", str(i), "1"), {"session": "trajectory", "ordinal": i},
                            "agent", trajectory_timestamp(i), text)
            step = {"query_sha256": fingerprint(query), "source_sha256": fingerprint(text)}
            query_terms = set(terms(query))
            for name, app in (("before", base), ("after", candidate)):
                await app.observe(access, space, (source,), wait_for=WaitFor.INDEXED)
                start = monotonic()
                hits = await app.recall(access, query, BUDGET, limit=LIMIT, overhead=lambda *_: 1)
                cost = sum(len(h.text) + 1 for h in hits)
                step[name] = {"ms": (monotonic() - start) * 1000, "cost": cost, "sources": len(hits),
                              "ranges": sum(len(h.spans) for h in hits), "selection": selection_digest(hits),
                              "order": [int(h.ref.source_id) for h in hits],
                              "offsets": [(h.ref.source_id, s.start_char, s.end_char) for h in hits for s in h.spans]}
                if cost > BUDGET or len(hits) > LIMIT:
                    raise ValueError("Exceeded the common delivery budget")
                if name == "before":
                    previous = tuple(hits)
                    # 原生序号从 1 开始。只在推荐版一侧核对真实注入，含标题的另一项实验两侧均为窗口。
                    if before is None and (step[name]["ranges"] or
                                           [j + 1 for j in step[name]["order"]] != native["delivered"]):
                        raise ValueError("Reference delivery differs from the original search request")
                elif plugin:
                    old = {h.ref for h in previous}
                    new = {h.ref for h in hits}
                    step.update(added=len(new - old), removed=len(old - new),
                                shortened=sum(h.ref in old and bool(h.spans) for h in hits))
                elif before is None:
                    if tuple(hits[:len(previous)]) != previous:
                        raise ValueError("Overflow displaced an existing observation")
                elif [h.ref for h in hits] != [h.ref for h in previous] or cost != step["before"]["cost"]:
                    raise ValueError("Header comparison requires identical sources and total cost")
                covered = set()
                headers = 0
                for hit in hits:
                    idx = int(hit.ref.source_id)
                    if hit.ref != SourceRef(space, "inline", str(idx), "1") or not 0 <= idx <= i:
                        raise ValueError("Unobserved or changed source")
                    raw = history[idx]
                    if hit.spans:
                        if plugin:
                            verify_windows(hit.spans, len(raw), search["span_chars"], search["max_spans_per_ref"])
                        elif (len(raw) + 1 <= BUDGET or any(span.end_char > len(raw) for span in hit.spans)
                              or any(a.end_char >= b.start_char for a, b in zip(hit.spans, hit.spans[1:]))):
                            raise ValueError("Unexpected excerpt")
                        head = raw.find("\n")
                        headers += hit.spans[0].start_char == 0 and 0 < head <= hit.spans[0].end_char
                        for span in hit.spans:
                            covered.update(query_terms.intersection(terms(raw, span=span)))
                        raw = SPAN_SEPARATOR.join(raw[s.start_char:s.end_char] for s in hit.spans)
                    if raw != hit.text:
                        raise ValueError("Incorrect evidence content")
                step[name].update(headers=headers, matched_terms=len(covered), query_terms=len(query_terms))
                if name == "before":
                    original_terms = covered
                else:
                    step.update(gained=len(covered - original_terms), lost=len(original_terms - covered))
            steps.append(step)
    return steps


async def replay(root, groups, offset, with_header, plugin):
    before = WINDOW if with_header else None
    after = None if plugin else WINDOW
    if with_header:
        after = replace(WINDOW, header_chars=256)
    start = monotonic()
    path = root / "receipts/product-v1-search-dev.json"
    doc = json.loads(path.read_bytes())
    p = doc["protocol"]
    suite = json.loads(Path("benchmarks/product-v1.json").read_bytes())
    verify_protocol("search", p, suite)
    batch = slice(offset, offset + groups)
    rows = doc["rows"][batch]
    if len(rows) != groups or [r["case"] for r in rows] != p["groups"][batch]:
        raise ValueError("Expected complete ordered development groups")
    upstream = root / "upstream/MemoryArena"
    git = ["git", "-C", upstream]
    if (subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != p["upstream"]
            or subprocess.check_output([*git, "diff", "HEAD", "--name-only"])):
        raise ValueError("Unexpected MemoryArena version")
    embedding = LocalE5(root / "models/multilingual-e5-small", cache_queries=False)
    cache = PassageCache(root / "receipts/development-passages")
    embedding.passage_cache = cache
    sequences = root / "receipts/memoryarena-search-panels-v1/browsecomp_all_jsons.jsonl"
    wanted = {r["case"] for r in rows}
    questions = {s["id"]: s["question"] for s in map(json.loads, sequences.read_bytes().splitlines()) if s["id"] in wanted}
    results = {}
    for row in rows:
        history = []
        checked = list(search_groups(root, upstream, root / "data/memoryarena-da1a37c8", p, [row],
                                     inspect_source=history.append))
        if not checked:
            continue
        key = row["case"]
        group, = checked
        results[key] = await compare_group(embedding, key, history, questions[key], group["steps"], before, after, plugin)
        print("Completed groups", len(results), flush=True)
    steps = [s for group in results.values() for s in group]
    if not steps:
        raise ValueError("No completed development history")
    summary = {}
    for name in ("before", "after"):
        items = [s[name] for s in steps]
        summary[name] = {"empty": sum(not x["sources"] for x in items),
                         "headers": sum(x["headers"] for x in items),
                         "matched_terms": sum(x["matched_terms"] for x in items),
                         "query_terms": sum(x["query_terms"] for x in items),
                         "ranges": sum(x["ranges"] for x in items), "cost": sum(x["cost"] for x in items),
                         "max_cost": max(x["cost"] for x in items), "recall_ms": timings([x["ms"] for x in items])}
    if plugin:
        summary["changes"] = {k: sum(s[k] for s in steps) for k in ("added", "removed", "shortened")}
    return {"formal": False, "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            "receipt_sha256": digest(path), "budget": BUDGET, "limit": LIMIT, "embedding": embedding.manifest_sha256,
            "before": fingerprint(frozen_config(overflow=before)),
            "after": fingerprint(frozen_config(overflow=after, evidence_plugin=plugin)),
            "evidence_plugin": plugin, "options": [asdict(v) if v else None for v in (before, after)],
            "offset": offset, "attempted_groups": groups, "completed_groups": len(results), "paired_requests": len(steps),
            "encoded": cache.encoded, "reused": cache.reused, "answer_calls": 0, "summary": summary,
            "elapsed_seconds": monotonic() - start, "steps": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--evidence-plugin", choices=WINDOW_SELECTORS,
                      help="Compare a registered window policy on fixed search histories without new model calls")
    mode.add_argument("--with-header", action="store_true", help="Pair excerpt only against excerpt with a short first line")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--groups", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.offset < 0 or args.groups < 1 or args.output.exists():
        parser.error("Require a positive group count and a new output path")
    result = asyncio.run(replay(args.root, args.groups, args.offset, args.with_header, args.evidence_plugin))
    with args.output.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
    print({k: v for k, v in result.items() if k != "steps"})
