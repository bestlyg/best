"""在旅行开发原件上逐人重建同一段前史，只比较交付，不能沿用旧动作给新策略判分。"""

import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
from time import monotonic

from audit_travel_results import audit
from development_passages import PassageCache
from memoryarena_backend import ArenaMemory
from onnx_embedding import LocalE5
from product_baseline import PRODUCT, TRAVEL_EVIDENCE, TRAVEL_FIELDS, TRAVEL_ROLES, development, evaluation, fingerprint
from product_report import timings
from replay_travel_screen import travel_inputs, verify_delivery
from smoke import digest
from travel_panels import DATA_PATH, LEGACY_SEED, freeze_panel, itinerary_ids


async def replay(root, plugin):
    """先按官方提交重新核对完整组。每组、每侧独立建库，复用严格相同的正文编码批次。"""
    start = monotonic()
    checked = audit(root)
    folder = root / "receipts"
    receipt = folder / "product-v1-travel-dev.json"
    p = json.loads(receipt.read_bytes())["protocol"]
    candidate = checked["product"]["candidate"]
    plans = checked["activities"][candidate]["plans"]
    cases, split = freeze_panel(root / DATA_PATH, folder / "memoryarena-travel-panels-v1.json", LEGACY_SEED)
    if digest(receipt) != checked["product"]["receipt_sha256"] or p["groups"] != split["dev"]:
        raise ValueError("Travel receipt changed since verification")
    model = root / "models/multilingual-e5-small"
    contract = evaluation(PRODUCT, p["model"], model, p["budget"], p["limit"])
    embedding = LocalE5(model, cache_queries=False)
    cache = PassageCache(folder / "development-passages")
    embedding.passage_cache = cache
    control = TRAVEL_FIELDS if plugin == TRAVEL_ROLES else None
    totals, times = {}, {}
    changes = Counter()
    steps = []
    for key in p["groups"]:
        path = Path(p["raw_logs"]) / candidate / f"generated_plan_{key}.json"
        rounds = json.loads(path.read_bytes())["scratchpads"]
        if digest(path) != plans[key]:
            raise ValueError("Travel plan changed since verification")
        outputs = []
        inputs = tuple(travel_inputs(cases[key], rounds))
        has_plan = [bool(json.loads(source)["final_plan"]) for source, _ in inputs]
        for name, policy in (("before", control), ("after", plugin)):
            records = []
            elapsed = times.setdefault(name, [])
            counts = totals.setdefault(name, Counter())
            memory = ArenaMemory(f"data_{key}_{p['model']}_best-memory-hybrid", embedding, p["budget"], p["limit"],
                                 vector_project_matches=False, product=True, logical_timestamps=True,
                                 timings=elapsed, deliveries=records, evidence_plugin=policy)
            await memory.start()
            try:
                for source, query in inputs:
                    await memory.add(source)
                    await memory.wrap_user_prompt(query["query"])
            finally:
                await memory.close()
            rows = [{"index": i, "delivery": r} for i, r in enumerate(records, 1)]
            verify_delivery(p, key, cases[key], rounds, rows, evidence_plugin=policy)
            for i, r in enumerate(records, 1):
                order = r["order"]
                known_plans = {j for j in range(i) if has_plan[j]}
                counts.update(available_plans=len(known_plans), delivered_plans=len(known_plans.intersection(order)),
                              all_plans=int(known_plans.issubset(order)))
                counts.update(requests=1, sources=len(order), chars=r["chars"], empty=int(not order),
                              complete=int(len(order) == r["history_size"]), initial=int(0 in order),
                              latest=int(r["history_size"] - 1 in order), inverted=int(order != sorted(order)))
            outputs.append(records)
        for a, b in zip(*outputs, strict=True):
            if any(a[k] != b[k] for k in ("question_sha256", "history_sha256", "history_size")):
                raise ValueError("Different travel histories")
            if a["selection_sha256"] != b["selection_sha256"]:
                changes["selection"] += 1
            elif a["order"] != b["order"]:
                changes["order"] += 1
            elif a["context_sha256"] != b["context_sha256"]:
                changes["rendering"] += 1
            else:
                changes["unchanged"] += 1
            steps.append([a, b])
    if len(steps) != checked["product"]["valid"]:
        raise ValueError("Missing travel requests")
    origins = itinerary_ids({key: cases[key] for key in p["groups"]})
    return {"formal": False, "evidence_only": True, "answer_calls": 0, "groups": len(p["groups"]),
            "itineraries": len(set(origins.values())), "requests": len(steps), "changes": changes,
            "receipt_sha256": digest(receipt), "plans_sha256": fingerprint(plans), "totals": totals,
            "before": development(contract, session_order=False, evidence_plugin=control),
            "after": development(contract, session_order=False, evidence_plugin=plugin),
            "recall_ms": {name: timings(values) for name, values in times.items()},
            "passages": {"namespace": cache.namespace, "encoded": cache.encoded, "reused": cache.reused},
            "steps": steps, "elapsed_seconds": monotonic() - start}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--evidence-plugin", required=True, choices=TRAVEL_EVIDENCE)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Expected a new output file")
    result = asyncio.run(replay(args.root, args.evidence_plugin))
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(json.dumps({k: v for k, v in result.items() if k not in ("before", "after", "steps")}))
