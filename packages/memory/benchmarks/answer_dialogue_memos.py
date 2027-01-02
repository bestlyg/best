"""在冻结 Advanced 交付上原生写入、检索并配对重答 MemOS OSS。"""

import argparse
import asyncio
from collections import Counter
from hashlib import sha256
import json
import os
import platform
import re
import sys
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit

import httpx

from answer_dialogue_limit import audit, run
from auxiliary_models import AUXILIARY_RETRY_POLICY, AuxiliaryModels, DEFAULT_PATH
from benchmark_order import candidate_first_questions, check_arm_order
from configured_candidate import CONFIGURED, assembly_stats
from generation_gate import GenerationGate
from generation_transport import GENERATION_TRANSPORT
from local_evaluation import write_json
from omni_dialogue import cases, digest, load_omni
from omni_persona_matched_memos import GATEWAY_AUDIT, audit_tail, verified_gateway_calls
from product_baseline import MODEL, fingerprint
from project_sota import MEMOS, shared_environment, verdict
from product_compare import MemOSMemory
from qdrant_readiness import GRAPH_STORAGE_AUDIT, STORAGE_AUDITS, record_storage, storage_verified
from qdrant_readiness import STORAGE_AUDIT as STORAGE_AUDIT  # noqa: PLC0414 (frozen orchestration imports)
from replay_omni_contexts import (
    closed_history_rows, replay_rows, supports_closed_history_replay, verified_candidate_dialogue_context,
    verify_shared_models,
)
from screen_sampling_audit import verify_dialogue_draw
from speed_policy import SpeedPolicy


MEMOS_RECALL_INPUT = "product-search-query-utf8-sha256-v1"


def whole_history_slice(units, offset, count):
    """Select whole histories by first occurrence, preserving frozen question order."""
    sizes = {}
    for case, _ in units:
        sizes[case] = sizes.get(case, 0) + 1
    selected = set()
    total = 0
    for case, size in list(sizes.items())[offset:]:
        selected.add(case)
        total += size
        if total >= count:
            break
    if total < count:
        raise ValueError("The history slice exceeds the frozen question list")
    if total > count:
        raise ValueError("The question count would split a frozen history")
    return [unit for unit in units if unit[0] in selected]


def add_answer_jobs(parser):
    """只并行已冻结上下文的独立题对。共享准入仍逐次限制答题和裁判请求。"""
    settings = SpeedPolicy.from_file(Path(__file__).with_name("speed_policy.toml")).settings
    ceiling = settings.boost[-1][1]
    parser.add_argument("--answer-jobs", type=int, choices=range(1, ceiling + 1), default=ceiling,
                        help="Maximum independent pairs in flight, subject to the shared generation gate")


