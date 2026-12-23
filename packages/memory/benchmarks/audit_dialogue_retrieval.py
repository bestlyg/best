"""只读复核原生 MemOS 的在途检索或答题回执。"""

import argparse
import asyncio
from collections import Counter
from hashlib import sha256
from itertools import islice
import json
from pathlib import Path

from answer_dialogue_limit import audit_record
from answer_dialogue_memos import MEMOS, comparison_plan, frozen_inputs
from configured_candidate import CONFIGURED
from generation_gate import GenerationGate
from local_evaluation import write_json
from omni_dialogue import load_omni


async def audit(args):
    """以一次原子快照核对冻结题序、双方交付和已完成的模型收件。"""
    raw = args.retrieval.read_bytes()
    record = json.loads(raw)
    args.answer_jobs = record["protocol"]["concurrency"]
    prepared, histories, protocol, spec, _, host = await frozen_inputs(args)
    protocol["generation_gate_sha256"] = GenerationGate(args.generation_gate).identity
    if record["worker"]["environment"]["host"] != host:
        raise ValueError("Candidate and MemOS were not run on the same host")

    rows = record["rows"]
    if len(rows) > len(prepared):
        raise ValueError("Retrieval exceeds the frozen question list")
    # 写入下一份历史后、首道召回完成前，归档允许多出这份历史的形成回执。
    prefix = dict(islice(prepared.items(), len(rows)))
    observed = {case for case, _ in prefix}
    next_question = next(islice(prepared, len(rows), None), None)
    possible = observed | ({next_question[0]} if next_question else set())
    if not observed <= record["histories"].keys() <= possible:
        raise ValueError("MemOS histories differ from the frozen question prefix")
    plan, excluded = comparison_plan(record, protocol, prefix,
                                     {case: histories[case] for case in record["histories"]}, spec)
    planned = Counter(case for case, _ in prepared)
    retrieved = Counter(case for case, _ in prefix)
    verified = Counter(key[0] for key, *_ in plan)
    proof = {
        "formal": False,
        "stage": "retrieval",
        "host": host,
        "retrieval_sha256": sha256(raw).hexdigest(),
        "planned": len(prepared),
        "retrieved": len(rows),
        "verified_context_pairs": len(plan),
        "by_history": {case: {"planned": n, "retrieved": retrieved[case], "verified": verified[case]}
                       for case, n in planned.items()},
        "excluded": excluded,
    }
    native = None
    if args.native_prefix:
        if len(rows) != len(prepared):
            raise ValueError("Native scoring requires the complete retrieval snapshot")
        native = args.native_prefix.read_bytes()
        checkpoint = json.loads(native)
        keys = {(row["case"], row["index"]) for row in checkpoint["rows"]}
        subset = [entry for entry in plan if entry[0] in keys]
        if not keys or len(keys) != len(checkpoint["rows"]) or len(keys) != len(subset):
            raise ValueError("Scoring snapshot contains duplicate or out-of-plan questions")
        scoring = dict(protocol, memos_receipt_sha256=proof["retrieval_sha256"])
        proof["scoring_snapshot"] = {
            **await audit_record(checkpoint, subset, scoring, load_omni(args.omni), profiles=(MEMOS, CONFIGURED),
                                 endpoint_sha256=protocol["expected_endpoint_sha256"], verify_gateway=True),
            "attempted": len(subset),
            "native_sha256": sha256(native).hexdigest(),
        }
    args.output.mkdir(mode=0o700)
    (args.output / "retrieval.json").write_bytes(raw)
    if native is not None:
        (args.output / "native.json").write_bytes(native)
    write_json(args.output / "verification.json", proof)
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "panels", "dataset", "omni", "auxiliary-config", "generation-gate", "retrieval", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--published-archive", type=Path)
    parser.add_argument("--native-prefix", type=Path, help="Also verify completed answers from the same retrieval")
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--history-offset", type=int, default=0,
                        help="Use the same history offset as the original native comparison")
    print(json.dumps(asyncio.run(audit(parser.parse_args())), ensure_ascii=False))
