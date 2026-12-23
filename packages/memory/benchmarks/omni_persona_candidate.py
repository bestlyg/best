"""在冻结 Omni Persona 题单上复测当前 SDK，并逐题核对原生 MemOS 回执。"""

import argparse
import asyncio
from collections import Counter, defaultdict
import getpass
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from openai import AsyncOpenAI

from best_memory import AccessContext, SpaceRef
from audit_local_archive import archived_omni_delivery, archived_omni_question
import configured_candidate as configured
from benchmark_env import execution_environment
from local_evaluation import history_directory, RecallArchive, save_history, save_question, write_json
import omni_dialogue as omni
import omni_delivery
import omni_persona as persona
from omni_persona_memos import MEMOS, verify_answer
from onnx_embedding import LocalE5
from paired_round_report import paired
from product_baseline import fingerprint
from product_report import group_interval, timings


ARCHIVED_DELIVERY = "local-per-history-v1"


def inputs(args, selection):
    """以原始 Omni 题单、已审计的竞品回执及生效 SDK 约束固定比较。"""
    native, tasks = persona.inputs(args.root)
    source = args.reference / "paired.json"
    audit_source = args.reference / "verification.json"
    old = json.loads(source.read_bytes())
    audit = json.loads(audit_source.read_bytes())
    reference = old["protocol"]
    found = {row["row_idx"]: row for row in old["rows"]}
    prior = reference["baseline"]
    source_sha = omni.digest(source)
    if (source_sha != audit["receipt_sha256"] or audit["attempted"] != len(found)
            or len(found) != len(old["rows"]) or reference["scope"] != "exposed-persona-omni-v1"
            or (reference["runtime"]["budget"], reference["runtime"]["limit"]) != (args.budget, args.limit)
            or any(prior[key] != native[key] for key in (
                "units_sha256", "omni_revision", "csv_sha256", "ledger_sha256", "archive_sha256",
                "model", "answer_thinking", "answer_max_tokens",
            ))):
        raise ValueError("MemOS receipt does not match the audited native Persona panel")
    selected = []
    for identity, *task in tasks[:args.count]:
        case = {key: value for key, value in identity.items() if key != "arm_order"}
        row = found.get(case["row_idx"])
        if row is None or (row["case"], row["index"]) != (case["case"], case["index"]):
            raise ValueError("MemOS question identity differs")
        selected.append(((case, *task), row["arms"][MEMOS]))
    protocol = {
        **{key: native[key] for key in ("model", "answer_thinking", "answer_max_tokens", "omni_revision")},
        "evaluation": configured.evaluation(args, selection), "budget": args.budget, "limit": args.limit,
        "reference_sha256": source_sha, "reference_audit_sha256": omni.digest(audit_source),
        "endpoint_sha256": reference["endpoint_sha256"], "runner_sha256": omni.digest(Path(__file__)),
        "units_sha256": fingerprint([task[0] for task, _ in selected]), "count": args.count,
        "scope": "exposed-persona-advanced-development", "formal": False, "environment": execution_environment(),
    }
    return protocol, selected


async def run_case(args, selection, protocol, task, embedding, client):
    rows, assembly = await run_history(args, selection, protocol, [task], embedding, client)
    return rows[0], assembly


