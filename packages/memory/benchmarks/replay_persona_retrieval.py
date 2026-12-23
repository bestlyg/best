"""只重放 PersonaMem-v2 开发回执的完整历史和检索，记录实际交付指纹，不调用回答或判分模型。"""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from best_memory import AccessContext, SpaceRef
from benchmark_env import execution_environment
from development_passages import PassageCache
from evaluation_tiers import DEVELOPMENT
from official_persona import delivery_fingerprints
from onnx_embedding import LocalE5
from product_baseline import PRODUCT, SESSION_ORDER, development, evaluation, fingerprint, product_memory, selection_digest
from smoke import digest, evidence_text, ingest, read_personas


def inputs(root, doc):
    """仅接受公开开发抽样，按原抽样前的用户顺序还原历史，拒绝缺失、重复和换题。"""
    p = doc["protocol"]
    screen = p["screening"]
    persona = root / "data/persona-v2"
    ledger = root / "data/official-val-ledger-v2.json"
    paths = Path(__file__).resolve().parent
    sdk = sorted((paths.parent / "src/best_memory").rglob("*.py"))
    panel = [(r["case"], r["index"]) for r in p["panel"]]
    rows = {(r["case"], r["index"]): r for r in doc["rows"]}
    if (p["persona_split"] != "val" or screen["panel"] != "persona" or screen["formal"] is not False
            or p["evaluation"]["track"] != "development" or screen["tier"] not in DEVELOPMENT
            or p["execution_environment"] != execution_environment()
            or digest(persona / "benchmark/text/val.csv") != p["persona_sha"] or digest(ledger) != p["ledger_sha"]
            or digest(paths / "smoke.py") != p["ingest_sha"]
            or sha256("".join(map(digest, sdk)).encode()).hexdigest() != p["engine_tree_sha"]
            or fingerprint(panel) != screen["units_sha256"] or fingerprint(screen["units"]) != screen["units_sha256"]
            or len(rows) != len(doc["rows"]) or len(rows) != p["count"] or set(panel) != set(rows)):
        raise ValueError("Different Persona development inputs")
    count = json.loads((paths / "product-v1.json").read_bytes())["panels"]["persona"]["expected"]
    groups = []
    for user, history, questions in read_personas(persona, ledger, count, p["seed"], wide=True, split="val"):
        selected = [(i, query) for i, _, query, *_ in questions if (user, i) in rows]
        if selected:
            groups.append((user, history, selected))
    if panel != [(u, i) for u, _, qs in groups for i, _ in qs]:
        raise ValueError("Different Persona history or question order")
    return groups, rows


async def replay(args):
    """只颠倒独立用户的运行次序，每段历史和段内问题保持不变。"""
    start = perf_counter()
    raw = args.receipt.read_bytes()
    doc = json.loads(raw)
    p = doc["protocol"]
    groups, rows = inputs(args.root, doc)
    model = args.root / "models/multilingual-e5-small"
    contract = evaluation(PRODUCT, p["model"], model, p["budget"], p["limit"])
    session_order = p["evaluation"]["config"]["profile"] == SESSION_ORDER
    contract = development(contract, session_order=session_order)
    if contract["config"] != p["evaluation"]["config"]:
        raise ValueError("Different Persona SDK configuration")
    encoder = LocalE5(model, cache_queries=False)
    cache = encoder.passage_cache = PassageCache(args.root / "receipts/development-passages")
    results = []
    if args.reverse:
        groups.reverse()
    for user, history, questions in groups:
        space = SpaceRef("evaluation", f"persona:{user}")
        access = AccessContext("evaluation", user, frozenset({space}), frozenset({space}))
        async with product_memory(encoder, session_order=session_order) as memory:
            await ingest(memory, access, space, history)
            await memory.sync_index(access, space)
            for index, query in questions:
                selected = await memory.recall(
                    access, query, p["budget"], limit=p["limit"],
                    overhead=lambda e, i: len(evidence_text((e,))) - len(e.text) + int(i > 0),
                )
                row = rows[user, index]
                refs = sorted({ref.source_id for e in selected for ref in e.sources})
                delivery = delivery_fingerprints(selected, evidence_text(selected))
                if p.get("delivery_fingerprints") and row["delivery"] != delivery:
                    raise ValueError("Different online and replayed Persona delivery")
                if "selection_sha256" in row and row["selection_sha256"] != selection_digest(selected):
                    raise ValueError("Different Persona evidence versions or content")
                results.append({
                    "key": fingerprint([user, index]), "count": len(selected),
                    "original_refs_match": refs == row["source_refs"],
                    "original_count_match": len(selected) == row["evidence_count"],
                    "refs_sha256": fingerprint(refs), **delivery,
                })
        print("Completed", len(results), "of", len(rows), flush=True)
    results.sort(key=lambda r: r["key"])
    return {"receipt_sha256": sha256(raw).hexdigest(), "replay_sha256": digest(Path(__file__)),
            "evaluation": contract, "execution_environment": execution_environment(),
            "encoder_namespace": cache.namespace, "encoded": cache.encoded, "reused": cache.reused,
            "reverse": args.reverse, "users": len(groups), "elapsed_seconds": round(perf_counter() - start, 3),
            "delivery_sha256": fingerprint(results), "rows": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "receipt", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--reverse", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Replay output already exists")
    result = asyncio.run(replay(args))
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
    print(result["delivery_sha256"], result["elapsed_seconds"])