async def frozen_inputs(args, *, reuse=False, prefetch=False):
    """从完整原生回执冻结开发题前缀，验证 SDK 实际交付和共享模型调用。"""
    snapshot = getattr(args, "source_snapshot", None)
    source = (snapshot or args.source).read_bytes()
    document = json.loads(source)
    protocol = document["protocol"]
    screen = protocol.get("screening", {})
    names = protocol["profiles"]
    if (protocol["split"] != "dev" or not screen or screen["formal"] or screen.get("reused")
            or protocol["model"] != MODEL or names[-1] != CONFIGURED
            or not 1 <= args.count <= (protocol["questions"] if prefetch else len(document["rows"]))):
        raise ValueError("Expected a persistent shared-model Advanced development receipt")
    if reuse and protocol.get("native_answer_archive"):
        raise ValueError("A native context archive has no previous candidate answers to reuse")
    units = [tuple(unit) for unit in screen["units"]]
    check_arm_order(protocol["arm_order"], document["rows"], units, protocol["seed"], names)
    history_offset = getattr(args, "history_offset", None)
    closed_units = None
    if history_offset is not None:
        if type(history_offset) is not int or history_offset < 0:
            raise ValueError("Expected a nonnegative history offset")
        selected_units = whole_history_slice(units, history_offset, args.count)
        if supports_closed_history_replay(protocol):
            closed_units = selected_units
        elif not prefetch and len(document["rows"]) != len(units):
            raise ValueError("Scoring a history slice requires a completed development receipt")
    else:
        selected_units = units[:args.count]
    if snapshot is not None:
        if prefetch or reuse or closed_units is None:
            raise ValueError("Candidate snapshots require fresh scoring of complete development histories")
        current = json.loads(args.source.read_bytes())
        if (current["protocol"] != protocol or current.get("candidate_assembly") != document.get("candidate_assembly")
                or closed_history_rows(current, closed_units) != closed_history_rows(document, closed_units)):
            raise ValueError("Candidate snapshot differs from the live history archive")
    if not prefetch:
        await replay_rows(document, args.panels, args.dataset, args.omni, args.published_archive,
                          local_receipt=args.source, closed_units=closed_units)
        if protocol.get("native_answer_archive"):
            assembly_stats(document)
    manifest = args.source.parent / "auxiliary/manifest.json"
    verify_shared_models(manifest, document)
    spec = AuxiliaryModels.load(args.auxiliary_config)
    if spec != AuxiliaryModels(**json.loads(manifest.read_bytes())["configuration"]):
        raise ValueError("Opponent auxiliary model configuration differs from Advanced")
    selected = set(selected_units)
    rows = {(r["case"], r["index"]): r for r in document["rows"]}
    histories, questions = {}, {}
    raw = json.loads(args.dataset.read_bytes())
    longmem_development = protocol["kind"] == "longmemeval-s" and (prefetch or closed_units is not None)
    if prefetch or longmem_development:
        panel = json.loads(args.panels.read_bytes())
        full_units = list(map(tuple, panel["panels"]["dev"]))
    if screen.get("all_development_histories"):
        from omni_dialogue import all_development_dialogues

        data, _, isolation = all_development_dialogues(raw, protocol["seed"])
    elif longmem_development:
        development_cases = {case for case, _ in full_units}
        # 抽样复核和竞品准备都会读取历史。只保留冻结开发池，避免触及留出历史。
        data = list(cases(protocol["kind"], [row for row in raw if row["question_id"] in development_cases]))
        isolation = None
    else:
        data, isolation = cases(protocol["kind"], raw), None
    if prefetch:
        full_locomo = (protocol["kind"] == "locomo" and isolation is not None
                       and isolation == panel.get("evidence_isolation") == protocol.get("evidence_isolation")
                       and len(units) == len(full_units) and set(units) == set(full_units))
        longmem_prefix = (protocol["kind"] == "longmemeval-s" and protocol.get("native_answer_archive")
                          and screen["tier"] == "dev-pool" and screen.get("development_prefix") == len(units))
        if (not (full_locomo or longmem_prefix) or len(units) != protocol["questions"]
                or len(set(units)) != len(units)
                or digest(args.dataset) != protocol["dataset"]):
            raise ValueError("Prefetch requires full LoCoMo development histories or a frozen LongMemEval-S prefix")
        verify_dialogue_draw(protocol, args.panels, data)
    for case, history, group in data:
        if any((case, q[0]) in selected for q in group):
            histories[case] = history
            questions.update(((case, q[0]), q) for q in group if (case, q[0]) in selected)

    prepared, archived = {}, {}
    for key in selected_units:
        if prefetch:
            prepared[key] = (questions[key], None)
            continue
        row = rows[key]
        arm = row["arms"][CONFIGURED]
        # 写入或召回失败保留题目。旧答题或裁判失败的题仍可使用已验证的上下文重答。
        context = verified_candidate_dialogue_context(args.source, row, spec, protocol["budget"])
        prepared[key] = (questions[key], context)
        if reuse and context is not None and "error" not in arm:
            result = {name: arm[name] for name in ("context_sha256", "answer", "answer_calls",
                                                   "answer_exchange", "judge_calls", "judge_exchange",
                                                   "judge_output", "correct")}
            # 在线审计开头可能有召回调用。只复用两段完整的原生答题和判分。
            recall = row["recall_calls"]
            calls = arm["generation_audit"][recall:]
            answer_calls, judge_calls = result["answer_calls"], result["judge_calls"]
            if (answer_calls > 0 and judge_calls > 0 and len(calls) == answer_calls + judge_calls
                    and all(verified_gateway_calls(phase, GATEWAY_AUDIT) and phase[-1]["verified_response"]
                            for phase in (calls[:answer_calls], calls[answer_calls:]))):
                archived[key] = {CONFIGURED: dict(result, generation_audit=calls)}
    base = {key: protocol[key] for key in ("kind", "model", "budget", "limit", "answer_thinking",
                                           "judge_thinking", "answer_max_tokens", "judge_max_tokens",
                                           "omni_commit", "seed")}
    base.update(formal=False, shared_gateway=True, concurrency=args.answer_jobs,
                source_sha256=sha256(source).hexdigest(), dataset_sha256=protocol["dataset"],
                auxiliary_manifest_sha256=digest(manifest), auxiliary_config_sha256=digest(args.auxiliary_config),
                driver_sha256=digest(Path(__file__)), expected_endpoint_sha256=fingerprint(protocol["base_url"]),
                worker_endpoint_sha256=sha256(protocol["base_url"].encode()).hexdigest(),
                advanced_configuration=protocol["evaluation"]["config_sha256"], count=args.count)
    if protocol.get("native_answer_archive"):
        base["advanced_archive_mode"] = protocol["native_answer_archive"]
    if history_offset is not None:
        base["history_offset"] = history_offset
        base["selected_units_sha256"] = fingerprint(selected_units)
    # 原生检索可先于候选归档结算。用不随进度变化的完整候选协议锁定两次入口。
    if prefetch or getattr(args, "prefetched_retrieval", None):
        base["frozen_candidate_protocol_sha256"] = fingerprint(protocol)
    return prepared, histories, base, spec, archived, protocol["environment"]["host"]


def validate_worker(contract, protocol):
    """绑定真实隔离 worker、生成网关、辅助模型、采样和传输策略。"""
    required = {
        "model": protocol["model"], "endpoint_sha256": protocol["worker_endpoint_sha256"],
        "auxiliary_config_sha256": protocol["auxiliary_config_sha256"],
        "max_tokens": 2048, "temperature": 0, "top_p": 1, "thinking": False, "timeout_seconds": 180,
        "generation_gate": protocol["generation_gate_sha256"], "generation_transport": GENERATION_TRANSPORT,
        "auxiliary_transport": AUXILIARY_RETRY_POLICY,
    }
    if any(contract.get(key) != value for key, value in required.items()) or not contract.get("memos_runtime"):
        raise ValueError("MemOS worker differs from the frozen shared-model contract")


