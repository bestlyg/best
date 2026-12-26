"""在冻结 LoCoMo 开发题上比较持久化 Advanced 和 Counterparts Conan。"""

import argparse
import asyncio
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import sqlite3

from answer_dialogue_limit import audit, run, verify_exchange
from answer_dialogue_memos import add_answer_jobs, frozen_inputs
from benchmark_order import candidate_first_questions
from configured_candidate import CONFIGURED
from evaluation_tiers import valid_arm
from generation_gate import GenerationGate
from local_evaluation import write_json
from omni_dialogue import cases as dialogue_cases, load_omni
from product_baseline import fingerprint
from product_report import timings
from replay_composition_archive import compose
from replay_dialogue_composition import archived_sdk, frozen_rows, offline_composer
from replay_omni_contexts import verified_candidate_dialogue_context
from best_memory import SpaceRef
from best_memory.plugins.retrieval.composition import EvidenceComposer
from configured_candidate import reference
from omni_delivery import render_context


COMPETITOR = "counterparts-conan"
BRIDGE = "4521e7f61759768d1dfccc829e6ad9756f9d259a"


def wire_digest(value):
    """复现原生桥接使用 UTF-8 原文生成的摘要。"""
    wire = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(wire.encode()).hexdigest()


def read_control(files, dataset, approved, protocol):
    """核对完整写入历史、实际向量库和查询交付，再允许原生答题。"""
    plan_path, writes_path, retrieval_path, search_audit, store = files
    raw = {name: path.read_bytes() for name, path in
           (("plan", plan_path), ("writes", writes_path), ("retrieval", retrieval_path))}
    plan, writes, retrieval = (json.loads(raw[name]) for name in raw)
    case = plan["case"]
    if (case not in dataset or case != retrieval["case"] or plan["bridge"] != BRIDGE
            or plan["dataset_sha256"] != protocol["dataset_sha256"]
            or plan["gateway_sha256"] != protocol["expected_endpoint_sha256"]
            or plan["native_top_k"] != 20):
        raise ValueError("Counterparts uses a different bridge, development history or gateway")
    conversation = dataset[case]["conversation"]
    sessions = []
    for name, turns in conversation.items():
        if not name.startswith("session_") or not name.removeprefix("session_").isdigit():
            continue
        time = datetime.strptime(conversation[f"{name}_date_time"].replace(",", ""), "%I:%M %p on %d %B %Y")
        payload = {"speaker_a": conversation["speaker_a"], "speaker_b": conversation["speaker_b"],
                   "session_key": name, "chat_time": time.replace(tzinfo=timezone.utc).isoformat(), "turns": turns}
        sessions.append((time, int(name.removeprefix("session_")), name, len(turns), wire_digest(payload)))
    history = [{"key": name, "count": size, "sha256": digest} for _, _, name, size, digest in sorted(sessions)]
    if not history or plan["sessions"] != history or len(writes) != len(history):
        raise ValueError("Counterparts did not write the complete original history")
    for unit, row in zip(history, writes, strict=True):
        successful = [call for call in row["generation"] if "returned_model" in call]
        if (row["key"] != unit["key"] or row["input_sha256"] != unit["sha256"] or not row["write"]["ok"]
                or not successful or any(call["model"] != protocol["model"]
                or call["returned_model"] != protocol["model"] for call in successful)):
            raise ValueError("Counterparts history or actual writer model differs from the planned one")
    meta_bytes = (store / "meta.json").read_bytes()
    meta = json.loads(meta_bytes)
    if (meta["sessions"] != [row["key"] for row in history] or meta["writerModel"] != protocol["model"]
            or meta["counterparts"] != "0.4.8" or retrieval["completed_sessions"] != len(history)
            or meta["memories"] != sum(row["write"]["memories"] for row in writes)
            or meta["chapters"] != sum(row["write"]["chapters"] for row in writes)):
        raise ValueError("Counterparts store differs from its writer receipts")
    cache = store / "store/cache/cache.sqlite"
    with closing(sqlite3.connect(cache.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        tag, = db.execute("SELECT value FROM cache_meta WHERE key = 'embedder'").fetchone()
        dimensions = db.execute("SELECT dim, length(vec), count(*) FROM embeddings GROUP BY dim, length(vec)").fetchall()
    if (tag != "Conan-embedding-v1-0@1792" or not dimensions
            or any(dim != 1792 or size != 4 * dim for dim, size, _ in dimensions)):
        raise ValueError("Counterparts store does not contain the shared Conan vectors")

    # 完整历史的归档可供后来冻结的子集使用。先核对全部原生检索及向量收件，再取交集。
    (_, _, questions), = dialogue_cases("locomo", [dataset[case]])
    official_queries = {index: query for index, query, *_ in questions}
    choices, seen, expected_inputs = {}, set(), []
    for item, delivered in zip(plan["questions"], retrieval["retrieval"], strict=True):
        index = item["index"]
        key = case, index
        query = official_queries.get(index)
        native = delivered["native_result"]
        text = native["text"]
        if (index in seen or query is None or item["sha256"] != wire_digest(query)
                or query != delivered["question"] or not native["ok"]
                or not isinstance(text, str) or len(text) > protocol["budget"]):
            raise ValueError("Counterparts retrieval differs from the selected development question or budget")
        seen.add(index)
        expected_inputs.append(wire_digest([query]))
        if key in approved:
            if approved[key][0][1] != query:
                raise ValueError("Candidate and Counterparts use different native queries")
            choices[key] = (text, native["ms"])
    if not choices:
        raise ValueError("Counterparts has no checked questions")
    receipt_bytes = search_audit.read_bytes()
    received = [json.loads(line) for line in receipt_bytes.splitlines()]
    actual_calls = received[-len(expected_inputs):]
    if (len(actual_calls) != len(expected_inputs)
            or any(call.get("model") != "Conan-embedding-v1" or call.get("response_model") != "Conan-embedding-v1-0"
                   or call.get("dimension") != 1792 or call.get("count") != 1 or call.get("input_sha256") != expected
                   for call, expected in zip(actual_calls, expected_inputs, strict=True))):
        raise ValueError("Counterparts is missing verified Conan receipts for its actual queries")
    proofs = {name: sha256(value).hexdigest() for name, value in raw.items()}
    proofs["search_receipts"] = sha256(receipt_bytes).hexdigest()
    proof = {"case": case, "sha256": proofs, "metadata_sha256": sha256(meta_bytes).hexdigest(),
             "sessions": len(history), "vectors": sum(count for _, _, count in dimensions)}
    if len(choices) < len(seen):
        proof.update(archived_queries=len(seen), selected_queries=len(choices))
    return choices, proof


def advanced_answer_reuse(source: Path, protocol, prepared):
    """仅在原生答题协议和实际入模内容相同的题上复用已完成的 Advanced 答题。"""
    raw = source.read_bytes()
    previous = json.loads(raw)
    prior = previous["protocol"]
    comparable = ("kind", "model", "budget", "limit", "answer_thinking", "judge_thinking", "answer_max_tokens",
                  "judge_max_tokens", "omni_commit", "dataset_sha256", "shared_gateway", "formal")
    if (any(prior[key] != protocol[key] for key in comparable)
            or prior["endpoint_sha256"] != protocol["expected_endpoint_sha256"]):
        raise ValueError("Archived Advanced answers use a different native dialogue protocol")
    archived = {(row["case"], row["index"]): row["arms"][CONFIGURED] for row in previous["rows"]}
    if len(archived) != len(previous["rows"]):
        raise ValueError("Duplicate questions in archived Advanced answers")
    reused = {}
    for key, _, _, pools in prepared:
        saved = archived.get(key)
        if saved is None or not valid_arm(saved):
            continue
        if saved["context_sha256"] != pools[CONFIGURED]["context_sha256"]:
            raise ValueError(f"Archived Advanced answer uses a different context: {key}")
        reused[key] = {CONFIGURED: saved}
    if not reused:
        raise ValueError("No reusable Advanced answers match the selected questions")
    protocol["advanced_answer_reuse"] = {"sha256": sha256(raw).hexdigest(), "matched": len(reused)}
    return reused


async def main(args):
    document = json.loads(args.source.read_bytes())
    screen = document["protocol"]["screening"]
    args.count = len(screen["units"])
    full_development = bool(screen.get("all_development_histories"))
    approved, _, protocol, models, _, host = await frozen_inputs(args, prefetch=full_development)
    gate = GenerationGate(args.generation_gate)
    cases = {case for case, _ in approved}
    dataset = {row["sample_id"]: row for row in json.loads(args.dataset.read_bytes()) if row["sample_id"] in cases}
    retrieved, controls = {}, []
    for paths in args.control:
        items, proof = read_control(paths, dataset, approved, protocol)
        if retrieved.keys() & items.keys() or any(row["case"] == proof["case"] for row in controls):
            raise ValueError("Counterparts histories or questions overlap")
        retrieved.update(items)
        controls.append(proof)
    rows = frozen_rows(document, len(document["rows"]), allow_parallel=True)
    by_key = {(row["case"], row["index"]): row for row in rows}
    available = Counter(case for case, _ in by_key)
    planned = Counter(case for case, _ in approved)
    if any(available[case] != planned[case] for case, _ in retrieved):
        raise ValueError("The Advanced archive lacks a complete selected history")
    composer_graph = None
    composer_config = getattr(args, "composer_config", None)
    if composer_config is not None:
        sdk = archived_sdk(document)
        composer_graph = offline_composer(sdk, composer_config.read_bytes())
        protocol["composer_config_sha256"] = sha256(composer_config.read_bytes()).hexdigest()
    protocol.update(comparator=COMPETITOR, driver_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                    generation_gate_sha256=gate.identity, count=len(retrieved), controls=controls)
    first = candidate_first_questions(list(approved), protocol["seed"])
    prepared, excluded = [], []
    trace = []
    source_root = args.source.resolve().parent
    def overhead(item, _):
        return (len(item.occurred_at.isoformat()) if item.occurred_at else 0) + len(item.speaker) + 4

    for key, (question, archived_context) in approved.items():
        if key not in retrieved:
            continue
        row = by_key[key]
        arm = row["arms"][CONFIGURED]
        advanced = (verified_candidate_dialogue_context(args.source, row, models, protocol["budget"])
                    if full_development else archived_context)
        if advanced is None or not models.verify_receipts(arm["auxiliary_audit"]):
            excluded.append({"case": key[0], "index": key[1], "reason": "unverified_candidate_delivery"})
            continue
        if composer_graph is not None:
            case, index = key
            qpath = (source_root / "tasks" / args.source.stem / ("history-" + fingerprint(case)[:20])
                     / "questions" / (fingerprint(index)[:20] + ".json"))
            saved = json.loads(qpath.read_bytes())
            if saved["recall"].get("archive_state") == "retention_blocked":
                excluded.append({"case": case, "index": index, "reason": "retention_blocked"})
                continue
            binding, bindings, store_name, filters = composer_graph
            deliveries = await compose(
                qpath, saved, question[1], SpaceRef("evaluation", case), document["protocol"],
                lambda app: {CONFIGURED: app.runtime.get(binding, EvidenceComposer)}, overhead,
                bindings=bindings, store_name=store_name, composition_filters={CONFIGURED: filters},
            )
            selected, _ = deliveries[CONFIGURED]
            if any(item.request_only for item in selected):
                raise ValueError("Temporary evidence cannot enter a frozen native comparison")
            advanced, _ = render_context(selected, protocol["budget"], None, ref_name=reference)
        competitor, latency = retrieved[key]
        order = (CONFIGURED, COMPETITOR) if key in first else (COMPETITOR, CONFIGURED)
        by_arm = {CONFIGURED: advanced, COMPETITOR: competitor}
        contexts = {name: by_arm[name] for name in order}
        pools = {name: {"context_sha256": sha256(value.encode()).hexdigest()} for name, value in contexts.items()}
        prepared.append((key, question, contexts, pools))
        trace.append({"unit": list(key), "recall_ms": {CONFIGURED: arm["recall_ms"], COMPETITOR: latency},
                      "arms": {name: {**pools[name], "context": contexts[name]} for name in order}})
    if excluded:
        protocol["retrieval_excluded"] = excluded
    if not prepared:
        raise ValueError("No verified candidate delivery is available for native comparison")
    reused = advanced_answer_reuse(args.reuse_advanced_from, protocol, prepared) if args.reuse_advanced_from else {}
    official = load_omni(args.omni)
    if args.prepare_only and reused:
        for key, question, contexts, _ in prepared:
            if key in reused:
                await verify_exchange(protocol, official, question, contexts[CONFIGURED], reused[key][CONFIGURED],
                                      gateway_receipts=True)
    if args.audit_only:
        if (json.loads((args.output / "plan.json").read_bytes()) != protocol
                or json.loads((args.output / "contexts.json").read_bytes()) != trace):
            raise ValueError("Counterparts scoring plan or contexts changed")
    else:
        args.output.mkdir(mode=0o700)
        write_json(args.output / "plan.json", protocol)
        write_json(args.output / "contexts.json", trace)
    if args.prepare_only:
        print(json.dumps({"histories": len(controls), "planned": len(retrieved), "checked_questions": len(trace),
                          "retrieval_excluded": len(excluded), "reused_advanced": len(reused)}))
        return 0
    native = args.output / "native.json"
    if not args.audit_only:
        endpoint = os.environ["MODEL_ENDPOINT"]
        if (fingerprint(endpoint) != protocol["expected_endpoint_sha256"] or host != platform.node()
                or not (gate.directory / "limit").is_file()):
            raise ValueError("Counterparts scoring must use the frozen host, gateway and shared gate")
        gate.metrics = args.output / "generation.jsonl"
        await run(native, prepared, protocol, official, endpoint, generation_gate=gate,
                  resume_from=args.resume_native_from, reused=reused)
    proof = await audit(native, prepared, protocol, official, profiles=(COMPETITOR, CONFIGURED),
                        endpoint_sha256=protocol["expected_endpoint_sha256"], reused=reused)
    proof.update(planned=len(retrieved), retrieval_excluded=excluded)
    proof["recall_ms"] = {name: timings([row["recall_ms"][name] for row in trace])
                          for name in (CONFIGURED, COMPETITOR)}
    if args.audit_only:
        if proof != json.loads((args.output / "verification.json").read_bytes()):
            raise ValueError("Counterparts native verification differs from the saved result")
    else:
        write_json(args.output / "verification.json", proof)
        valid = proof["valid"]
        latency = "\n".join(f"| {name} | {item['n']} | {item['p50']:.2f} | {item['p95']:.2f} | {item['p99']:.2f} |"
                            for name, item in proof["recall_ms"].items())
        (args.output / "report.md").write_text(
            f"# LoCoMo Counterparts 原生开发配对\n\n共同有效 {valid}/{len(retrieved)} 对。"
            f"实际答题 {len(trace)} 对，检索未通过核验 {len(excluded)} 对。"
            f"Advanced 正确 {proof['candidate_correct']} 题，Counterparts Conan 正确 {proof['baseline_correct']} 题，"
            f"Advanced {proof['wins']} 胜、{proof['losses']} 负。双方共用 Qwen 和 Conan，各自保留排名与组装。\n\n"
            "| 召回毫秒 | 样本 | P50 | P95 | P99 |\n| --- | ---: | ---: | ---: | ---: |\n"
            f"{latency}\n\n"
            "[冻结计划](plan.json) · [实际上下文](contexts.json) · [原生回执](native.json) · "
            "[独立复核](verification.json)\n", encoding="utf-8")
    print(json.dumps(proof, ensure_ascii=False))
    return 0 if proof["valid"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.set_defaults(published_archive=None)
    for key in ("source", "panels", "dataset", "omni", "auxiliary-config", "generation-gate", "output"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    parser.add_argument("--control", type=Path, nargs=5, action="append", required=True,
                        metavar=("PLAN", "WRITES", "RETRIEVAL", "SEARCH_AUDIT", "STORE"))
    parser.add_argument("--resume-native-from", type=Path, action="append")
    parser.add_argument("--reuse-advanced-from", type=Path, help="Use checked Advanced responses from a native.json receipt")
    parser.add_argument("--composer-config", type=Path, help="Optional SDK composer TOML overlay applied to verified candidate archives")
    add_answer_jobs(parser)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only", action="store_true")
    mode.add_argument("--audit-only", action="store_true")
    options = parser.parse_args()
    if options.resume_native_from and (options.prepare_only or options.audit_only):
        parser.error("--resume-native-from requires live scoring")
    raise SystemExit(asyncio.run(main(options)))
