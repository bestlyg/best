"""用原生 OmniMemEval 协议重答只改变交付顺序的冻结开发对照。"""

import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path

from answer_dialogue_limit import audit, run
from benchmark_order import candidate_first_questions
from generation_gate import GenerationGate
from omni_dialogue import OMNI_REVISION, cases, load_omni
from product_baseline import MODEL, fingerprint
from replay_omni_contexts import from_history
from smoke import digest


PROFILES = ("original", "timeline")
STAGES = ("answer_thinking", "judge_thinking", "answer_max_tokens", "judge_max_tokens")


def panel_inputs(plan_path, plan_sha, frozen, native, dataset, count):
    """绑定冻结顺序、相同原文范围和同一原生答题与判分配额。"""
    if digest(plan_path) != plan_sha:
        raise ValueError("Chronology plan fingerprint differs")
    plan, source, previous = (json.loads(path.read_bytes()) for path in (plan_path, frozen, native))
    raw = source["protocol"]
    effective = previous["protocol"]
    if (plan["scope"] != "public-development-order-only" or raw["formal"] is not False
            or plan["strategy"] != "session.compose" or plan["strategy_options"] != {"order_by_time": True}
            or raw["model"] != MODEL or raw["omni_commit"] != OMNI_REVISION or plan["panel"] != raw["kind"]
            or raw["kind"] not in {"locomo", "longmemeval-s"}
            or effective["offline_sha256"] != plan["source_receipt"]
            or any(effective.get(key) != value for key, value in raw.items())
            or digest(frozen) != plan["source_receipt"] or digest(native) != plan["native_receipt"]
            or digest(dataset) != plan["dataset_sha256"] or raw["dataset_sha256"] != plan["dataset_sha256"]):
        raise ValueError("Different frozen chronology experiment or native protocol")
    rows, original = plan["rows"], source["rows"]
    keys = [(row["case"], row["index"]) for row in rows]
    if (len(set(keys)) != len(keys) or keys != [(row["case"], row["index"]) for row in original]
            or not 1 <= count <= len(keys)):
        raise ValueError("Expected the frozen panel and a nonempty prefix")
    candidate_first = candidate_first_questions(keys, plan["seed"])
    histories, questions = {}, {}
    selected_cases = {case for case, _ in keys[:count]}
    for case, history, group in cases(raw["kind"], json.loads(dataset.read_bytes())):
        if case in selected_cases:
            histories[case] = history
            questions.update(((case, question[0]), question) for question in group)

    prepared = []
    for row, saved, key in zip(rows[:count], original[:count], keys[:count], strict=True):
        before = saved["candidate"]
        after = {**before, "evidence": row["evidence"], "context_sha256": row["chronology_sha256"]}
        order = PROFILES[::-1] if key in candidate_first else PROFILES
        if (len(after["evidence"]) != len(before["evidence"]) or len(after["evidence"]) > raw["limit"]
                or set(after["evidence"]) != set(before["evidence"])
                or before["context_sha256"] != row["original_sha256"]
                or row["arm_order"] != list(order)):
            raise ValueError("Chronology must preserve all original evidence and the frozen arm order")
        pools = dict(zip(PROFILES, (before, after), strict=True))
        contexts = {}
        for arm in order:
            selection = pools[arm]
            context = from_history(selection, histories[key[0]], raw["budget"], preserve_order=True)
            if (len(context) != selection["context_chars"]
                    or sha256(context.encode()).hexdigest() != selection["context_sha256"]):
                raise ValueError("Chronology context differs from the frozen selection")
            contexts[arm] = context
        prepared.append((key, questions[key], contexts, pools))

    protocol = {key: raw[key] for key in ("kind", "model", "omni_commit", "budget", "limit", *STAGES)}
    protocol.update(formal=False, strategy=plan["strategy"], strategy_options=plan["strategy_options"],
                    driver_sha256=digest(Path(__file__)), plan_sha256=plan_sha, dataset_sha256=plan["dataset_sha256"],
                    offline_sha256=plan["source_receipt"], historical_native_sha256=plan["native_receipt"],
                    panel_size=len(keys), count=count, concurrency=1)
    return prepared, protocol, effective["endpoint_sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "frozen", "native", "dataset"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--omni", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--generation-gate", type=Path, help="已由调度器初始化的共享生成准入目录")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    if not args.preflight and (args.omni is None or args.receipt is None):
        parser.error("Native answer and audit modes require --omni and --receipt")
    prepared, protocol, expected_endpoint = panel_inputs(
        args.plan, args.plan_sha256, args.frozen, args.native, args.dataset, args.count,
    )
    gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    if gate is not None:
        protocol["generation_gate_sha256"] = gate.identity
    if args.preflight:
        print(json.dumps({**protocol, "sdk_evidence_rebuilt": len(prepared), "expected_endpoint": expected_endpoint}))
        return
    official = load_omni(args.omni)
    if args.run:
        if args.receipt.exists():
            parser.error("Expected a new receipt")
        endpoint = os.environ["MODEL_ENDPOINT"]
        if fingerprint(endpoint) != expected_endpoint:
            parser.error("The model endpoint differs from the historical frozen contract")
        if gate is not None:
            if not (gate.directory / "limit").is_file():
                parser.error("The shared generation gate is not initialized")
            gate.metrics = args.receipt.with_suffix(".generation.jsonl")
        asyncio.run(run(args.receipt, prepared, protocol, official, endpoint, generation_gate=gate))
    print(json.dumps(asyncio.run(audit(args.receipt, prepared, protocol, official, profiles=PROFILES,
                                       endpoint_sha256=expected_endpoint)), indent=2))


if __name__ == "__main__":
    main()
