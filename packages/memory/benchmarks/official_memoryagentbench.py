"""MemoryAgentBench 官方对话分块、问答模板与评分的同环境配对入口。"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter, defaultdict
from contextlib import AsyncExitStack, ExitStack, chdir, nullcontext
from dataclasses import asdict, replace
import getpass
import hashlib
from importlib.metadata import version
import json
from math import isfinite
import os
import shutil
from pathlib import Path

import evaluation_tiers as tiers
from formation_snapshot import formation_identity, freeze_sdk, restore_tree, snapshot_root, tree_digest
import configured_candidate as configured
from auxiliary_models import open_shared_auxiliary
from generation_gate import GenerationGate
from local_evaluation import RecallArchive, history_directory, restore_control_request, save_history, save_question
import subprocess
import sys
from time import perf_counter
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

from best_memory import AccessContext, RecallTrace, Source, SourceRef, SpaceRef, WaitFor
from best_memory.openai_model import OpenAIModel
from benchmark_env import execution_environment
from product_baseline import EVIDENCE_PROFILES, PAIRED_EVIDENCE, PRODUCT, evaluation, fingerprint, selection_digest
from passage_choices import choice_record, replay_passage_choice
from benchmark_order import ARM_ORDER, candidate_first_questions, check_arm_order, hash_key
from memoryagentbench_memos import checkpoint_slice, prepare_reference, reference_inputs
from memoryagentbench_summary import JUDGE_RUNTIME, SUMMARY_METRIC, SummaryJudge
from memoryagentbench_tree import TREE_PROFILES, TS_TREE_PROFILES, SummaryJournal, SummaryModel, build_tree, tree_protocol
from omni_dialogue import (
    EXPANDED_COMPOSE, FEEDBACK_COMPOSE, MODEL_PASSAGE_OPTIONS, SUPPORT_REVIEW,
    SESSION_COMPOSE, SESSION_COMPOSERS, SUPPORT_COMPOSE,
    selection_protocol, LEXICAL_SPANS, LEXICAL_SCORING, OVERVIEW, PLANNER_FOCUS, RERANK_PROFILES,
    ANCHOR_SPANS, LEXICAL_DELIVERY, LEXICAL_DELIVERY_CONFIG, SPAN_COVERAGE, SPAN_PROFILES, SPAN_RERANK, planning_protocol,
    WHOLE_PASSAGE_INPUTS, PASSAGE_FILTERS, PROXIMITY, PROXIMITY_PROTOCOL, TERM_WINDOWS, WINDOWED_RERANK,
)
from omni_dialogue import (
    FixedClient, atomic_json, dialogue_digest, digest, evidence_ranges, profile_memory, session_delivery_digest,
)
from onnx_embedding import LocalBgeReranker, LocalE5
from project_sota import MEMOS


UPSTREAM_REVISION = "538026089d1a8a8eff05121d0db89b388f360eba"
DATA_REVISION = "7ea066982b140a19337e17e60d45d4076e042faf"
DATA_SHA256 = {
    "Accurate_Retrieval": "56c3cd80fb6731a3e53cd1a6be3148f54df60ff2d290ee50e28f8acebf9655c1",
    "Conflict_Resolution": "24d5c3f09ce0ce15625cb9f8a98f44f0d864ca6c94d7b4ad04eb697ca3a5ff45",
    "Long_Range_Understanding": "5ab175461954db67770d4a4cb69e569b513ebb96aceb9ee79b57f67488bcd539",
    "Test_Time_Learning": "5338753be48f925d03318eed66117286e3489025fabe050a547bd086cd7d79c0",
}
OFFICIAL_FILES = (
    "conversation_creator.py", "utils/eval_data_utils.py", "utils/eval_other_utils.py",
    "utils/templates.py", "agent.py",
)
RAG_AGENT = "Simple_rag_bm25"
AGENTMEMORY = "agentmemory"
AGENTMEMORY_FILES = ("methods/agentmemory.py", "methods/knowl.py")
ANSWER_EXCHANGE = "request-answer-finish-sha256-v1"
PUBLIC_CANDIDATE_DELIVERY = "public-inline-delivery-v1"
SDK_RECALL_INPUT = "sdk-query-utf8-sha256-v1"
NATIVE_CONTROL_FIELDS = (
    "agentmemory", "arm_order", "arm_order_seed", "answer_exchange", "base_url", "budget",
    "chunk_size", "config", "data_revision", "dataset", "dependencies", "evidence_ranges", "execution_environment",
    "generation_max_length", "limit", "model", "nltk_resources", "official_files", "panel_mode",
    "panel_sha", "primary_metric", "source", "split", "temperature", "thinking", "upstream_commit",
)
MEMORY_PROFILES = (PRODUCT, *TREE_PROFILES, "ordered-overview", "hybrid", LEXICAL_DELIVERY, "hybrid-full-source",
                   "hybrid-windowed-rerank", *sorted(SPAN_PROFILES | PLANNER_FOCUS.keys()))


def load_inputs(upstream, config_path, dataset_path):
    """固定官方源码、配置与原始数据；面板仅使用历史身份及问题序号。"""
    import pyarrow.dataset as arrow
    import yaml

    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if revision != UPSTREAM_REVISION or subprocess.check_output(
        ["git", "-C", str(upstream), "diff", "HEAD", "--name-only"], text=True
    ).strip():
        raise ValueError("Unexpected upstream MemoryAgentBench checkout")
    config_path.resolve().relative_to(upstream.resolve())
    config = yaml.safe_load(config_path.read_text())
    if digest(dataset_path) != DATA_SHA256[config["dataset"]]:
        raise ValueError("MemoryAgentBench dataset fingerprint mismatch")
    source_filter = arrow.field(("metadata", "source")) == config["sub_dataset"]
    rows = arrow.dataset(dataset_path, format="parquet").head(
        config["max_test_samples"], filter=source_filter,
    ).to_pylist()
    cases = {}
    for index, row in enumerate(rows):
        identity = hashlib.sha256(row["context"].encode()).hexdigest()
        cases[f"{identity}:{index}"] = row
    return config, cases


def freeze(cases, seed, count):
    """按完整上下文指纹划分开发和留出，再从各组冻结同数量问题。"""
    histories = sorted({case.split(":", 1)[0] for case in cases}, key=lambda key: hash_key(seed, key))
    if len(histories) < 2:
        raise ValueError("Independent context split requires at least two histories")
    middle = len(histories) // 2
    result = {}
    for name, identities in (("dev", histories[middle:]), ("holdout", histories[:middle])):
        questions = [(case, index) for case, row in cases.items()
                     if case.split(":", 1)[0] in identities for index in range(len(row["questions"]))]
        questions.sort(key=lambda key: hash_key(seed, f"{key[0]}:{key[1]}"))
        if len(questions) < count:
            raise ValueError(f"Insufficient independent {name} questions: {len(questions)}")
        result[name] = [list(key) for key in questions[:count]]
    return result


def official_full_panel(cases, split):
    """保留一项官方配置的全部问题，并在回执中明确其开发或留出用途。"""
    questions = [[case, index] for case, row in cases.items() for index in range(len(row["questions"]))]
    if len(questions) < 100:
        raise ValueError("Official source has fewer than 100 questions")
    return {split: questions}


def context_shard(selected, count, index):
    """将完整上下文分配给独立进程，保持官方题序及冻结面板身份。"""
    cases = list(dict.fromkeys(case.split(":", 1)[0] for case, _ in selected))
    if not 1 <= count <= len(cases) or not 0 <= index < count:
        raise ValueError("Invalid MemoryAgentBench shard")
    assigned = set(cases[index::count])
    return [row for row in selected if row[0].split(":", 1)[0] in assigned]


RECOMMENDATION_METRIC = "recsys_recall@5"
CONTINUOUS_METRICS = (SUMMARY_METRIC, RECOMMENDATION_METRIC)
ENTITY_MAP_SHA = "63353aca481bc9558b502f91cb98f6fa26438796fdd7e0bc06b5a1532126e8b5"


def recommendation_protocol(dataset):
    """固定官方电影字典及集合遍历顺序，避免等编辑距离时跨进程选中不同影片。"""
    mapping = dataset.parent / "processed_data/Recsys_Redial/entity2id.json"
    if digest(mapping) != ENTITY_MAP_SHA or sys.flags.hash_randomization:
        raise ValueError("ReDial requires the official entity mapping and PYTHONHASHSEED=0")
    return {"entity_map_sha256": ENTITY_MAP_SHA, "python_hash_seed": 0, "editdistance": version("editdistance")}


def native_grade(score, answer, gold, config, dataset):
    """同步调用官方评分器。仅在 ReDial 判分期间为其相对路径切换工作目录。"""
    metric = primary_metric(config["sub_dataset"])
    if metric == RECOMMENDATION_METRIC:
        with chdir(dataset.parent):
            metrics, _ = score({"output": answer}, gold, config)
        if not 0 <= metrics[metric] <= 1:
            raise ValueError("Invalid recommendation recall")
        return {"score": metrics[metric], "metrics": metrics}
    metrics, _ = score({"output": answer}, gold, config)
    if metrics[metric] not in (0, 1):
        raise ValueError("Official primary metric is not binary")
    return {"correct": bool(metrics[metric]), "metrics": {key: float(value) for key, value in metrics.items()}}


def primary_metric(source):
    """按照官方任务对应关系选择主指标。"""
    if source.startswith(("eventqa_", "ruler_", "factconsolidation_")):
        return "substring_exact_match"
    if source.startswith(("icl_", "detective_")):
        return "exact_match"
    if source == "recsys_redial_full":
        return RECOMMENDATION_METRIC
    if source == "infbench_sum_eng_shots2":
        return SUMMARY_METRIC
    raise ValueError("This source requires its dedicated official scoring protocol")


def load_official(upstream):
    """仅加载官方预处理和评价；下载资源的步骤在远程准备环境时完成。"""
    sys.path.insert(0, str(upstream))
    import conversation_creator
    import nltk
    from utils.eval_data_utils import _process_single_sample_qa_lists, format_chat
    from utils.eval_other_utils import post_process
    from utils.templates import get_template

    resources = {}
    for name in ("abbrev_types.txt", "collocations.tab", "ortho_context.tab", "sent_starters.txt"):
        location = nltk.data.find(f"tokenizers/punkt_tab/english/{name}")
        with location.open() as stream:
            raw = stream.read()
        resources[name] = hashlib.sha256(raw if isinstance(raw, bytes) else raw.encode()).hexdigest()
    return conversation_creator, _process_single_sample_qa_lists, format_chat, post_process, get_template, resources


def official_conversation(module, normalize, config, raw):
    """把经 SHA256 核验的本地 Parquet 行交给原始 ConversationCreator。"""
    import nltk

    row = normalize(raw)
    with ExitStack() as stack:
        stack.enter_context(patch.object(module, "load_eval_data", return_value={"data": [row]}))
        # 官方分块函数每次都会请求下载；启动前已校验实际 tokenizer 文件。
        stack.enter_context(patch.object(nltk, "download", return_value=True))
        creator = module.ConversationCreator({"agent_name": RAG_AGENT}, {**config, "max_test_samples": 1})
        (chunks,) = creator.get_chunks()
        (qas,) = creator.get_query_and_answers()
    if len(qas) != len(row["questions"]) or not all(chunks):
        raise ValueError("Official conversation has unexpected question or chunk structure")
    return chunks, qas, row["questions"]


def render_context(candidates, budget, *, source_order=False):
    """按相关度装入预算，可在呈现时恢复原分块序号。"""
    selected = []
    for ref, text in candidates:
        size = len(f"Memory {len(selected) + 1}:\n{text}\n") + 1
        if size <= budget:
            selected.append((ref, text))
            budget -= size
    if source_order:
        selected.sort(key=lambda item: int(item[0]))
    context = "\n".join(f"Memory {i}:\n{text}\n" for i, (_, text) in enumerate(selected, 1))
    return context, [str(ref) for ref, _ in selected]


def capture_candidate_delivery(hits, refs, public_sources):
    """只保存实际交付且可追溯到本轮公开题源的证据正文。"""
    selected = {configured.reference(item.ref): item for item in hits}
    output = []
    for ref in refs:
        item = selected[ref]
        if item.request_only or not item.sources or not public_sources.issuperset(item.sources):
            raise ValueError("Cannot retain candidate evidence outside the public evaluation sources")
        output.append(item.text)
    return output


def jointly_valid(row, arms, metric=None):
    """只有两臂均有官方有效判分的尝试才能进入正式分母。"""
    if set(row["arms"]) != set(arms):
        return False
    if metric in CONTINUOUS_METRICS:
        return all(type(arm.get("score")) in (int, float) and isfinite(arm["score"])
                   and 0 <= arm["score"] <= 1 for arm in row["arms"].values())
    return all(type(arm.get("correct")) is bool for arm in row["arms"].values())


def load_native_control(path, protocol, selected, upstream, config, dataset):
    """重验固定面板的原生对照。只向评估器提供参照回执，候选 SDK 独立构建并答题。"""
    from merge_memoryagentbench_shards import regrade

    raw = path.read_bytes()
    audit = json.loads(raw)
    prior, rows = audit["protocol"], audit["rows"]
    expected = set(map(tuple, selected))
    frozen = {
        (row["case"], row["index"]): {
            "case": row["case"],
            "index": row["index"],
            "arms": {AGENTMEMORY: {**row["arms"][AGENTMEMORY], "answer_calls": 0, "judge_calls": 0}},
        }
        for row in rows
    }
    if (prior["arms"][0] != AGENTMEMORY or prior["smoke"] or prior.get("agentmemory_control")
            or not all(prior.get(key) == protocol[key] for key in NATIVE_CONTROL_FIELDS)
            or len(rows) != len(expected) or frozen.keys() != expected
            or prior["verified_native_grades"] != 2 * len(rows) or audit["summary"]["valid"] != len(rows)):
        raise ValueError("Native agentmemory reference differs from the audited development panel")
    replay = {key: value for key, value in protocol.items() if key != "configured_delivery"}
    replay["arms"] = [AGENTMEMORY]
    if regrade(replay, frozen.values(), upstream, config, dataset) != len(rows):
        raise ValueError("Native agentmemory control has incomplete verified grades")
    protocol["agentmemory_control"] = {"audit_sha256": hashlib.sha256(raw).hexdigest(), "reused_questions": len(rows)}
    return frozen


def load_shared_native_control(source, output, protocol, selected, upstream, config, dataset):
    """核对同题原生对照及实际收件，仅把已验证对照带入独立候选运行。"""
    from factcon_agentmemory import import_receipts
    from merge_memoryagentbench_shards import regrade

    doc, proof = tiers.read_control(source, AGENTMEMORY)
    prior, rows = doc["protocol"], doc["rows"]
    before, current = prior["screening"], protocol["screening"]
    fixed_fields = (*NATIVE_CONTROL_FIELDS, "auxiliary_manifest", "generation_gate", "omni_adapter_sha")
    units = list(map(tuple, selected))
    differences = [key for key in fixed_fields if fingerprint(prior.get(key)) != fingerprint(protocol.get(key))]
    differences.extend(f"screening.{key}" for key in sorted(before.keys() | current.keys())
                       if key != "control_sha256" and fingerprint(before.get(key)) != fingerprint(current.get(key)))
    if differences:
        raise ValueError(f"Shared native agentmemory control protocol differs: {', '.join(differences)}")
    if (source.parent.resolve() == output.parent.resolve()
            or prior["arms"][0] != AGENTMEMORY or prior["smoke"] or prior["shard_count"] != 1
            or prior.get("agentmemory_control") or before.get("reused")
            or before.get("development_mode", "cold") != "cold"
            or [(row["case"], row["index"]) for row in rows] != units
            or any(type(row["arms"][AGENTMEMORY].get("correct")) is not bool for row in rows)):
        raise ValueError("Expected a complete cold native agentmemory control in a separate run")
    verified = regrade(prior, rows, upstream, config, dataset, local_receipt=source)
    if verified != sum("error" not in arm for row in rows for arm in row["arms"].values()):
        raise ValueError("Shared native agentmemory control has incomplete archived grades")
    import_receipts(source.parent, output.parent, doc)
    protocol["agentmemory_control"] = {
        "receipt_sha256": proof["receipt_sha256"], "reused_questions": len(rows), "shared_auxiliary": True,
    }
    return dict(zip(units, rows, strict=True))


def load_shared_bm25_control(source, output, protocol, selected, upstream, config, dataset):
    """重建已归档的原生 BM25 作答输入及判分，再复用完整开发批次的对照臂。"""
    from merge_memoryagentbench_shards import regrade

    raw = source.read_bytes()
    doc = json.loads(raw)
    prior, rows = doc["protocol"], doc["rows"]
    before, current = prior["screening"], protocol["screening"]
    fixed_fields = (
        *NATIVE_CONTROL_FIELDS, "answer_jobs", "auxiliary_manifest", "generation_gate", "omni_adapter_sha",
        "recommendation", "judge_runtime", "judge_exchanges", "summary_adapter_sha",
    )
    differences = [key for key in fixed_fields if fingerprint(prior.get(key)) != fingerprint(protocol.get(key))]
    differences.extend(f"screening.{key}" for key in sorted(before.keys() | current.keys())
                       if key != "control_sha256" and fingerprint(before.get(key)) != fingerprint(current.get(key)))
    if differences:
        raise ValueError(f"Shared native BM25 control protocol differs: {', '.join(differences)}")
    units = list(map(tuple, selected))
    arms = ["bm25", configured.CONFIGURED]
    if (source.parent.resolve() == output.parent.resolve() or prior["arms"] != arms or protocol["arms"] != arms
            or prior["split"] != "dev" or prior["smoke"] or prior["shard_count"] != 1
            or before["formal"] is not False or before.get("initial_state") != "empty"
            or before.get("evidence_only") or before.get("reused") or prior.get("bm25_control")
            or not units or len(set(units)) != len(units) or not len(units) == prior["questions"] == protocol["questions"]
            or units != list(map(tuple, current["units"]))
            or [(row["case"], row["index"]) for row in rows] != units
            or any(set(row["arms"]) != set(arms) or "error" in row["arms"]["bm25"]
                   or not jointly_valid({"arms": {"bm25": row["arms"]["bm25"]}}, ["bm25"], protocol["primary_metric"])
                   for row in rows)):
        raise ValueError("Expected a complete cold native BM25 control in a separate development run")
    check_arm_order(prior["arm_order"], rows, units, prior["arm_order_seed"], arms)
    verified = regrade(prior, rows, upstream, config, dataset, local_receipt=source, verify_bm25_request=True)
    if verified != sum("error" not in arm for row in rows for arm in row["arms"].values()):
        raise ValueError("Shared native BM25 control has incomplete archived grades")
    protocol["bm25_control"] = {"receipt_sha256": hashlib.sha256(raw).hexdigest(), "reused_questions": len(rows)}
    return dict(zip(units, rows, strict=True))


def shared_passage_prefix(profiles):
    """同一初筛的对照只共享首批选择，反馈后的候选池需要重新调用模型。"""
    return int(profiles in (
        {SESSION_COMPOSE, SUPPORT_COMPOSE}, {SESSION_COMPOSE, FEEDBACK_COMPOSE},
        *({EXPANDED_COMPOSE, p} for p in SUPPORT_REVIEW),
    ))


class PlanningModel(OpenAIModel):
    """记录选择请求与响应指纹。后一臂校验并消费共享前缀后再独立选择。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.exchanges = []
        self.pending = None

    async def complete_json(self, system, prompt, *, schema):
        if self.pending is None:
            reply = await super().complete_json(system, prompt, schema=schema)
        else:
            reply = replay_passage_choice(self.pending, system, prompt, schema)
            if not self.pending:
                self.pending = None
        self.exchanges.append(choice_record(system, prompt, schema, reply))
        return reply