async def retrieve(args, histories, prepared, protocol):
    """每份完整可见历史只写入一次，逐题记录原生检索正文和各阶段调用。"""
    parsed = urlsplit(args.worker)
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.port is None
            or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in {"", "/"}):
        raise ValueError("Use a dedicated loopback MemOS worker")
    logs = args.worker_audit
    aux = logs.with_suffix(".auxiliary.jsonl")
    outputs, records, memories = {}, [], {}
    search_inputs = []

    async def capture_search(request):
        if request.url.path == "/product/search":
            body = json.loads(request.content)
            search_inputs.append((body["mem_cube_id"], sha256(body["query"].encode()).hexdigest()))

    async with httpx.AsyncClient(base_url=args.worker, timeout=1800, trust_env=False,
                                 event_hooks={"request": [capture_search]}) as worker:
        contract = (await worker.get("/benchmark-contract")).raise_for_status().json()
        validate_worker(contract, protocol)
        storage_policy = contract.get("storage_audit")
        if storage_policy not in STORAGE_AUDITS:
            raise ValueError("MemOS worker must expose a native storage audit")
        if (contract["audit_file"], contract["auxiliary_audit_file"]) != (logs.name, aux.name):
            raise ValueError("MemOS audit paths differ from the worker contract")
        if logs.stat().st_size or aux.stat().st_size:
            raise ValueError("MemOS comparison requires a fresh worker dedicated to this run")
        target = args.output / "retrieval.json"
        record = {"protocol": protocol, "worker": contract, "histories": outputs, "rows": records,
                  "memos_recall_input": MEMOS_RECALL_INPUT}
        for (case, index), ((_, query, *_), _) in prepared.items():
            if case not in outputs:
                memory = MemOSMemory(worker, "fast", protocol["limit"], protocol["budget"])
                history = histories[case]
                # 会话身份作为不透明分组传入，保留 LongMemEval 重复会话的独立出现。
                messages = [(f"{fingerprint(session)}:{ref}", speaker, at, text)
                            for session, ref, at, speaker, text in history if text]
                formation = outputs[case] = {"history_sha256": fingerprint(
                    [[session, ref, at.isoformat(), speaker, text] for session, ref, at, speaker, text in history]),
                    "source_rows": len(messages), "cube": memory.user}
                memories[case] = memory
                elapsed = None
                generation_start, auxiliary_start = len(logs.read_bytes().splitlines()), len(aux.read_bytes().splitlines())
                try:
                    await record_storage(worker, formation, "before_formation", policy=storage_policy)
                    started = perf_counter()
                    await memory.ingest(messages, 0)
                    elapsed = (perf_counter() - started) * 1000
                    await record_storage(worker, formation, "after_formation", populated=True, policy=storage_policy)
                except (httpx.HTTPError, RuntimeError, ValueError) as error:
                    formation["error"] = type(error).__name__
                if elapsed is not None:
                    formation["ms"] = elapsed
                formation["generation"] = audit_tail(logs, generation_start, contract)
                formation["auxiliary"] = [json.loads(line) for line in aux.read_bytes().splitlines()[auxiliary_start:]]
                write_json(target, record)
                print(f"MemOS stored history {len(outputs)}/{len(histories)}", flush=True)
            formation = outputs[case]
            row = {"case": case, "index": index}
            records.append(row)
            if "error" in formation:
                row["error"] = "formation:" + formation["error"]
            else:
                generation_start, auxiliary_start = len(logs.read_bytes().splitlines()), len(aux.read_bytes().splitlines())
                search_inputs.clear()
                try:
                    if storage_policy == GRAPH_STORAGE_AUDIT:
                        await record_storage(worker, row, "before_recall", populated=True, policy=storage_policy)
                    started = perf_counter()
                    context = await memories[case].search(query)
                    row["recall_ms"] = (perf_counter() - started) * 1000
                    await record_storage(worker, row, "after_recall", populated=True, policy=storage_policy)
                except (httpx.HTTPError, RuntimeError, ValueError) as error:
                    row["error"] = "recall:" + type(error).__name__
                else:
                    if search_inputs != [(formation["cube"], sha256(query.encode()).hexdigest())]:
                        raise ValueError("MemOS search request differs from the frozen query or cube")
                    row.update(context=context, context_sha256=sha256(context.encode()).hexdigest(),
                               recall_query_sha256=search_inputs[0][1])
                row["generation"] = audit_tail(logs, generation_start, contract)
                row["auxiliary"] = [json.loads(line) for line in aux.read_bytes().splitlines()[auxiliary_start:]]
            write_json(target, record)
            print(f"MemOS retrieved {len(records)}/{len(prepared)}", flush=True)
        return record


def comparison_plan(record, protocol, prepared, histories, spec, *, arm_order_units=None):
    """从 worker 回执重建可比题；形成或召回失败保留在计划分母。"""
    if record["protocol"] != protocol or set(record["histories"]) != set(histories):
        raise ValueError("MemOS history or model contract changed")
    recall_input = record.get("memos_recall_input")
    if recall_input is not None and recall_input != MEMOS_RECALL_INPUT:
        raise ValueError("Unknown MemOS recall input receipt protocol")
    validate_worker(record["worker"], protocol)
    if len({item["cube"] for item in record["histories"].values()}) != len(histories):
        raise ValueError("Different histories shared a competitor cube")
    for case, history in histories.items():
        formation = record["histories"][case]
        if (formation["history_sha256"] != fingerprint(
                [[session, ref, at.isoformat(), speaker, text] for session, ref, at, speaker, text in history])
                or formation["source_rows"] != sum(bool(item[4]) for item in history)):
            raise ValueError("MemOS write input differs from the original history")
    first = candidate_first_questions(list(prepared) if arm_order_units is None else arm_order_units, protocol["seed"])
    plan, excluded = [], []
    for (key, (question, advanced)), row in zip(prepared.items(), record["rows"], strict=True):
        if key != (row["case"], row["index"]):
            raise ValueError("MemOS result order differs from the frozen panel")
        if (recall_input is not None and "error" not in row
                and row.get("recall_query_sha256") != sha256(question[1].encode()).hexdigest()):
            raise ValueError("MemOS retrieval query differs from the original question")
        formation = record["histories"][key[0]]
        if advanced is None:
            excluded.append({"case": key[0], "index": key[1], "reason": "missing_validated_advanced_context"})
            continue
        if "error" in row:
            excluded.append({"case": key[0], "index": key[1], "reason": row["error"]})
            continue
        if not storage_verified(record["worker"].get("storage_audit"), formation, row):
            excluded.append({"case": key[0], "index": key[1], "reason": "unverified_storage_receipt"})
            continue
        if (not formation["generation"]
                or not verified_gateway_calls(formation["generation"] + row["generation"], GATEWAY_AUDIT)
                or not spec.verify_receipts(formation["auxiliary"] + row["auxiliary"])
                or not any(call["role"] == "embedding" for call in formation["auxiliary"])
                or not any(call["role"] == "rerank" for call in row["auxiliary"])):
            excluded.append({"case": key[0], "index": key[1], "reason": "unverified_model_receipt"})
            continue
        context = row["context"]
        if len(context) > protocol["budget"] or sha256(context.encode()).hexdigest() != row["context_sha256"]:
            raise ValueError("MemOS delivered context differs from its digest or budget")
        order = (CONFIGURED, MEMOS) if key in first else (MEMOS, CONFIGURED)
        pools = {CONFIGURED: advanced, MEMOS: context}
        contexts = {name: pools[name] for name in order}
        plan.append((key, question, contexts,
                     {name: {"context_sha256": sha256(text.encode()).hexdigest()} for name, text in contexts.items()}))
    return plan, excluded