async def run_history(args, selection, protocol, tasks, embedding, client, *, receipts=None):
    """完整历史只形成一次。每题调用只读入口，独立构造原生作答请求。"""
    from personamem_v2.pm_responses import extract_choice_answer, pm_response

    first, path, *_ = tasks[0]
    case = first["case"]
    space = SpaceRef("evaluation", case)
    access = AccessContext(space.tenant_id, case, {space}, {space})
    messages = persona.history(path)
    originals = {row[1]: row for row in messages}
    directory = history_directory(args, case)
    if any(directory.iterdir()):
        # 尚无逐题回执的历史可能已经写入部分记忆。保留现场，让本次评估从空状态开始。
        directory.rename(directory.with_name(f"incomplete-{directory.name}-{uuid4().hex}"))
        directory.mkdir(mode=0o700)
    rows = []
    async with configured.open_candidate(args, selection, embedding, client, checkpointed=True,
                                          storage_root=directory) as (app, model, assembly):
        start = perf_counter()
        formation = {}
        if receipts is not None:
            formation_start = len(client.audit), len(embedding.audit)
        try:
            await omni.ingest(app.engine, access, space, messages, vectors=True)
            formation["formation_ms"] = (perf_counter() - start) * 1000
        except Exception as error:
            formation.update(error=type(error).__name__, error_stage="formation")
        formation["formation_calls"] = model.calls
        if receipts is not None:
            receipts["formation"] = (client.audit[formation_start[0]:], embedding.audit[formation_start[1]:])
        archive = RecallArchive(app.engine.recall_strategy)
        for i, (identity, _, query, options, label, _) in enumerate(tasks):
            arm = formation.copy() if i == 0 else {k: formation[k] for k in ("error", "error_stage") if k in formation}
            requests, recall_state = {}, {}
            context, delivered = "", ()
            stage = "recall"
            start = perf_counter()
            start_calls = model.calls
            if receipts is not None:
                audit_start = len(client.audit), len(embedding.audit)
            if "error" not in arm:
                try:
                    with archive.capture() as (trace, recall_state):
                        hits = await app.engine.recall(access, query, args.budget, limit=args.limit, trace=trace,
                                                       overhead=lambda evidence, _: len(evidence.speaker) + 4)
                    context, refs = omni.render_context(hits, args.budget, None, ref_name=configured.reference)
                    hit_by_ref = {configured.reference(hit.ref): hit for hit in hits}
                    delivered = [hit_by_ref[ref] for ref in refs]
                    if any(hit.request_only for hit in delivered):
                        raise ValueError("Candidate evidence cannot be retained for native verification")
                    recipe = omni_delivery.delivery_recipe(hits, refs, context, space, originals, args.budget)
                    if recipe is None:
                        arm["delivery_archive"] = ARCHIVED_DELIVERY
                    else:
                        arm["candidate_delivery"] = recipe
                    arm.update(recall_ms=(perf_counter() - start) * 1000, evidence=refs,
                               context_sha256=sha256(context.encode()).hexdigest(), context_chars=len(context))
                    stage = "answer"
                    answer, _ = await pm_response(omni.DialogueCall(client, protocol, arm, "answer", requests),
                                                   args.model, context, query, options)
                    arm.update(answer=answer, correct=extract_choice_answer(answer, label)[0])
                except Exception as error:
                    arm.update(error=type(error).__name__, error_stage=stage)
            arm["recall_calls"] = model.calls - start_calls
            if receipts is not None:
                receipts[identity["row_idx"]] = (client.audit[audit_start[0]:], embedding.audit[audit_start[1]:])
            row = {**identity, "arms": {configured.CONFIGURED: arm}}
            save_question(directory, identity["index"], question={"text": query, "options": options, "reference": label},
                          context=context, selected=delivered, recall=recall_state, requests=requests, results=row)
            rows.append(row)
        await save_history(directory, case, app.engine, access)
    return rows, assembly