async def run(args, config, cases, selected, protocol, official, candidate_first, memos=None):
    import numpy as np
    from openai import AsyncOpenAI
    from rank_bm25 import BM25Okapi

    module, normalize, format_chat, post_process, get_template, _ = official
    metric = protocol["primary_metric"]
    arms = protocol["arms"]
    selection = configured.request(args)
    profiles = protocol["memory_profiles"]
    source_order_arm = arms[1] if args.compare_source_order else None
    existing = {}
    snapshots = {}
    comparing = getattr(args, "compare_from", None)
    exporting = getattr(args, "save_snapshots", False)
    shared_control = getattr(args, "shared_agentmemory_control", None) or getattr(args, "shared_bm25_control", None)
    assembly = None
    if args.output.exists():
        receipt = json.loads(args.output.read_text())
        if fingerprint(receipt["protocol"]) != fingerprint(protocol):
            raise ValueError("Cannot resume a different evaluation protocol")
        existing = {(row["case"], row["index"]): row for row in receipt["rows"]}
        assembly = receipt.get("candidate_assembly")
        snapshots = receipt.get("snapshots", {})
        if len(existing) != len(receipt["rows"]) or not set(existing) <= set(map(tuple, selected)):
            raise ValueError("Invalid evaluation receipt identities")
    groups = defaultdict(list)
    for case, index in selected:
        prior = existing.get((case, index))
        if prior is None or not jointly_valid(prior, arms, metric):
            groups[case].append(index)
    system = get_template(config["sub_dataset"], "system", RAG_AGENT)
    reranker = LocalBgeReranker(args.reranker_dir) if RERANK_PROFILES.intersection(profiles.values()) else None
    async with AsyncExitStack() as stack:
        native_service = None
        if args.factcon_agentmemory_runtime and groups and not getattr(args, "fast_from", None):
            from factcon_agentmemory import capture, start as start_native, wait_persisted

            if (exporting or comparing) and len(groups) != 1:
                raise ValueError("Native snapshot requires a single independent history")
            native_stack = stack.enter_context(ExitStack())
            native_args = (args.factcon_agentmemory_runtime, args.output.parent,
                           (args.embedding_dir / "manifest.json").read_bytes())
            if not comparing and not shared_control:
                native_service = native_stack.enter_context(start_native(*native_args))
        auxiliary = None
        if args.shared_auxiliary and protocol["embedding_manifest"]:
            auxiliary = embedding = await stack.enter_async_context(open_shared_auxiliary(
                args.embedding_dir / "manifest.json", retry_transport=True,
            ))
        else:
            embedding = LocalE5(args.embedding_dir, cache_queries=False) if protocol["embedding_manifest"] else None
            if args.passage_cache:
                embedding.passage_cache = args.passage_cache
        client = judge = None
        if not args.evidence_only:
            secret = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model API key: ")
            client = await stack.enter_async_context(AsyncOpenAI(base_url=args.base_url, api_key=secret,
                                                                 timeout=180, max_retries=0))
            gate = GenerationGate(args.generation_gate) if args.generation_gate else None
            if gate:
                create = client.chat.completions.create

                async def gated_create(**kwargs):
                    async with gate.request_async():
                        return await create(**kwargs)

                stack.enter_context(patch.object(client.chat.completions, "create", gated_create))
            if metric == SUMMARY_METRIC:
                judge = SummaryJudge(args.model, args.base_url, secret,
                                     max_tokens=args.judge_max_tokens, json_output=args.judge_json, generation_gate=gate)
                stack.callback(judge.close)
        answer_jobs = protocol.get("answer_jobs", 1)

        async def answer(request, result, archived_request, gold, qa_id, keypoints):
            # 各题保留自己的收件与调用次数，避免并发请求混入另一个题的账本。
            answering = FixedClient(client, protocol["model"], protocol["thinking"], protocol["generation_max_length"])
            stage = "answer"
            try:
                started = perf_counter()
                response = await answering.create(**request)
                result["answer_ms"] = (perf_counter() - started) * 1000
                if archived_request is not None and response.usage:
                    archived_request["usage"] = response.usage.model_dump()
                choice = response.choices[0]
                text, finish = choice.message.content, choice.finish_reason
                result.update(answer_response_model=response.model, answer=text, finish_reason=finish)
                result["answer_exchange"] = dialogue_digest(
                    request, protocol["thinking"], protocol["generation_max_length"], [text, finish]
                )
                stage = "judge"
                if judge:
                    try:
                        result.update(await asyncio.to_thread(judge.score, text, gold, keypoints, qa_id))
                    except Exception:
                        result["judge_attempts"] = judge.last_attempts
                        raise
                else:
                    result.update(native_grade(post_process, text, gold, config, args.dataset))
            except Exception as error:
                result.update(error=type(error).__name__, error_stage=stage)
            result["answer_calls"] = answering.calls
            result["judge_calls"] = len(result.get("judge_usage", result.get("judge_attempts", ())))

        plan = protocol["planning"] or protocol["passage_selection"]
        planner_model = (PlanningModel(
            client, args.model, max_tokens=plan["max_tokens"],
            extra_body={"chat_template_kwargs": {"enable_thinking": plan["thinking"]}},
        ) if plan else None)
        for case, indices in groups.items():
            chunks, questions, raw_queries = official_conversation(module, normalize, config, cases[case])
            baseline = BM25Okapi([chunk.split() for chunk in chunks]) if "bm25" in arms else None
            if AGENTMEMORY in arms and any((case, index) not in args.control for index in indices):
                from methods.agentmemory import AgentMemoryClient

                if comparing:
                    frozen = args.snapshots[case][AGENTMEMORY]
                    project = frozen["project"]
                    agentmemory_formation = frozen["formation"]
                else:
                    project = f"mab_{uuid4().hex}"
                    url = native_service[0] if native_service else args.agentmemory_url
                    agentmemory = AgentMemoryClient(url, project)
                    for chunk in chunks:
                        agentmemory.add(chunk)
                    started = perf_counter()
                    if native_service:
                        writes, exchange = await asyncio.to_thread(capture, native_service, "formation", [case], agentmemory.flush)
                        writes["embedding_receipt"] = exchange
                    else:
                        writes = await asyncio.to_thread(agentmemory.flush)
                    if not writes["facts"]:
                        raise ValueError("Native agentmemory adapter did not ingest any facts")
                    agentmemory_formation = {**writes, "elapsed_ms": (perf_counter() - started) * 1000}
                if exporting:
                    # 关闭两个原生进程后才允许复制持久化状态。冷启动与重放均从同一快照首次查询。
                    state = native_service[2]
                    await asyncio.to_thread(wait_persisted, state, project, writes["facts"])
                    native_stack.close()
                    target = snapshot_root(args.output, case, AGENTMEMORY)
                    shutil.copytree(state / "data", target, symlinks=True)
                    frozen = {"sha256": tree_digest(target), "project": project, "formation": agentmemory_formation}
                    snapshots[case] = {AGENTMEMORY: frozen}
                if exporting or comparing:
                    origin = comparing or args.output
                    native_service = stack.enter_context(start_native(
                        *native_args, restore=(origin, case, frozen["sha256"], frozen["formation"]["facts"]),
                    ))
                    agentmemory = AgentMemoryClient(native_service[0], project)
            space = SpaceRef("evaluation", case)
            access = AccessContext("evaluation", case, frozenset({space}), frozenset({space}))
            archive_dir = history_directory(args, case)
            archive = None
            async with AsyncExitStack() as memories:
                records = [Source(SourceRef(space, "inline", str(i), "1"),
                                  {"session": case, "ordinal": i}, "user", None, text)
                           for i, text in enumerate(chunks)]
                public_sources = frozenset(item.ref for item in records)
                engines = {}
                tree_results = {}
                summary_requests = {}
                candidate_model, formation_error, formation_calls, preparation_ms = None, None, 0, None
                processor_runs = []
                if auxiliary:
                    formation_auxiliary_start = len(auxiliary.audit)

                async def record_processor(event):
                    processor_runs.append({"name": event.processor, "records": len(event.refs)})

                for profile in dict.fromkeys(profiles.values()):
                    if profile in TREE_PROFILES:
                        continue
                    if profile == configured.CONFIGURED:
                        if comparing:
                            saved = args.snapshots[case]["sdk"]
                            restore_tree(comparing, case, "sdk", saved["sha256"], archive_dir)
                        app, candidate_model, actual = await memories.enter_async_context(
                            configured.open_candidate(args, selection, embedding, client, storage_root=archive_dir)
                        )
                        memory = app.engine
                        if assembly is not None and fingerprint(actual) != fingerprint(assembly):
                            raise ValueError("Candidate assembly differs across histories or retries")
                        assembly = actual
                        if comparing and formation_identity(actual) != saved["writer"]:
                            raise ValueError("Different SDK formation configuration")
                        if protocol.get("configured_delivery"):
                            connections = app.config.connections
                            if (len(connections) != 1 or connections[0].connection_id != "inline"
                                    or connections[0].provider_id != "inline"
                                    or not connections[0].policy.allows_content_copy
                                    or connections[0].policy.recheck_access_on_use):
                                raise ValueError("Candidate delivery capture requires retained public inline documents")
                        # 官方输入是文档块，没有聊天参与者标识。
                        document_chunks = [replace(record, speaker="") for record in records]
                        unsubscribe = memory.events.subscribe("processor.completed", record_processor)
                        preparing = perf_counter()
                        try:
                            if not comparing:
                                await memory.observe(access, space, document_chunks, wait_for=WaitFor.INDEXED)
                        except Exception as error:
                            formation_error = type(error).__name__
                        finally:
                            unsubscribe()
                        preparation_ms = (perf_counter() - preparing) * 1000
                        if exporting and formation_error is None:
                            snapshots.setdefault(case, {})["sdk"] = freeze_sdk(args.output, case, archive_dir, actual)
                        formation_calls = candidate_model.calls
                        if archive_dir:
                            archive = RecallArchive(
                                memory.recall_strategy, public_recall_input=protocol.get("sdk_recall_input") is not None,
                            )
                            await save_history(archive_dir, case, memory, access)
                        engines[profile] = memory
                        continue
                    engine, vectors = profile_memory(profile, embedding, reranker, planner_model,
                                                     session_order=args.session_order, evidence_plugin=args.evidence_plugin)
                    memory = await memories.enter_async_context(engine)
                    await memory.observe(access, space, records, wait_for=WaitFor.INDEXED if vectors else WaitFor.ACCEPTED)
                    engines[profile] = memory
                workers = await memories.enter_async_context(asyncio.TaskGroup()) if answer_jobs > 1 else None
                pending = set()

                async def finish_question(row, question, contexts, delivered, recall_state, requests, answers):
                    for call in answers:
                        await answer(*call)
                    index = row["index"]
                    if archive_dir:
                        save_question(archive_dir, index, question=question, context=contexts, selected=delivered,
                                      recall=recall_state, requests=requests, results=row)
                    existing[case, index] = row
                    # 收件可以乱序返回，回执继续按冻结题单呈现。
                    receipt = {"protocol": protocol, "rows": [existing[key] for key in map(tuple, selected)
                                                              if key in existing]}
                    if assembly is not None:
                        receipt["candidate_assembly"] = assembly
                    if exporting:
                        receipt["snapshots"] = snapshots
                    atomic_json(args.output, receipt)
                    print(len(existing), "/", len(selected), case[-8:], index,
                          {name: arm.get("correct", arm.get("score", arm.get("error")))
                           for name, arm in row["arms"].items()}, flush=True)

                for index in indices:
                    if len(pending) >= answer_jobs:
                        _, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                    query, gold, qa_id = questions[index]
                    raw_query = raw_queries[index]
                    order = arms[::-1] if (case, index) in candidate_first else arms
                    row = {"case": case, "index": index, "category": config["sub_dataset"], "arms": {}, "arm_order": order}
                    if preparation_ms is not None:
                        row["preparation_ms"] = preparation_ms
                        row["processor_runs"] = processor_runs
                        if auxiliary:
                            row["formation_auxiliary_audit"] = auxiliary.audit[formation_auxiliary_start:]
                        preparation_ms = None
                    if (prior := existing.get((case, index))) is not None:
                        row["previous_attempts"] = [*prior.get("previous_attempts", []), prior["arms"]]
                    recalled, answers = {}, []
                    requests, contexts, recall_state, delivered = {}, {}, {}, ()
                    for arm in order:
                        if arm == args.baseline and (case, index) in args.control:
                            prior_control = args.control[case, index]
                            archived_control = args.fast_from or shared_control
                            if archive_dir and archived_control:
                                restore_control_request(archived_control, case, index, arm, prior_control, contexts, requests)
                            result = prior_control["arms"][arm]
                            if shared_control:
                                result = {**result, "answer_calls": 0, "judge_calls": 0}
                            row["arms"][arm] = result
                            continue
                        result = {}
                        starting_calls = candidate_model.calls if candidate_model else 0
                        if auxiliary:
                            auxiliary_start = len(auxiliary.audit)
                        stage = "recall"
                        trace = RecallTrace()
                        journal = None
                        try:
                            start = perf_counter()
                            if arm == "bm25":
                                ranked = np.argsort(baseline.get_scores(raw_query.split()))[::-1][:args.limit]
                                candidates = [(i, chunks[i]) for i in ranked]
                                recall_ms = (perf_counter() - start) * 1000
                            elif arm == AGENTMEMORY:
                                if native_service:
                                    texts, native_recall_exchange = await asyncio.to_thread(
                                        capture, native_service, "recall", [case, index], agentmemory.query, raw_query, args.limit,
                                    )
                                else:
                                    texts = await asyncio.to_thread(agentmemory.query, raw_query, args.limit)
                                candidates = list(enumerate(texts))
                                recall_ms = (perf_counter() - start) * 1000
                            elif arm == MEMOS:
                                ready, rejected = memos
                                key = (case, index)
                                if key in rejected:
                                    reason = rejected[key]
                                    row["arms"][arm] = {
                                        "error": reason, "error_stage": "formation" if reason.startswith("formation:") else "recall",
                                        "answer_calls": 0, "judge_calls": 0,
                                    }
                                    continue
                                native_memos = ready[key]
                                text = native_memos["context"]
                                candidates = [(0, text)] if text else []
                                recall_ms = native_memos["recall_ms"]
                            elif arm in TREE_PROFILES:
                                stage = "formation"
                                if arm not in tree_results:
                                    generator = SummaryModel(client, args.model, protocol["ordered_tree"], arm)
                                    directory = args.output.with_suffix(".trees")
                                    directory.mkdir(exist_ok=True)
                                    checkpoint = directory / (hashlib.sha256(case.encode()).hexdigest() + ".json")
                                    journal = SummaryJournal(protocol, case, summary_requests,
                                                             delegate=generator, checkpoint=checkpoint)
                                    candidates, lineage = await build_tree(case, chunks, protocol, journal, arm)
                                    tree_results[arm] = candidates, lineage, journal.entries
                                candidates, lineage, entries = tree_results[arm]
                                recall_ms = (perf_counter() - start) * 1000
                            else:
                                profile = profiles[arm]
                                if profile == configured.CONFIGURED and formation_error:
                                    row["arms"][arm] = {"error": formation_error, "error_stage": "formation",
                                                        "answer_calls": 0, "judge_calls": 0}
                                    if auxiliary:
                                        row["arms"][arm]["auxiliary_audit"] = []
                                    row.update(formation_calls=formation_calls, recall_calls=0)
                                    formation_calls = 0
                                    continue
                                if profile not in recalled:
                                    if planner_model:
                                        # 按本题实际先行顺序决定谁调模型，后一臂仍独立建库与召回。
                                        shared = protocol["shared_passage_prefix"]
                                        planner_model.pending = (
                                            row["arms"][order[0]]["passage_decisions"][:shared]
                                            if shared and arm == order[1] else None
                                        )
                                        planner_model.exchanges.clear()
                                    trace_context = (archive.capture() if archive and profile == configured.CONFIGURED
                                                     else nullcontext((trace, {})))
                                    with trace_context as (trace, captured):
                                        hits = await engines[profile].recall(
                                            access, raw_query, args.budget, limit=args.limit, trace=trace,
                                            overhead=lambda _, i: len(f"Memory {i + 1}:\n\n") + 1,
                                        )
                                    if archive and profile == configured.CONFIGURED:
                                        recall_state = captured
                                    if planner_model and planner_model.pending:
                                        raise ValueError("Unused passage decision")
                                    exchanges = list(planner_model.exchanges) if planner_model else []
                                    recalled[profile] = hits, (perf_counter() - start) * 1000, trace, exchanges
                                hits, recall_ms, trace, exchanges = recalled[profile]
                                candidates = [
                                    (configured.reference(item.ref) if profile == configured.CONFIGURED
                                     else item.ref.source_id, item.text) for item in hits
                                ]
                            context, refs = render_context(candidates, args.budget, source_order=arm == source_order_arm)
                            if archive:
                                contexts[arm] = context
                                if arm == configured.CONFIGURED:
                                    capture_candidate_delivery(hits, refs, public_sources)
                                    evidence = {configured.reference(item.ref): item for item in hits}
                                    delivered = [evidence[ref] for ref in refs]
                            delivery = (capture_candidate_delivery(hits, refs, public_sources)
                                        if arm == configured.CONFIGURED and protocol.get("configured_delivery") else None)
                            result = {"evidence": refs,
                                      "context_chars": len(context), "recall_ms": recall_ms,
                                      "context_sha256": hashlib.sha256(context.encode()).hexdigest()}
                            if arm == "bm25":
                                result["evidence_ranges"] = {ref: [(0, len(chunks[int(ref)]))] for ref in refs}
                            elif arm == AGENTMEMORY:
                                result["native_retrieval"] = texts
                                result["native_formation"] = agentmemory_formation
                                if native_service:
                                    result["native_recall_embedding_receipt"] = native_recall_exchange
                            elif arm == MEMOS:
                                result["native_memos_query_sha256"] = native_memos["recall_query_sha256"]
                                result["native_memos_context_sha256"] = native_memos["context_sha256"]
                            elif arm in TREE_PROFILES:
                                if refs != list(lineage):
                                    raise ValueError("Rendered context omitted tree nodes")
                                result.update(summary_lineage=lineage, summary_generations=entries)
                            elif arm == configured.CONFIGURED:
                                result["selection_sha256"] = selection_digest(hits)
                                if protocol.get("sdk_recall_input"):
                                    actual_query = recall_state.get("recall_query_sha256")
                                    if actual_query != hashlib.sha256(raw_query.encode()).hexdigest():
                                        raise ValueError("SDK recall did not receive the official raw query")
                                    result["recall_query_sha256"] = actual_query
                                selected_refs = set(refs)
                                result["delivered_layers"] = dict(Counter(
                                    item.layer or "source" for item in hits if configured.reference(item.ref) in selected_refs
                                ))
                                if delivery is not None:
                                    result["configured_delivery"] = delivery
                            else:
                                result["evidence_ranges"] = evidence_ranges(hits, refs)
                                if args.screen and profile == PRODUCT:
                                    result["selection_sha256"] = selection_digest(hits)
                                    if not args.session_order:
                                        # 一份原生文档对应一个会话，块号就是原始序号。
                                        result["session_delivery_sha256"] = session_delivery_digest(
                                            *render_context(candidates, args.budget, source_order=True))
                                if profile in PLANNER_FOCUS:
                                    result["planning_exchanges"] = exchanges
                                if profile in MODEL_PASSAGE_OPTIONS:
                                    result["passage_decisions"] = exchanges
                            if args.evidence_only:
                                result.update(recall_stages=trace.stages, answer_calls=0, judge_calls=0)
                                row["arms"][arm] = result
                                continue
                            stage = "answer"
                            request = dict(model=protocol["model"], temperature=protocol["temperature"],
                                           messages=format_chat(message=context + "\n" + query, system_message=system))
                            if archive:
                                requests[arm] = {**request, "thinking": protocol["thinking"],
                                                 "max_tokens": protocol["generation_max_length"]}
                            call = (request, result, requests.get(arm), gold, qa_id,
                                    cases[case]["metadata"]["keypoints"] if judge else None)
                            if workers is not None:
                                answers.append(call)
                            else:
                                await answer(*call)
                        except Exception as error:
                            # 摘要回调中的失败信息须在 SDK 包装异常前获取，避免记录请求正文。
                            result.update(error=type(error).__name__, error_stage=stage)
                            if stage == "formation" and journal is not None and journal.failure is not None:
                                result["summary_failure"] = journal.failure
                        if arm != "bm25":
                            result["recall_stages"] = trace.stages
                        if trace.timings_ms:
                            result["recall_timing_ms"] = trace.timings_ms
                        if auxiliary and arm == configured.CONFIGURED:
                            result["auxiliary_audit"] = auxiliary.audit[auxiliary_start:]
                        result.setdefault("answer_calls", 0)
                        result.setdefault("judge_calls", 0)
                        row["arms"][arm] = result
                        if arm == configured.CONFIGURED:
                            row.update(formation_calls=formation_calls, recall_calls=candidate_model.calls - starting_calls)
                            formation_calls = 0
                        if (source_order_arm or protocol["shared_passage_prefix"]) and not recalled:
                            # 共享检索未完成，第二臂不能重新选材。整对留待下一次恢复。
                            row["arms"][order[1]] = {**result, "shared_failure_from": arm}
                            break
                    question = {"text": query, "reference": gold, "raw": raw_query}
                    completion = finish_question(row, question, contexts, delivered, recall_state, requests, answers)
                    if workers is not None:
                        pending.add(workers.create_task(completion))
                    else:
                        await completion
            if embedding and not auxiliary:
                embedding.cache.clear()
    if args.evidence_only:
        return
    valid = [row for row in existing.values() if jointly_valid(row, arms, metric)]
    score_key = "score" if metric in CONTINUOUS_METRICS else "correct"
    scores = {arm: sum(row["arms"][arm][score_key] for row in valid) for arm in arms}
    if metric in CONTINUOUS_METRICS:
        scores = {arm: value / len(valid) if valid else None for arm, value in scores.items()}
    print(json.dumps({"attempted": len(existing), "jointly_valid": len(valid), "scores": scores}), flush=True)
    if not args.screen and args.shard_count == 1 and len(valid) < (len(selected) if args.smoke else 100):
        raise RuntimeError("Insufficient jointly valid evaluations")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--panels", required=True, type=Path)
    parser.add_argument("--split", choices=("dev", "holdout"), default="dev")
    parser.add_argument("--seed", default="best-memory-mab-v1")
    parser.add_argument("--count", type=int, default=120)
    parser.add_argument("--official-full", action="store_true")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--budget", type=int, default=48000)
    parser.add_argument("--baseline", choices=("bm25", AGENTMEMORY, MEMOS, *MEMORY_PROFILES), default="bm25")
    parser.add_argument("--memos-worker", help="Dedicated loopback MemOS Product API")
    parser.add_argument("--memos-worker-audit", type=Path, help="Generation audit emitted by the native MemOS worker")
    parser.add_argument("--memos-prefetch-only", action="store_true",
                        help="Collect and verify native MemOS retrieval without generating answers")
    parser.add_argument("--memos-reference", type=Path, help="Previously collected native MemOS retrieval.json")
    parser.add_argument("--memos-reference-prefix", type=int, metavar="QUESTIONS",
                        help="Score the first QUESTIONS from an immutable MemOS retrieval checkpoint")
    parser.add_argument("--memos-reference-offset", type=int, default=0, metavar="QUESTIONS",
                        help="Skip this many already dispatched questions within the frozen MemOS prefix")
    parser.add_argument("--agentmemory-url", help="Loopback endpoint of the native agentmemory reference")
    parser.add_argument("--agentmemory-runtime", type=Path, help="Sanitized runtime manifest for the reference service")
    parser.add_argument("--agentmemory-control", type=Path, help="Verified full development receipt for native agentmemory")
    parser.add_argument("--factcon-agentmemory-runtime", type=Path, help="Pinned local agentmemory runtime with shared embeddings")
    parser.add_argument("--candidate", choices=(*MEMORY_PROFILES, configured.CONFIGURED), default="hybrid")
    parser.add_argument("--compare-source-order", action="store_true")
    parser.add_argument("--freeze-only", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--selection-max-tokens", type=int, help="Shared passage selection output limit")
    parser.add_argument("--judge-max-tokens", type=int, default=JUDGE_RUNTIME["max_tokens"])
    parser.add_argument("--judge-json", action="store_true", help="Request JSON objects from both summary judges")
    parser.add_argument("--embedding-dir", type=Path)
    parser.add_argument("--shared-auxiliary", action="store_true")
    parser.add_argument("--generation-gate", type=Path)
    parser.add_argument("--answer-jobs", type=int, choices=range(1, 33), default=1,
                        help="Concurrent questions after recall on binary development panels")
    parser.add_argument("--shared-agentmemory-control", type=Path, help="Use a verified shared native FactCon receipt")
    parser.add_argument("--shared-bm25-control", type=Path,
                        help="Reverify and reuse BM25 answers from the same complete native development panel")
    parser.add_argument("--reranker-dir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--base-url")
    parser.add_argument("--model")
    parser.add_argument("--screen-panel")
    parser.add_argument("--evidence-only", action="store_true")
    parser.add_argument("--record-candidate-delivery", action="store_true",
                        help="Retain delivered text for public native development panels")
    parser.add_argument("--evidence-plugin", choices=EVIDENCE_PROFILES)
    parser.add_argument("--summary-group-by-character-budget", action="store_true",
                        help="Use the character budget when grouping TypeScript summary inputs")
    parser.add_argument("--summary-retry-truncated-text", action="store_true",
                        help="Retry the same TypeScript summary once more after both standard text limits truncate")
    tiers.arguments(parser, passages=True)
    configured.arguments(parser)
    tiers.development_modes(parser)
    args = parser.parse_args()
    selection = configured.request(args)
    shared_native = args.factcon_agentmemory_runtime is not None
    native_memos = args.baseline == MEMOS
    native_tree = native_memos and args.candidate in TS_TREE_PROFILES
    if (args.memos_reference_prefix is not None or args.memos_reference_offset) and (
        not native_memos or not args.memos_reference or args.screen != "dev-pool" or args.smoke or args.freeze_only
        or args.memos_reference_prefix is None or not 0 <= args.memos_reference_offset < args.memos_reference_prefix
    ):
        parser.error("A MemOS reference prefix requires a frozen development pool and a positive checkpoint length")
    if native_memos:
        typescript_candidate = (native_tree and args.candidate_runtime != "python") or (
            selection and selection["runtime"] == "ts"
        )
        if (not typescript_candidate or not args.official_full or args.split != "dev"
                or args.shard_count != 1 or not args.shared_auxiliary or not args.generation_gate
                or args.fast_from or args.compare_from or args.save_snapshots or args.reuse_control):
            parser.error("MemOS requires a frozen TS development panel with shared models")
        if native_tree and not args.memos_reference:
            parser.error("TypeScript summary trees require a verified native MemOS reference")
        if args.memos_reference:
            if args.memos_worker or args.memos_worker_audit or args.memos_prefetch_only:
                parser.error("Choose either an existing MemOS reference or a dedicated native worker")
        elif not (args.memos_worker and args.memos_worker_audit):
            parser.error("MemOS collection requires a dedicated native worker and its audit path")
        if args.memos_prefetch_only and args.freeze_only:
            parser.error("MemOS prefetch requires a runnable evaluation")
    elif args.memos_worker or args.memos_worker_audit or args.memos_reference or args.memos_prefetch_only:
        parser.error("MemOS worker and reference options require --baseline memos-oss")
    if args.shared_auxiliary and (
        not (native_tree or (selection and args.local_archive)) or args.passage_cache or args.evidence_only
        or not (args.embedding_dir and args.screen)
        or args.baseline not in ((AGENTMEMORY,) if shared_native else ("bm25", MEMOS))
    ):
        parser.error("Shared auxiliary requires an eligible online candidate and a compatible control")
    if shared_native and (not args.shared_auxiliary or args.agentmemory_url or args.agentmemory_runtime
                          or args.agentmemory_control or args.reuse_control):
        parser.error("Shared native agentmemory requires an isolated runtime and fresh shared auxiliary evaluation")
    if args.shared_agentmemory_control and (
        not shared_native or args.fast_from or args.compare_from or args.save_snapshots
    ):
        parser.error("Shared native control requires a fresh candidate without snapshots")
    if args.shared_bm25_control and (
        args.baseline != "bm25" or not selection or not args.shared_auxiliary or not args.screen
        or not args.local_archive or args.split != "dev" or args.smoke or not args.generation_gate
        or args.freeze_only or args.reuse_control or args.fast_from or args.compare_from or args.save_snapshots
    ):
        parser.error("Shared native BM25 requires an archived configured development run and the shared gate")
    if args.generation_gate and (args.evidence_only or not (args.generation_gate / "limit").is_file()):
        parser.error("Generation admission requires online evaluation and an initialized gate")
    if bool(selection) != (args.candidate == configured.CONFIGURED):
        parser.error("Configured MemoryAgentBench profile requires a candidate assembly")
    if args.record_candidate_delivery and not selection:
        parser.error("Delivery capture requires a configured candidate on a public development panel")
    if selection and (not (args.screen or args.smoke or args.official_full) or args.evidence_only
                      or args.compare_source_order or args.split != "dev"):
        parser.error("Configured MemoryAgentBench candidates require an online development panel")
    if (args.evidence_only or args.evidence_plugin) and (
            not args.screen or args.candidate != PRODUCT or args.baseline != "bm25" or args.compare_source_order
            or args.split != "dev" or args.freeze_only or (args.session_order and args.evidence_plugin)
            or (args.evidence_only and (args.reuse_control or args.base_url))
            or (not args.evidence_only and args.evidence_plugin not in PAIRED_EVIDENCE.values())):
        parser.error("Expected a single SDK experiment on a development panel")
    if args.count < 100 or args.limit < 1 or args.budget < 1:
        parser.error("Invalid panel size or retrieval budget")
    if args.judge_max_tokens < 1:
        parser.error("Invalid judge output budget")
    if args.official_full and args.smoke and args.split != "dev":
        parser.error("Smoke requires a development panel")
    if args.smoke and args.shard_count != 1:
        parser.error("Smoke is limited to a single unsharded process")
    native_reference = args.baseline == AGENTMEMORY
    if shared_native:
        from factcon_agentmemory import contract

        agentmemory_runtime = contract(args.factcon_agentmemory_runtime, (args.embedding_dir / "manifest.json").read_bytes())
    elif native_reference:
        if not args.agentmemory_runtime or args.reuse_control:
            parser.error("Native agentmemory requires its runtime manifest")
        if args.agentmemory_control:
            if (args.agentmemory_url or args.screen or args.smoke or not args.official_full or args.split != "dev"
                    or args.shard_count != 1 or args.passage_cache or args.session_order):
                parser.error("Native control reuse requires a complete unsharded development panel and no live endpoint")
        else:
            url = urlsplit(args.agentmemory_url or "")
            if (url.scheme != "http" or url.hostname not in ("127.0.0.1", "::1")
                    or not url.port or url.netloc != url.hostname.replace("::1", "[::1]") + f":{url.port}"
                    or url.path not in ("", "/") or url.query or url.fragment):
                parser.error("Native agentmemory requires a loopback endpoint")
        agentmemory_runtime = json.loads(args.agentmemory_runtime.read_text())
        if (set(agentmemory_runtime) != {"package", "engine", "embedding", "dependency_lock_sha256", "formation"}
                or not all(isinstance(value, str) and value.strip() for value in agentmemory_runtime.values())):
            parser.error("Invalid native agentmemory runtime manifest")
    elif args.agentmemory_url or args.agentmemory_runtime or args.agentmemory_control:
        parser.error("Native agentmemory options require --baseline agentmemory")
    if args.compare_source_order:
        if args.candidate in (*TREE_PROFILES, *SESSION_COMPOSERS):
            parser.error("Candidate already follows the source order")
        if args.baseline != "bm25":
            parser.error("Source order comparison uses one shared recall profile")
        arms = [args.candidate, f"{args.candidate}-source-order"]
        profiles = dict.fromkeys(arms, args.candidate)
    else:
        if args.baseline == args.candidate:
            parser.error("Choose distinct recall profiles")
        arms = [args.baseline, args.candidate]
        profiles = {name: name for name in arms if name not in ("bm25", AGENTMEMORY, MEMOS)}
    profile_names = set(profiles.values())
    if args.summary_group_by_character_budget and not set(TS_TREE_PROFILES).intersection(profile_names):
        parser.error("Character budget grouping requires a TypeScript summary tree")
    if args.summary_retry_truncated_text and not set(TS_TREE_PROFILES).intersection(profile_names):
        parser.error("Truncated text recovery requires a TypeScript summary tree")
    passage_selection = selection_protocol(profile_names, args.model, max_tokens=args.selection_max_tokens)
    config, cases = load_inputs(args.upstream, args.config, args.dataset)
    if native_reference and not config["sub_dataset"].startswith("factconsolidation_"):
        parser.error("The upstream agentmemory adapter expects a numbered FactCon history")
    if args.official_full:
        panels = official_full_panel(cases, args.split)
        panel = {"revision": DATA_REVISION, "dataset": digest(args.dataset), "config": digest(args.config),
                 "mode": "official-full", "count": len(panels[args.split]), "panels": panels}
    else:
        panel = {"revision": DATA_REVISION, "dataset": digest(args.dataset), "config": digest(args.config),
                 "seed": args.seed, "count": args.count, "panels": freeze(cases, args.seed, args.count)}
    if args.panels.exists():
        if json.loads(args.panels.read_text()) != panel:
            raise ValueError("Frozen panel differs")
    else:
        atomic_json(args.panels, panel)
    if args.freeze_only:
        print(args.panels, digest(args.panels))
        return
    if args.baseline == PRODUCT:
        parser.error("Use recommended as the candidate")
    uses_vectors = bool({PRODUCT, configured.CONFIGURED} & profile_names) or any(
        name.startswith("hybrid") for name in profile_names
    )
    if not all((args.output, args.base_url or args.evidence_only, args.model)) or (uses_vectors and not args.embedding_dir):
        parser.error("Evaluation requires output, embedding assets and model configuration")
    if RERANK_PROFILES.intersection(profile_names) and not args.reranker_dir:
        parser.error("Reranking requires reranker assets")
    official = load_official(args.upstream)
    metric = primary_metric(config["sub_dataset"])
    if args.answer_jobs > 1 and (
        args.split != "dev" or not args.generation_gate or args.evidence_only
        or metric in CONTINUOUS_METRICS or args.compare_source_order or shared_passage_prefix(profile_names)
    ):
        parser.error("Concurrent answers require binary development tasks with an independent recall and a shared gate")
    if args.judge_json and metric != SUMMARY_METRIC:
        parser.error("JSON judge mode requires a summary metric")
    official_paths = OFFICIAL_FILES + (("llm_based_eval/summarization_evaluate.py",) if metric == SUMMARY_METRIC else ())
    if native_reference:
        official_paths += AGENTMEMORY_FILES
    selected = context_shard(panel["panels"][args.split], args.shard_count, args.shard_index)
    if args.screen:
        population = [((case, i), config["sub_dataset"], len(cases[case]["context"]),
                       len(cases[case]["questions"][i])) for case, i in selected]
        selected = tiers.sample(args, args.screen_panel, population)
    if args.smoke:
        selected = [row for row in selected if row[0] == selected[0][0]][:3]
    protocol = {
        "evaluation": configured.evaluation(args, selection) if selection else evaluation(
                                 args.candidate, args.model, args.embedding_dir, args.budget, args.limit,
                                 overrides=(args.compare_source_order, args.baseline not in ("bm25", AGENTMEMORY),
                                            args.selection_max_tokens, args.reranker_dir)),
        "upstream_commit": UPSTREAM_REVISION, "engine_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True).strip(),
        "runner_sha": digest(Path(__file__)), "omni_adapter_sha": digest(Path(__file__).with_name("omni_dialogue.py")),
        "official_files": {name: digest(args.upstream / name) for name in official_paths},
        "data_revision": DATA_REVISION, "dataset": digest(args.dataset), "config": digest(args.config),
        "source": config["sub_dataset"], "primary_metric": metric,
        "panel_sha": digest(args.panels), "split": args.split, "questions": len(selected), "smoke": args.smoke,
        "panel_mode": "official-full" if args.official_full else "context-disjoint",
        "shard_count": args.shard_count, "shard_index": args.shard_index,
        "assigned_cases": list(dict.fromkeys(case for case, _ in selected)),
        "execution_environment": execution_environment(),
        "dependencies": {name: version(name) for name in ("nltk", "tiktoken", "rouge-score", "rank-bm25", "pyarrow")},
        "nltk_resources": official[-1],
        "embedding_manifest": digest(args.embedding_dir / "manifest.json") if uses_vectors else None,
        "ordered_overview": OVERVIEW if "ordered-overview" in profile_names else None,
        "arms": arms, "memory_profiles": profiles, "budget": args.budget, "limit": args.limit,
        "source_order_arm": arms[1] if args.compare_source_order else None,
        "evidence_ranges": "source-chars-v1",
        "planning": planning_protocol(profile_names, args.model),
        "passage_selection": passage_selection,
        "shared_passage_prefix": shared_passage_prefix(profile_names),
        "term_windows": [name for name in profile_names if name == TERM_WINDOWS],
        "passage_filters": {p: PASSAGE_FILTERS[p] for p in profile_names if p in PASSAGE_FILTERS},
        "whole_passage_inputs": sorted(profile_names & WHOLE_PASSAGE_INPUTS),
        "proximity_planning": PROXIMITY_PROTOCOL if PROXIMITY in profile_names else None,
        "planning_exchanges": "request-response-sha256-v1" if PLANNER_FOCUS.keys() & profile_names else None,
        "reranker_manifest": digest(args.reranker_dir / "manifest.json") if args.reranker_dir else None,
        "arm_order_seed": args.seed, "arm_order": ARM_ORDER, "cache_queries": False,
        "span_coverage": SPAN_COVERAGE if SPAN_PROFILES.intersection(profile_names) else None,
        "anchor_spans": [p for p in profile_names if p == ANCHOR_SPANS],
        "lexical_spans": LEXICAL_SPANS if LEXICAL_SCORING.keys() & set(profile_names) else None,
        "lexical_scoring": {p: LEXICAL_SCORING[p] for p in profile_names if p in LEXICAL_SCORING},
        "span_rerank": ({**SPAN_RERANK, "manifest": digest(args.reranker_dir / "manifest.json")}
                        if "hybrid-span-rerank" in profile_names else None),
        "windowed_rerank": ({**WINDOWED_RERANK, "manifest": digest(args.reranker_dir / "manifest.json")}
                            if "hybrid-windowed-rerank" in profile_names else None),
        "base_url": args.base_url, "model": args.model, "temperature": 0, "thinking": False,
        "generation_max_length": config["generation_max_length"], "chunk_size": config["chunk_size"],
        "answer_exchange": ANSWER_EXCHANGE,
    }
    if args.shared_auxiliary and args.screen and args.split == "dev":
        args.structured_timeout = configured.STRUCTURED_TIMEOUT
        protocol["structured_timeout_seconds"] = args.structured_timeout
    if args.shared_auxiliary:
        protocol["auxiliary_manifest"] = protocol["embedding_manifest"] or digest(args.embedding_dir / "manifest.json")
    if args.generation_gate:
        protocol["generation_gate"] = GenerationGate(args.generation_gate).identity
    if args.answer_jobs > 1:
        protocol["answer_jobs"] = args.answer_jobs
    if metric == RECOMMENDATION_METRIC:
        protocol["recommendation"] = recommendation_protocol(args.dataset)
    if LEXICAL_DELIVERY in profile_names:
        protocol["lexical_delivery"] = {"plugin": "lexical_window.passages", "locator": "term.window",
                                        "options": asdict(LEXICAL_DELIVERY_CONFIG)}
    if args.record_candidate_delivery:
        protocol["configured_delivery"] = PUBLIC_CANDIDATE_DELIVERY
    if args.local_archive and args.split == "dev" and configured.CONFIGURED in arms:
        protocol["sdk_recall_input"] = SDK_RECALL_INPUT
    if native_reference:
        protocol["agentmemory"] = {"adapter": "native-fact-write-and-rank-v1"}
        if shared_native:
            protocol["agentmemory"]["shared_runtime"] = agentmemory_runtime
        else:
            protocol["agentmemory"].update(runtime=agentmemory_runtime,
                                           runtime_manifest_sha256=digest(args.agentmemory_runtime))
    if TREE_PROFILES.keys() & profile_names:
        protocol["ordered_tree"] = tree_protocol(
            args.model, arms, group_by_character_budget=args.summary_group_by_character_budget,
            retry_truncated_text=args.summary_retry_truncated_text,
        )
    if metric == SUMMARY_METRIC:
        protocol["judge_runtime"] = dict(JUDGE_RUNTIME, model=args.model, base_url=args.base_url,
                                         max_tokens=args.judge_max_tokens)
        if args.judge_json:
            protocol["judge_runtime"]["response_format"] = "json_object"
        protocol["judge_exchanges"] = "prompt-response-sha256-v1"
        protocol["summary_adapter_sha"] = digest(Path(__file__).with_name("memoryagentbench_summary.py"))
    args.control = (load_native_control(args.agentmemory_control, protocol, selected,
                                        args.upstream, args.config, args.dataset)
                    if args.agentmemory_control else tiers.bind(args, protocol, args.baseline, allow_research=native_tree))
    if args.shared_agentmemory_control:
        args.control = load_shared_native_control(args.shared_agentmemory_control.resolve(), args.output, protocol, selected,
                                                  args.upstream, args.config, args.dataset)
    if args.shared_bm25_control:
        args.control = load_shared_bm25_control(args.shared_bm25_control.resolve(), args.output, protocol, selected,
                                               args.upstream, args.config, args.dataset)
    if native_reference and not args.screen and selection is None:
        protocol["evaluation"]["track"] = "research"
    if args.evidence_only:
        protocol["screening"]["evidence_only"] = True
        protocol["arms"] = [PRODUCT]
    candidate_first = candidate_first_questions(selected if args.screen else panel["panels"][args.split], args.seed)
    memos = None
    if native_memos:
        window = checkpoint_slice(args.memos_reference_prefix, args.memos_reference_offset, len(selected))
        histories, queries = reference_inputs(cases, selected, config, official)
        memos = asyncio.run(prepare_reference(args, protocol, histories, queries))
        if args.memos_prefetch_only:
            ready, rejected = memos
            print(json.dumps({"kind": "native-memos-retrieval", "planned": len(queries), "ready": len(ready),
                              "excluded": len(rejected), **protocol["memos"]}), flush=True)
            return
        selected = selected[window]
    asyncio.run(run(args, config, cases, selected, protocol, official, candidate_first, memos=memos))
    if shared_native or args.shared_bm25_control or (args.shared_auxiliary and (args.save_snapshots or args.compare_from)):
        from merge_memoryagentbench_shards import regrade

        saved = json.loads(args.output.read_bytes())
        verified = regrade(saved["protocol"], saved["rows"], args.upstream, args.config, args.dataset,
                           local_receipt=args.output)
        if verified != sum("error" not in arm for row in saved["rows"] for arm in row["arms"].values()):
            raise ValueError("Incomplete native MemoryAgentBench grading replay")
    if args.passage_cache:
        args.passage_cache.finish(args.output)


if __name__ == "__main__":
    main()