def archived_competitor(path, protocol, prepared, histories, spec):
    """仅重用已独立复核的原生竞品。候选可以变，题序、历史和竞品协议必须一致。"""
    proof = json.loads((path / "verification.json").read_bytes())
    answers = (path / "native.json").read_bytes()
    raw = (path / "retrieval.json").read_bytes()
    prior = json.loads(answers)
    record = json.loads(raw)
    if (proof["receipt_sha256"] != sha256(answers).hexdigest()
            or prior["protocol"]["memos_receipt_sha256"] != sha256(raw).hexdigest()
            or prior["protocol"]["endpoint_sha256"] != protocol["expected_endpoint_sha256"]
            or not proof["valid"] or proof["formal"] or record["worker"].get("storage_audit") not in STORAGE_AUDITS):
        raise ValueError("Unverified competitor archive")
    # 复核写入、检索时用的协议。并行度仅用于已冻结上下文的重答。
    original = record["protocol"]
    if (original.keys() != protocol.keys()
            or any(prior["protocol"].get(key) != value for key, value in original.items())):
        raise ValueError("Competitor retrieval and scoring protocols disagree")
    for key in protocol.keys() - {"source_sha256", "advanced_configuration", "auxiliary_manifest_sha256", "concurrency"}:
        if original[key] != protocol[key]:
            raise ValueError(f"Competitor protocol changed: {key}")
    plan, excluded = comparison_plan(record, original, prepared, histories, spec)
    previous = {}
    for row in prior["rows"]:
        key = (row["case"], row["index"])
        arm = row["arms"][MEMOS]
        if key in previous or key not in prepared:
            raise ValueError("Unexpected archived competitor question")
        previous[key] = arm
    reusable = {}
    for key, _, _, pools in plan:
        arm = previous.get(key)
        if arm is not None and "error" not in arm and type(arm.get("correct")) is bool:
            if arm["context_sha256"] != pools[MEMOS]["context_sha256"]:
                raise ValueError("Competitor answer context changed")
            if not verified_gateway_calls(arm["generation_audit"], GATEWAY_AUDIT):
                raise ValueError("Unverified archived competitor responses")
            reusable[key] = arm
    return raw, plan, excluded, reusable, proof["receipt_sha256"]


def prefetch_protocol(protocol):
    """冻结写入和召回条件，剔除依赖候选完结或仅用于答题的字段。"""
    return {k: v for k, v in protocol.items() if k not in {"source_sha256", "concurrency"}}


def verify_prefetch_protocol(original, expected, *, reuse=False):
    """候选变更时只放开候选装配、归档模式及驱动摘要。其余字段仍精确匹配。"""
    candidate_fields = {"advanced_configuration", "frozen_candidate_protocol_sha256",
                        "advanced_archive_mode", "driver_sha256"} if reuse else set()
    if (not original.get("frozen_candidate_protocol_sha256")
            or not expected.get("frozen_candidate_protocol_sha256")
            or {key: value for key, value in original.items() if key not in candidate_fields}
            != {key: value for key, value in expected.items() if key not in candidate_fields}):
        changed = sorted(key for key in (original.keys() | expected.keys()) - candidate_fields
                         if key not in original or key not in expected or original[key] != expected[key])
        raise ValueError(f"MemOS prefetch contract changed: {', '.join(changed) or 'missing frozen protocol digest'}")