async def verify(protocol, selected, rows, *, receipt=None):
    """从原历史还原 SDK 实际交付，按冻结模板独立重放两侧的原生评分。"""
    scopes = {task[0]["row_idx"]: (task, reference) for task, reference in selected}
    if not rows.keys() <= scopes.keys():
        raise ValueError("Unexpected candidate question")
    joined, verified = [], Counter()
    for number, row in rows.items():
        (identity, path, query, options, label, _), reference = scopes[number]
        if any(row[key] != value for key, value in identity.items()):
            raise ValueError("Candidate question identity differs")
        arm = row["arms"][configured.CONFIGURED]
        if (type(arm.get("correct")) is bool) == ("error" in arm):
            raise ValueError("Candidate must record either a native grade or an error")
        context = None
        if "delivery_archive" in arm:
            if receipt is None or arm["delivery_archive"] != ARCHIVED_DELIVERY or "candidate_delivery" in arm:
                raise ValueError("Expected the retained Persona delivery archive")
            directory, saved = archived_omni_question(receipt, row["case"], row["index"])
            expected = {**row, "arms": {configured.CONFIGURED: arm}}
            if saved.get("results") != expected:
                raise ValueError("Archived question differs from the Persona receipt")
            context, refs = archived_omni_delivery(directory, saved["evidence"], row["case"], protocol["budget"])
            if context != saved["context"]:
                raise ValueError("Reconstructed Persona context differs from its archive")
        elif "candidate_delivery" in arm:
            space = SpaceRef("evaluation", identity["case"])
            originals = {r[1]: r for r in persona.history(path)}
            context, refs = omni_delivery.replay_delivery(arm["candidate_delivery"], space, originals, protocol["budget"])
        if context is not None:
            if refs != arm["evidence"] or sha256(context.encode()).hexdigest() != arm["context_sha256"]:
                raise ValueError("Candidate delivery differs")
            verified["contexts"] += 1
            verified["candidate_grades"] += await verify_answer(protocol, query, options, label, context, arm)
        elif "error" not in arm:
            raise ValueError("Missing candidate evidence")
        verified["memos_grades"] += await verify_answer(protocol, query, options, label, reference.get("context"), reference)
        joined.append({**identity, "arms": {MEMOS: reference, configured.CONFIGURED: arm}})
    deltas = defaultdict(list)
    for r in joined:
        if all(type(a.get("correct")) is bool for a in r["arms"].values()):
            deltas[r["case"]].append(int(r["arms"][configured.CONFIGURED]["correct"]) - int(r["arms"][MEMOS]["correct"]))
    arms = [row["arms"][configured.CONFIGURED] for row in rows.values()]
    return {**paired(joined, MEMOS, configured.CONFIGURED), "intended": protocol["count"], "verified": verified,
            "group_bootstrap_95": group_interval(deltas),
            "candidate_failures": Counter(f"{a['error_stage']}:{a['error']}" for a in arms if "error" in a),
            "calls": {k: sum(a.get(k, 0) for a in arms) for k in ("formation_calls", "recall_calls", "answer_calls")},
            "timings_ms": {k: timings([a[k] for a in arms if k in a]) for k in ("formation_ms", "recall_ms")}}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("run", "verify"))
    for name in ("root", "reference", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--count", default=5, type=int)
    args = parser.parse_args()
    if not 1 <= args.count <= persona.COUNT:
        parser.error("Invalid question count")
    args.model, args.budget, args.limit = persona.MODEL, persona.BUDGET, persona.LIMIT
    args.embedding_dir = args.root / "models/multilingual-e5-small"
    args.candidate_preset, args.candidate_factory, args.candidate_config = configured.QWEN_PRESET.name, None, None
    args.local_archive = True
    selection = configured.request(args)
    protocol, selected = inputs(args, selection)
    assembly, rows = None, {}
    if args.output.exists():
        saved = json.loads(args.output.read_bytes())
        assembly = saved["candidate_assembly"]
        rows = {row["row_idx"]: row for row in saved["rows"]}
        if saved["protocol"] != protocol or len(rows) != len(saved["rows"]):
            raise ValueError("Candidate checkpoint protocol differs")
        configured.assembly_stats({**saved, "rows": [r["arms"][configured.CONFIGURED] for r in rows.values()]})
        await verify(protocol, selected, rows, receipt=args.output)
    if args.phase == "run":
        endpoint = os.environ["MODEL_ENDPOINT"]
        if sha256(endpoint.encode()).hexdigest() != protocol["endpoint_sha256"]:
            raise ValueError("Expected the same model endpoint as the audited comparison")
        token = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model API key: ")
        embedding = LocalE5(args.embedding_dir, cache_queries=False)
        async with AsyncOpenAI(base_url=endpoint, api_key=token, timeout=180, max_retries=0) as client:
            for task, _ in selected:
                number = task[0]["row_idx"]
                if number in rows:
                    continue
                row, actual = await run_case(args, selection, protocol, task, embedding, client)
                if assembly is not None and fingerprint(actual) != fingerprint(assembly):
                    raise ValueError("Candidate assembly differs across histories")
                assembly = actual
                rows[number] = row
                omni.atomic_json(args.output, {"protocol": protocol, "candidate_assembly": assembly,
                                               "rows": list(rows.values())})
                print("candidate", len(rows), "/", args.count, flush=True)
    elif not rows:
        raise FileNotFoundError(args.output)
    report = await verify(protocol, selected, rows, receipt=args.output)
    report = {"receipt_sha256": omni.digest(args.output), "protocol": protocol, **report}
    write_json(args.output.with_suffix(".verification.json"), report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