def legacy_prefetch_slice(record, expected, planned, prepared):
    """Bind a complete legacy LongMemEval shard to a contiguous frozen development slice."""
    native = record["protocol"]
    offset, count = native.get("history_offset"), native.get("count")
    source = native.get("source_sha256")
    if (native.get("kind") != "longmemeval-s" or expected.get("kind") != "longmemeval-s"
            or native.get("formal") is not False or expected.get("formal") is not False
            or "frozen_candidate_protocol_sha256" in native
            or not isinstance(source, str) or not re.fullmatch(r"[0-9a-f]{64}", source)
            or type(native.get("concurrency")) is not int or native["concurrency"] < 1
            or type(offset) is not int or offset < 0 or type(count) is not int or count < 1):
        raise ValueError("Expected a complete legacy LongMemEval development retrieval shard")
    if record.get("memos_recall_input") != MEMOS_RECALL_INPUT:
        raise ValueError("Legacy retrieval lacks verified outgoing query provenance")

    parent_units = whole_history_slice(planned, offset, count)
    selected_units = whole_history_slice(planned, expected["history_offset"], expected["count"])
    if ([(row["case"], row["index"]) for row in record["rows"]] != parent_units
            or set(record["histories"]) != {case for case, _ in parent_units}
            or native.get("selected_units_sha256") != fingerprint(parent_units)):
        raise ValueError("Legacy retrieval differs from its declared frozen shard")
    if (not set(selected_units) <= set(parent_units) or selected_units != list(prepared)
            or expected["selected_units_sha256"] != fingerprint(selected_units)):
        raise ValueError("Requested histories do not match a slice of the legacy retrieval")

    scope = {"history_offset", "count", "selected_units_sha256"}
    candidate = {"advanced_configuration", "advanced_archive_mode", "driver_sha256",
                 "frozen_candidate_protocol_sha256"}
    shared_omissions = candidate | scope
    legacy_omissions = shared_omissions | {"source_sha256", "concurrency"}
    native_contract = {key: value for key, value in native.items() if key not in legacy_omissions}
    expected_contract = {key: value for key, value in expected.items() if key not in shared_omissions}
    if native_contract != expected_contract or not expected.get("frozen_candidate_protocol_sha256"):
        raise ValueError("Legacy MemOS retrieval differs from the frozen scoring contract")

    by_unit = dict(zip(parent_units, record["rows"], strict=True))
    return {**record, "protocol": {**native, **{key: expected[key] for key in scope}},
            "rows": [by_unit[key] for key in selected_units],
            "histories": {case: record["histories"][case] for case, _ in selected_units}}


def read_prefetch(path, protocol, prepared, histories, spec, *, reuse=False, require_query_provenance=False,
                  legacy_units=None):
    """重验前置检索，并把确切的原始字节绑定到本轮评分。"""
    raw = path.read_bytes()
    record = json.loads(raw)
    if require_query_provenance and record.get("memos_recall_input") != MEMOS_RECALL_INPUT:
        raise ValueError("Prefetched retrieval lacks verified outgoing query provenance")
    if legacy_units is None:
        verify_prefetch_protocol(record["protocol"], prefetch_protocol(protocol), reuse=reuse)
    else:
        if not reuse:
            raise ValueError("Legacy retrieval requires explicit prefetch reuse")
        record = legacy_prefetch_slice(record, prefetch_protocol(protocol), legacy_units, prepared)
    if record["worker"].get("storage_audit") not in STORAGE_AUDITS:
        raise ValueError("Prefetched MemOS retrieval requires native storage receipts")
    plan, excluded = comparison_plan(record, record["protocol"], prepared, histories, spec, arm_order_units=legacy_units)
    return raw, plan, excluded, record["worker"].get("environment", {}).get("host")


async def missing_answer_plan(root, protocol, prepared, histories, spec, official, *, legacy_units=None):
    """复核原生原件，只选择原配对缺少判分且两侧原文可复建的全部题。"""
    paths = [root / name for name in ("native.json", "verification.json", "retrieval.json")]
    answer_path, proof_path, recall_path = paths
    signature = {path.name: digest(path) for path in paths}
    prior = json.loads(answer_path.read_bytes())
    proof = json.loads(proof_path.read_bytes())
    recall = json.loads(recall_path.read_bytes())
    source = {key: value for key, value in prior["protocol"].items() if key != "endpoint_sha256"}
    original = recall["protocol"]
    if (source["memos_receipt_sha256"] != signature[recall_path.name]
            or proof["receipt_sha256"] != signature[answer_path.name]
            or prior["protocol"]["endpoint_sha256"] != protocol["expected_endpoint_sha256"]
            or recall["worker"].get("storage_audit") not in (None, *STORAGE_AUDITS)
            or "memos_reuse" in source or "advanced_answer_reuse" in source):
        raise ValueError("Incomplete-answer rerun requires verified original retrieval and fresh native answers")
    execution = {"driver_sha256", "generation_gate_sha256", "concurrency"}
    archive_fields = {"memos_receipt_sha256", "memos_prefetch_reused", "memos_legacy_prefetch_reused"}
    if (set(source) - archive_fields != set(protocol)
            or any(source[key] != protocol[key] for key in protocol.keys() - execution)):
        raise ValueError("Original native answers differ from the frozen candidate, questions or model contract")
    if source.get("memos_legacy_prefetch_reused") is True:
        if legacy_units is None or source.get("memos_prefetch_reused") is not True:
            raise ValueError("Legacy comparison requires the original frozen development order")
        expected = prefetch_protocol({key: source[key] for key in protocol})
        recall = legacy_prefetch_slice(recall, expected, legacy_units, prepared)
        original = recall["protocol"]
    elif "frozen_candidate_protocol_sha256" in source:
        verify_prefetch_protocol(original, prefetch_protocol({key: source[key] for key in protocol}),
                                 reuse=source.get("memos_prefetch_reused") is True)
    elif any(source.get(key) != value for key, value in original.items()):
        raise ValueError("Original native recall differs from the scoring contract")
    original_plan, excluded = comparison_plan(recall, original, prepared, histories, spec, arm_order_units=legacy_units)
    verified = await audit(answer_path, original_plan, source, official, profiles=(MEMOS, CONFIGURED),
                           endpoint_sha256=protocol["expected_endpoint_sha256"])
    if proof != {"formal": False, "planned": protocol["count"], "retrieval_excluded": excluded, **verified}:
        raise ValueError("Original native verification differs from the archived report")
    subset = [item for item, row in zip(original_plan, prior["rows"], strict=True)
              if any(type(arm.get("correct")) is not bool for arm in row["arms"].values())]
    if not subset:
        raise ValueError("No missing pair has two verified contexts to reanswer")
    return subset, source, signature


async def reanswer_incomplete(args, prepared, histories, protocol, spec, gate, endpoint):
    """独立归档两臂重答和原生复判，原成绩保留原来的样本分母。"""
    root = args.reanswer_incomplete_from
    official = load_omni(args.omni)
    prior = json.loads((root / "native.json").read_bytes())["protocol"]
    if "frozen_candidate_protocol_sha256" in prior:
        protocol["frozen_candidate_protocol_sha256"] = fingerprint(json.loads(args.source.read_bytes())["protocol"])
    legacy = {}
    if prior.get("memos_legacy_prefetch_reused") is True:
        original = json.loads(args.source.read_bytes())["protocol"]
        legacy["legacy_units"] = list(map(tuple, original["screening"]["units"]))
    subset, source, signature = await missing_answer_plan(root, protocol, prepared, histories, spec, official, **legacy)
    scoring = dict(source, formal=False, answer_generation_gate_sha256=gate.identity,
                   mode="frozen-invalid-both-arms-reanswer", count=len(subset),
                   original_answer_receipt_sha256=signature["native.json"])
    plan = {"formal": False, "source": {name: signature[name] for name in ("native.json", "verification.json")},
            "retrieval_sha256": signature["retrieval.json"], "units": [list(item[0]) for item in subset],
            "scoring": scoring}
    target = args.output / "answers.json"
    if args.audit_only:
        if plan != json.loads((args.output / "plan.json").read_bytes()):
            raise ValueError("Incomplete-answer plan differs from its source")
    else:
        write_json(args.output / "plan.json", plan)
        gate.metrics = args.output / "generation.jsonl"
        await run(target, subset, scoring, official, endpoint, generation_gate=gate)
    proof = await audit(target, subset, scoring, official, profiles=(MEMOS, CONFIGURED),
                        endpoint_sha256=protocol["expected_endpoint_sha256"])
    if args.audit_only:
        if proof != json.loads((args.output / "verification.json").read_bytes()):
            raise ValueError("Incomplete-answer verification differs from saved report")
    else:
        write_json(args.output / "verification.json", proof)
    print(json.dumps(proof, ensure_ascii=False))
    return 0


def verify_generation_gate(gate):
    try:
        limit = int((gate.directory / "limit").read_text())
    except (OSError, ValueError) as error:
        raise ValueError("Expected an initialized shared generation gate") from error
    if limit < 1:
        raise ValueError("Expected a positive shared generation gate limit")
    return limit


def verify_prefetch_host(worker_host, source_host, model):
    if not (worker_host == source_host == platform.node() and shared_environment(source_host, model)):
        raise ValueError("Reused MemOS prefetch requires a matching native worker and scoring host")


def require_scoring_environment():
    endpoint = os.environ.get("MODEL_ENDPOINT", "").strip()
    if not endpoint:
        raise ValueError("Native scoring requires MODEL_ENDPOINT in the runtime environment")
    if not os.environ.get("BEST_MEMORY_API_KEY", "").strip():
        raise ValueError("Native scoring requires BEST_MEMORY_API_KEY in the runtime environment")
    return endpoint


async def main(args):
    checking = getattr(args, "check_prefetched_retrieval", False)
    # Fail before reconstructing a potentially large archive if online execution cannot start.
    endpoint = None if args.audit_only or checking else require_scoring_environment()
    if args.audit_only and not args.reanswer_incomplete_from:
        # 离线复核沿用当时的派发参数。直接检索回执在没有有效配对时也记录并发上限。
        for name in ("native.json", "retrieval.json"):
            path = args.output / name
            if path.is_file():
                saved = json.loads(path.read_bytes())["protocol"].get("concurrency")
                if saved is not None:
                    if type(saved) is not int or saved < 1:
                        raise ValueError("Invalid original answer concurrency")
                    args.answer_jobs = saved
                    break
    ahead = args.prefetch_retrieval
    prepared, histories, protocol, spec, archived, source_host = await frozen_inputs(
        args, reuse=args.reuse_advanced_answer, prefetch=ahead)
    gate = GenerationGate(args.generation_gate)
    protocol["generation_gate_sha256"] = gate.identity
    provenance = {"require_query_provenance": True} if getattr(args, "require_query_provenance", False) else {}
    legacy_prefetch = getattr(args, "reuse_legacy_prefetched_retrieval", False)
    if legacy_prefetch:
        source = getattr(args, "source_snapshot", None) or args.source
        frozen_order = json.loads(source.read_bytes())["protocol"]["screening"]["units"]
        provenance["legacy_units"] = list(map(tuple, frozen_order))
    if checking:
        gate_limit = verify_generation_gate(gate)
        raw, plan, excluded, worker_host = read_prefetch(
            args.prefetched_retrieval, protocol, prepared, histories, spec, reuse=args.reuse_prefetched_retrieval,
            **provenance,
        )
        if args.reuse_prefetched_retrieval:
            verify_prefetch_host(worker_host, source_host, protocol["model"])
        if not plan:
            raise ValueError("Prefetched retrieval has no eligible pairs to score")
        print(json.dumps({"planned": len(prepared), "ready": len(plan), "excluded": len(excluded),
                          "excluded_by_reason": dict(sorted(Counter(row["reason"] for row in excluded).items())),
                          "generation_gate_limit_at_check": gate_limit,
                          "memos_query_provenance_verified": (
                              json.loads(raw).get("memos_recall_input") == MEMOS_RECALL_INPUT
                          ),
                          "retrieval_sha256": sha256(raw).hexdigest(),
                          "source_sha256": protocol["source_sha256"]}), flush=True)
        return 0
    if endpoint is not None:
        if fingerprint(endpoint) != protocol["expected_endpoint_sha256"]:
            raise ValueError("Expected the original Qwen gateway in MODEL_ENDPOINT")
        verify_generation_gate(gate)
        if not (args.prefetched_retrieval or args.reuse_memos_from):
            args.output.mkdir(mode=0o700)
    if args.reanswer_incomplete_from:
        return await reanswer_incomplete(args, prepared, histories, protocol, spec, gate, endpoint)
    if ahead:
        record = await retrieve(args, histories, prepared, prefetch_protocol(protocol))
        print(json.dumps({"mode": "prefetch", "histories": len(record["histories"]), "queries": len(record["rows"]),
                          "receipt_sha256": digest(args.output / "retrieval.json")}), flush=True)
        return 0
    cached = {}
    prefetched_host = None
    retrieval = args.output / "retrieval.json"
    if args.prefetched_retrieval:
        raw, plan, excluded, prefetched_host = read_prefetch(
            args.prefetched_retrieval, protocol, prepared, histories, spec, reuse=args.reuse_prefetched_retrieval,
            **provenance,
        )
        if args.reuse_prefetched_retrieval and not args.audit_only:
            verify_prefetch_host(prefetched_host, source_host, protocol["model"])
        if args.audit_only:
            if retrieval.read_bytes() != raw:
                raise ValueError("Prefetched retrieval differs from the original receipt")
        else:
            args.output.mkdir(mode=0o700)
            retrieval.write_bytes(raw)
    elif args.reuse_memos_from:
        raw, plan, excluded, cached, source = archived_competitor(
            args.reuse_memos_from, protocol, prepared, histories, spec)
        if args.audit_only:
            if retrieval.read_bytes() != raw:
                raise ValueError("Reused retrieval differs from the original receipt")
        else:
            args.output.mkdir(mode=0o700)
            retrieval.write_bytes(raw)
    else:
        record = (json.loads(retrieval.read_bytes()) if args.audit_only
                  else await retrieve(args, histories, prepared, protocol))
        plan, excluded = comparison_plan(record, protocol, prepared, histories, spec)
    target = args.output / "native.json"
    scoring = dict(protocol, memos_receipt_sha256=digest(args.output / "retrieval.json"))
    if args.reuse_prefetched_retrieval:
        scoring["memos_prefetch_reused"] = True
    if legacy_prefetch:
        scoring["memos_legacy_prefetch_reused"] = True
    reusable = {key: archived[key] for key, *_ in plan if key in archived}
    if args.reuse_memos_from:
        scoring["memos_reuse"] = {"source_sha256": source, "reused_questions": len(cached)}
        for key, arm in cached.items():
            reusable.setdefault(key, {})[MEMOS] = arm
    reused_advanced = sum(CONFIGURED in arms for arms in reusable.values())
    if args.reuse_advanced_answer:
        scoring["advanced_answer_reuse"] = {"source_sha256": protocol["source_sha256"],
                                            "reused_questions": reused_advanced}
    proof = {}
    if plan:
        official = load_omni(args.omni)
        if not args.audit_only:
            gate.metrics = args.output / "generation.jsonl"
            await run(target, plan, scoring, official, endpoint, generation_gate=gate, reused=reusable,
                      resume_from=getattr(args, "resume_native_from", None))
        proof = await audit(target, plan, scoring, official, profiles=(MEMOS, CONFIGURED),
                            endpoint_sha256=protocol["expected_endpoint_sha256"], reused=reusable)
    report = {"formal": False, "planned": args.count, "retrieval_excluded": excluded, **proof}
    if not args.audit_only:
        write_json(args.output / "verification.json", report)
        valid = report.get("valid", 0)
        result = (f"计划 {args.count} 对，实际评分 {len(plan)} 对，检索阶段排除 {len(excluded)} 对，"
                  f"评分无效 {len(plan) - valid} 对，共同有效 {valid}/{args.count} 对。\n\n")
        if valid:
            a, b = report["candidate_correct"], report["baseline_correct"]
            result += (f"Advanced {a}/{valid}，MemOS OSS {b}/{valid}，"
                       f"相差 {(a-b)/valid*100:+.2f} 个百分点；"
                       f"候选 {report['wins']} 胜、{valid - report['wins'] - report['losses']} 平、"
                       f"{report['losses']} 负。\n\n")
        if bounds := report.get("all_attempted_difference_bounds"):
            low, high = bounds
            result += (f"按实际评分题计算，计入缺失判分的情形界限为 "
                       f"{low * 100:+.2f} 至 {high * 100:+.2f} 个百分点；"
                       "不含检索阶段排除，不是置信区间。\n\n")
        if excluded:
            # Keep verified one-sided grades and bound each retrieval exclusion by ±1.
            low, high = report.get("all_attempted_difference_bounds") or (0, 0)
            low = (low * len(plan) - len(excluded)) / args.count
            high = (high * len(plan) + len(excluded)) / args.count
            result += (f"按全部计划题计算，计入检索排除的情形界限为 "
                       f"{low * 100:+.2f} 至 {high * 100:+.2f} 个百分点，不是置信区间。\n\n")
        # comparison_plan 已逐题核对采用该协议的出站查询摘要。
        if args.prefetched_retrieval or args.reuse_memos_from:
            recall_input = json.loads(raw).get("memos_recall_input")
        else:
            recall_input = record.get("memos_recall_input")
        verified_queries = recall_input == MEMOS_RECALL_INPUT
        # 分阶段检索的实际主机来自绑定到评分回执的 worker 契约。
        matched_prefetch = (args.prefetched_retrieval is None
                            or (prefetched_host == source_host and not args.reuse_advanced_answer))
        decision = verdict(protocol["kind"], MEMOS, "准确率", valid, report.get("baseline_correct"),
                           report.get("candidate_correct"),
                           matched=verified_queries and source_host == platform.node() and not args.reuse_memos_from
                           and matched_prefetch and shared_environment(source_host, protocol["model"])
                           and spec == AuxiliaryModels.load(DEFAULT_PATH))
        decision = "开发批次判定（不等同于正式留出验收）：" + decision
        if valid < 100:
            decision += f"\n距 100 个共同有效配对还差 {100 - valid} 对，本批不能用于正式验收。"
        result += decision + "\n\n"
        print(decision, file=sys.stderr)
        execution = ("MemOS OSS 复用原生写入和检索回执，历史耗时不计入本轮。"
                     if args.reuse_memos_from else "MemOS OSS 从相同可见历史原生写入和查询。")
        if verified_queries:
            execution += "已核对成功检索的实际出站查询摘要；这不是答题提示审计。"
        else:
            execution += "检索回执缺少实际出站查询溯源，不据此认定查询无附加提示。"
        if args.prefetched_retrieval:
            execution += f"MemOS 在 {prefetched_host or '未记录的主机'} 提前写入与召回。"
            if args.reuse_prefetched_retrieval:
                execution += "本轮复用相同历史的 MemOS 检索回执，两臂重新作答并判分。"
            else:
                execution += "原生答题与判分在两臂采用相同的协议。"
        execution += (f"复核并复用 Advanced {reused_advanced} 题、MemOS OSS {len(cached)} 题的回答与判分。"
                      f"该批次共执行答题和裁判请求 {sum(report.get('live_calls', report.get('calls', {})).values())} 次。")
        if checkpoint := report.get("resumed_from"):
            execution += f" 从同一冻结运行的检查点继续，{checkpoint['completed_pairs']} 对请求已在中断前落盘。"
        (args.output / "report.md").write_text(
            "# 共享模型下的原生对话开发配对\n\n" + result
            + "复用官方 Advanced 的历史、形成、索引和交付。"
            + execution + "\n\n"
            + "[检索及模型收件](retrieval.json) · [独立评分复核](verification.json)\n", encoding="utf-8",
        )
    elif report != json.loads((args.output / "verification.json").read_bytes()):
        raise ValueError("The independent verification differs from the saved report")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report.get("valid") else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "panels", "dataset", "omni", "output", "auxiliary-config", "generation-gate"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--published-archive", type=Path)
    parser.add_argument("--source-snapshot", type=Path, help="Frozen candidate receipt bytes for a complete history slice")
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--history-offset", type=int,
                        help="Prefetch or score whole development histories starting at this offset (including explicit 0)")
    parser.add_argument("--worker")
    parser.add_argument("--worker-audit", type=Path)
    parser.add_argument("--audit-only", action="store_true")
    parser.add_argument("--check-prefetched-retrieval", action="store_true",
                        help="Validate pairing inputs offline without writing output or calling models")
    parser.add_argument("--require-query-provenance", action="store_true",
                        help="Reject prefetched retrieval without the outgoing query digest contract")
    parser.add_argument("--resume-native-from", type=Path,
                        help="Continue interrupted scoring with the same frozen retrieval and candidate receipt")
    parser.add_argument("--reuse-advanced-answer", action="store_true")
    parser.add_argument("--reuse-prefetched-retrieval", action="store_true",
                        help="Use the exact MemOS retrieval workload from an earlier candidate and rerun both answers")
    parser.add_argument("--reuse-legacy-prefetched-retrieval", action="store_true",
                        help="Score a closed slice of a legacy LongMemEval retrieval shard with query provenance")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--reuse-memos-from", type=Path, help="Verified native MemOS run directory")
    sources.add_argument("--prefetch-retrieval", action="store_true",
                         help="Retrieve full LoCoMo development histories or a frozen LongMemEval-S prefix before scoring")
    sources.add_argument("--prefetched-retrieval", type=Path, help="Complete native retrieval.json to pair with the Advanced archive")
    sources.add_argument("--reanswer-incomplete-from", type=Path, help="Reanswer both arms on missing original pairs with verified contexts")
    add_answer_jobs(parser)
    args = parser.parse_args()
    if args.source_snapshot and (args.history_offset is None or not args.require_query_provenance):
        parser.error("Candidate snapshots require a complete history slice and verified native retrieval")
    if args.require_query_provenance and not args.prefetched_retrieval:
        parser.error("--require-query-provenance requires --prefetched-retrieval")
    archived_source = args.reuse_memos_from or args.prefetched_retrieval or args.reanswer_incomplete_from
    if args.check_prefetched_retrieval and (not args.prefetched_retrieval or args.audit_only
                                           or args.resume_native_from or args.reuse_advanced_answer):
        parser.error("Offline prefetch checks require --prefetched-retrieval and no scoring or audit mode")
    if args.reuse_prefetched_retrieval and (not args.prefetched_retrieval or args.reuse_advanced_answer):
        parser.error("Prefetch reuse requires --prefetched-retrieval and fresh answers from both arms")
    if args.reuse_legacy_prefetched_retrieval and (
        not args.reuse_prefetched_retrieval or not args.require_query_provenance or args.history_offset is None
    ):
        parser.error("Legacy retrieval reuse requires prefetch reuse, query provenance and a history offset")
    if args.resume_native_from and (not args.prefetched_retrieval or args.audit_only):
        parser.error("Continuing native scoring requires --prefetched-retrieval and a new output directory")
    if archived_source and (args.worker or args.worker_audit):
        parser.error("Choose either a live worker or an archived competitor")
    if args.prefetch_retrieval and (args.audit_only or args.reuse_advanced_answer):
        parser.error("Prefetch only writes native retrieval receipts, without answer reuse or auditing")
    if args.reanswer_incomplete_from and args.reuse_advanced_answer:
        parser.error("Incomplete-answer diagnostics reanswer both arms")
    if not args.audit_only and not archived_source and not (args.worker and args.worker_audit):
        parser.error("Live retrieval needs a dedicated worker and its audit file")
    raise SystemExit(asyncio.run(main(args)))
