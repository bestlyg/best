"""以统一 Qwen 网关与远程辅助模型原生比较 PersonaMem-v2 上的 Advanced 和 MemOS。"""

import argparse
import asyncio
from copy import copy
from fcntl import LOCK_EX, LOCK_NB, flock
import json
import os
import subprocess
import sys
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from uuid import uuid4

import httpx
from openai import APIError, AsyncOpenAI

import configured_candidate as configured
from adaptive_evaluation import Admission, dispatch, load_workers
from auxiliary_models import AUXILIARY_RETRY_POLICY, AuxiliaryModels, DEFAULT_PATH, SharedAuxiliaryModels
from benchmark_env import execution_environment
from benchmark_order import ARM_ORDER, candidate_first_questions
from best_memory.openai_model import EmptyCompletionError
from evaluation_tiers import stratified
from generation_gate import GenerationGate
from generation_transport import GENERATION_TRANSPORT, Gateway
from local_evaluation import write_json
import omni_dialogue as omni
import omni_persona as persona
from omni_persona_candidate import run_case, run_history, verify
from omni_persona_memos import MEMOS
from product_baseline import fingerprint
from paired_round_report import paired
from product_compare import MemOSMemory
from product_report import timings
from project_sota import persona_environment, verdict
from qdrant_readiness import GRAPH_STORAGE_AUDIT, STORAGE_AUDITS, record_storage, storage_verified


GATEWAY_AUDIT = "same-request-transport-retry-v1"


def audit_tail(path, start, contract):
    """核对 worker 的共享参数，并原样保留失败供共同有效性核验。"""
    records = [json.loads(line) for line in path.read_bytes().splitlines()[start:]]
    fields = ("model", "endpoint_sha256", "temperature", "max_tokens", "top_p", "thinking", "timeout_seconds")
    if any(any(row[key] != contract[key] for key in fields) for row in records):
        raise ValueError("MemOS generated outside the shared model contract")
    return records


def verified_gateway_calls(calls, policy):
    """仅允许同一角色中恢复完成的同请求传输重试。"""
    if policy is None:
        return all(call["verified_response"] for call in calls)
    if policy != GATEWAY_AUDIT:
        raise ValueError("Unexpected gateway audit policy")
    verified = set()
    for call in reversed(calls):
        identity = call.get("request_sha256"), call.get("operation_id")
        if call["verified_response"]:
            if identity[0] is not None:
                verified.add(identity)
        elif (call.get("response_model") is not None or not call.get("retryable_transport")
              or identity not in verified):
            return False
    return True


def matched_calls(report, model_audit, auxiliary_audit, spec, policy=None):
    """只在两侧实际使用共享服务且取得原生判分时签发核验。"""
    own, memos = model_audit[configured.CONFIGURED], model_audit[MEMOS]
    return bool(memos["formation"] and memos["answer"] and own) and (
        all(verified_gateway_calls(calls, policy) for calls in (own, *memos.values()))
        and all(spec.verify_receipts(auxiliary_audit[name]) for name in (configured.CONFIGURED, MEMOS))
        and report["valid"] == 1
    )


def select_task(candidates):
    """在查看任何答案或候选输出以前按完整历史长度固定接入样本。"""
    return min(candidates, key=lambda item: (item[1].stat().st_size, item[0]["row_idx"]))


def reusable_advanced(source, protocol, spec):
    """取已经完成的 Advanced 臂，冻结输入与原生运行契约。"""
    prior = source["protocol"]
    same = ("selected", "history_sha256", "budget", "limit", "endpoint_sha256", "execution_order",
            "model_audit_policy", "environment", "auxiliary", "formal")
    worker_fields = ("model", "endpoint_sha256", "max_tokens", "temperature", "top_p", "thinking",
                     "timeout_seconds", "generation_gate", "generation_transport", "memos_runtime",
                     "environment", "qdrant_timeout_seconds")
    if (prior["formal"] or any(prior.get(key) != protocol.get(key) for key in same)
            or any(prior["memos"].get(key) != protocol["memos"].get(key) for key in worker_fields)):
        raise ValueError("The original Persona run uses a different pairing protocol")
    name = configured.CONFIGURED
    row, = source["rows"]
    arm = row["arms"][name]
    calls = source["model_audit"][name]
    auxiliary = source["auxiliary_audit"][name]
    if (type(arm.get("correct")) is not bool or not calls
            or not verified_gateway_calls(calls, prior.get("model_audit_policy"))
            or not spec.verify_receipts(auxiliary)):
        raise ValueError("The original Advanced arm lacks a reusable native answer or model receipt")
    return {**row, "arms": {name: arm}}, source["candidate_assembly"], auxiliary, calls


async def run_pair(args, native, task, *, advanced_first=True, gate=None, reuse_advanced_from=None, group=None):
    """运行一份历史。两臂、辅助审计和 SDK 存储均以这一题为单位隔离。"""
    if reuse_advanced_from is not None and os.environ.get(configured.FREEZE_PATH):
        raise ValueError("Frozen Advanced requires a fresh candidate run")
    if args.output.exists():
        raise ValueError("Expected new comparison output")
    identity, path, *_ = task
    if group is not None and (reuse_advanced_from is not None or task != group[0]
                              or any(t[0]["case"] != identity["case"] or t[1] != path for t in group)
                              or len({t[0]["row_idx"] for t in group}) != len(group)
                              or len({t[0]["index"] for t in group}) != len(group)):
        raise ValueError("Persona group must contain unique questions from one complete history")
    arm_order = [configured.CONFIGURED, MEMOS] if advanced_first else [MEMOS, configured.CONFIGURED]
    args.model, args.budget, args.limit = persona.MODEL, persona.BUDGET, persona.LIMIT
    args.candidate_factory = "examples.evaluation_candidate:advanced_with_shared_reranker"
    args.candidate_preset = args.candidate_config = None
    args.local_archive = True
    spec = AuxiliaryModels.load(args.auxiliary_config)
    args.embedding_dir = args.output.parent / "auxiliary"
    selection = configured.request(args)
    endpoint = os.environ["MODEL_ENDPOINT"]
    endpoint_sha = sha256(endpoint.encode()).hexdigest()
    protocol = {**{key: native[key] for key in ("model", "answer_thinking", "answer_max_tokens", "csv_sha256",
                                                "units_sha256", "omni_revision")},
                "count": 1, "budget": args.budget, "limit": args.limit, "formal": False,
                "selected": identity, "history_sha256": omni.digest(path), "endpoint_sha256": endpoint_sha,
                "execution_order": arm_order, "model_audit_policy": GATEWAY_AUDIT,
                "environment": execution_environment()}
    if group is not None:
        protocol.update(count=len(group), selected=[t[0] for t in group], grouped_history=True)
    if "task_inputs" in native:
        protocol["task_inputs"] = native["task_inputs"]
    source = None if reuse_advanced_from is None else await verify_pair(
        SimpleNamespace(output=reuse_advanced_from), native, task,
    )

    async with (
        httpx.AsyncClient(base_url=spec.base_url + "/", timeout=spec.timeout_seconds, trust_env=False) as auxiliary,
        httpx.AsyncClient(base_url=args.worker, timeout=1800, trust_env=False) as worker,
        AsyncOpenAI(base_url=endpoint, api_key=os.environ["BEST_MEMORY_API_KEY"], timeout=180, max_retries=0) as qwen,
    ):
        contract = (await worker.get("/benchmark-contract")).raise_for_status().json()
        auxiliary_transport = contract.get("auxiliary_transport")
        if (contract["model"] != args.model or contract["endpoint_sha256"] != endpoint_sha
                or contract.get("generation_transport") != GENERATION_TRANSPORT
                or contract.get("storage_audit") not in STORAGE_AUDITS
                or contract["auxiliary_config_sha256"] != omni.digest(args.auxiliary_config)
                or auxiliary_transport not in (None, AUXILIARY_RETRY_POLICY)
                or contract.get("generation_gate") != (gate.identity if gate else None)
                or contract["audit_file"] != args.worker_audit.name
                or contract["auxiliary_audit_file"] != args.worker_audit.with_suffix(".auxiliary.jsonl").name):
            raise ValueError("MemOS worker contract differs")
        catalog = spec.verify_catalog((await auxiliary.get("models")).raise_for_status().json())
        args.embedding_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
        write_json(args.embedding_dir / "manifest.json", {"configuration": asdict(spec), "registered": catalog})
        protocol["auxiliary"] = {"manifest_sha256": omni.digest(args.embedding_dir / "manifest.json"),
                                 "config_sha256": contract["auxiliary_config_sha256"],
                                 **({"transport": auxiliary_transport} if auxiliary_transport else {})}
        protocol["memos"] = contract
        if source is None:
            protocol["evaluation"] = configured.evaluation(args, selection)
        else:
            protocol["evaluation"] = source["protocol"]["evaluation"]
            protocol["advanced_reuse"] = {"receipt_sha256": omni.digest(reuse_advanced_from)}
            archived = reusable_advanced(source, protocol, spec)
        write_json(args.output.with_suffix(".plan.json"), protocol)

        if group is not None:
            return await run_group(args, protocol, group, worker, auxiliary, spec, qwen, gate, selection)

        async def advanced():
            if source is not None:
                return archived
            gateway = Gateway(qwen, args.model, gate)
            shared = SharedAuxiliaryModels(auxiliary, spec, retry_transport=auxiliary_transport is not None)
            row, assembly = await run_case(args, selection, protocol, task, shared, gateway)
            write_json(args.output.with_suffix(".advanced.json"),
                       {"protocol": protocol, "row": row, "assembly": assembly, "audit": gateway.audit,
                        "auxiliary_audit": shared.audit, "auxiliary_transport_failures": shared.transport_failures})
            return row, assembly, shared.audit, gateway.audit

        async def competitor():
            return await run_competitor(args, worker, Gateway(qwen, args.model, gate), protocol, task)

        operations = {configured.CONFIGURED: advanced, MEMOS: competitor}
        arms = {name: await operations[name]() for name in arm_order}
        row, assembly, shared_audit, advanced_calls = arms[configured.CONFIGURED]
        arm, aux_records, memos_calls = arms[MEMOS]
        report = await verify(protocol, [(task, arm)], {identity["row_idx"]: row},
                              receipt=reuse_advanced_from or args.output)
        audited_auxiliary = {configured.CONFIGURED: shared_audit, MEMOS: aux_records}
        model_audit = {configured.CONFIGURED: advanced_calls, MEMOS: memos_calls}
        verified_storage = storage_verified(contract["storage_audit"], arm, arm)
        strict = verified_storage and matched_calls(report, model_audit, audited_auxiliary, spec, GATEWAY_AUDIT)
        document = {"protocol": protocol, "candidate_assembly": assembly, "rows": [
            {**identity, "arms": {**row["arms"], MEMOS: arm}},
        ], "verified": report, "shared_roles_verified": strict,
                    "auxiliary_audit": audited_auxiliary, "model_audit": model_audit,
                    "inputs_sha256": fingerprint([identity, protocol["history_sha256"]])}
        write_json(args.output, document)
        summary = summarize_batch(1, [document])
        valid = summary["valid"]
        advanced_correct = summary["candidate_correct"] if valid else None
        memos_correct = summary["baseline_correct"] if valid else None
        comparison = (f"Advanced {advanced_correct}/{valid}，MemOS OSS {memos_correct}/{valid}，"
                      f"差 {(advanced_correct-memos_correct)/valid*100:+.2f} 个百分点。"
                      if valid else f"原生判分有效 {report['valid']} 对。")
        # 批内逐题报告只展示该题分数，整批按冻结的完整题单结算。
        if not args.resume and args.count == 1:
            decision = verdict("persona", MEMOS, "准确率", valid, memos_correct, advanced_correct,
                               matched=persona_environment(protocol))
            comparison += "\n\n" + decision
            print(decision, file=sys.stderr)
        execution_note = ("沿用原历史、原 Advanced 交付及判分。此次仅重跑 MemOS。" if source is not None
                          else "同一公开开发历史，保留两侧执行顺序。")
        (args.output.parent / "report.md").write_text(
            "# PersonaMem-v2 同模型接入验证\n\n"
            f"有效配对 {valid}/1。{comparison}\n\n"
            f"统一模型调用和实际辅助服务使用{'已核验' if strict else '待补齐'}。\n\n"
            f"MemOS 写入前、写入后及召回后的向量库状态{'已核验' if verified_storage else '未通过核验'}。\n\n"
            f"- 生成模型 {args.model}，两侧使用同一网关和原生选择题模板。\n"
            f"- 两侧答题思考{'开启' if protocol['answer_thinking'] else '关闭'}。\n"
            f"- 两侧共用 {spec.embedding_model} 向量和 {spec.reranker_model} 重排。Advanced 使用宿主重排插件。\n"
            f"- {execution_note}\n\n"
            f"[原生评分及调用审计]({args.output.name}) · [冻结配置]({args.output.with_suffix('.plan.json').name})\n",
            encoding="utf-8",
        )
        print(json.dumps({"valid": valid, "native_pairs": report["valid"], "shared_roles_verified": strict,
                          "advanced_correct": advanced_correct, "memos_correct": memos_correct}))
        return document


async def run_group(args, protocol, tasks, worker, auxiliary, spec, qwen, gate, selection):
    """保存单份形成收件和所有问题的原生请求，以用户为单位提交归档。"""
    candidate_receipts = {}

    async def candidate():
        shared = SharedAuxiliaryModels(auxiliary, spec, retry_transport=protocol["auxiliary"].get("transport") is not None)
        return await run_history(args, selection, protocol, tasks, shared, Gateway(qwen, args.model, gate),
                                 receipts=candidate_receipts)

    async def competitor():
        return await competitor_history(args, worker, Gateway(qwen, args.model, gate), protocol, tasks,
                                        checkpoint=args.output.with_suffix(".memos.json"))

    operations = {configured.CONFIGURED: candidate, MEMOS: competitor}
    arms = {name: await operations[name]() for name in protocol["execution_order"]}
    rows, assembly = arms[configured.CONFIGURED]
    formation, memos = arms[MEMOS]
    arm, aux, calls = formation
    document = {"protocol": protocol, "candidate_assembly": assembly, "formation": {
        configured.CONFIGURED: candidate_receipts.pop("formation"), MEMOS: {"arm": arm, "aux": aux, "model": calls},
    }, "rows": [], "receipts": []}
    for task, row, (arm, aux, audit) in zip(tasks, rows, memos, strict=True):
        document["rows"].append({**row, "arms": {**row["arms"], MEMOS: arm}})
        document["receipts"].append({configured.CONFIGURED: candidate_receipts[task[0]["row_idx"]],
                                     MEMOS: {"aux": aux, "model": audit}})
    document["verified"] = await verify_group(protocol, tasks, document, spec, receipt=args.output)
    write_json(args.output, document)
    return document


async def verify_group(protocol, tasks, document, spec, *, receipt=None):
    """用逐题实际收件重算共同有效分母；共用形成收件不会重复计费。"""
    formation = document["formation"]
    own_model, own_aux = formation[configured.CONFIGURED]
    memos = formation[MEMOS]
    rows = document["rows"]
    if (not protocol.get("grouped_history") or protocol["count"] != len(tasks)
            or protocol["selected"] != [t[0] for t in tasks]
            or protocol["history_sha256"] != omni.digest(tasks[0][1])):
        raise ValueError("Different grouped Persona history or question order")
    common = []
    for task, row, recorded in zip(tasks, rows, document["receipts"], strict=True):
        baseline = row["arms"][MEMOS]
        number = task[0]["row_idx"]
        # 逐题重放实际作答，某道题的传输失败不应作废同历史其他题。
        score = await verify(protocol, [(task, baseline)], {number: row}, receipt=receipt)
        own_calls, own_receipts = recorded[configured.CONFIGURED]
        other = recorded[MEMOS]
        calls = {configured.CONFIGURED: own_model + own_calls,
                 MEMOS: {**other["model"], "formation": memos["model"]}}
        aux = {configured.CONFIGURED: own_aux + own_receipts, MEMOS: memos["aux"] + other["aux"]}
        if (own_calls and storage_verified(protocol["memos"].get("storage_audit"), memos["arm"], baseline)
                and matched_calls(score, calls, aux, spec, protocol["model_audit_policy"])):
            common.append(row)
    summary = paired(common, MEMOS, configured.CONFIGURED)
    # 同一份历史产生的题目相互相关，单用户结果只报告配对计数。
    summary.pop("mcnemar_p")
    invalid = len(tasks) - len(common)
    return {**summary, "attempted": len(tasks), "invalid": invalid, "strict_excluded": invalid,
            "valid_rows": [row["row_idx"] for row in common]}


async def verify_pair(args, native, task, *, reuse_advanced_from=None):
    """离线按同一公布题单和原生模板复核已保存的两侧判分。"""
    doc = json.loads(args.output.read_bytes())
    protocol = doc["protocol"]
    plan = json.loads(args.output.with_suffix(".plan.json").read_bytes())
    identity, path, *_ = task
    row, = doc["rows"]
    if (plan != protocol or native.get("task_inputs") != protocol.get("task_inputs")
            or protocol["selected"] != identity or protocol["history_sha256"] != omni.digest(path)
            or any(native[key] != protocol[key] for key in (
                "model", "answer_thinking", "answer_max_tokens", "csv_sha256", "units_sha256", "omni_revision",
            ))
            or doc["inputs_sha256"] != fingerprint([identity, protocol["history_sha256"]])):
        raise ValueError("Different matched Persona task or model protocol")
    arms = row["arms"]
    candidate = {**row, "arms": {configured.CONFIGURED: arms[configured.CONFIGURED]}}
    comparison = await verify(protocol, [(task, arms[MEMOS])], {identity["row_idx"]: candidate},
                              receipt=reuse_advanced_from or args.output)
    manifest = args.output.parent / "auxiliary/manifest.json"
    transport = protocol["auxiliary"].get("transport")
    if (omni.digest(manifest) != protocol["auxiliary"]["manifest_sha256"]
            or protocol["memos"].get("generation_transport") not in (None, GENERATION_TRANSPORT)
            or transport not in (None, AUXILIARY_RETRY_POLICY)
            or transport != protocol["memos"].get("auxiliary_transport")):
        raise ValueError("Saved auxiliary manifest or transport contract differs")
    models = json.loads(manifest.read_bytes())
    spec = AuxiliaryModels(**models["configuration"])
    spec.verify_catalog({"data": models["registered"]})
    if "advanced_reuse" in protocol or reuse_advanced_from is not None:
        if reuse_advanced_from is None or protocol.get("advanced_reuse") != {
            "receipt_sha256": omni.digest(reuse_advanced_from)
        }:
            raise ValueError("Archived Persona repair requires the bound original Advanced receipt")
        if protocol["memos"].get("storage_audit") not in STORAGE_AUDITS:
            raise ValueError("Archived Persona repair requires a native storage audit")
        source = await verify_pair(SimpleNamespace(output=reuse_advanced_from), native, task)
        if (protocol["evaluation"] != source["protocol"]["evaluation"]
                or (candidate, doc["candidate_assembly"], doc["auxiliary_audit"][configured.CONFIGURED],
                    doc["model_audit"][configured.CONFIGURED]) != reusable_advanced(source, protocol, spec)):
            raise ValueError("The reused Advanced arm differs from its original receipt")
    arm = arms[MEMOS]
    strict = storage_verified(protocol["memos"].get("storage_audit"), arm, arm) and matched_calls(
        comparison, doc["model_audit"], doc["auxiliary_audit"], spec, protocol.get("model_audit_policy"),
    )
    if comparison != doc["verified"] or strict is not doc["shared_roles_verified"]:
        raise ValueError("Saved Persona score or audit coverage differs")
    return doc



async def run_competitor(args, worker, gateway, protocol, task):
    """执行原生 MemOS 三阶段。传输失败留在该题回执，保留网关与辅助收件。"""
    formation, questions = await competitor_history(args, worker, gateway, protocol, [task])
    arm, aux, audit = questions[0]
    storage = {**formation[0].get("storage_audit", {}), **arm.get("storage_audit", {})}
    arm.update(formation[0])
    if storage:
        arm["storage_audit"] = storage
    return arm, formation[1] + aux, {"formation": formation[2], **audit}


async def competitor_history(args, worker, gateway, protocol, tasks, *, checkpoint=None):
    """在同一个隔离 cube 写入一次。随后独立检索和回答，保持分阶段收件。"""
    from personamem_v2.pm_responses import extract_choice_answer, pm_response

    aux_path = args.worker_audit.with_suffix(".auxiliary.jsonl")
    aux_offset = aux_path.stat().st_size
    model_offset = len(args.worker_audit.read_bytes().splitlines())

    def worker_receipts():
        nonlocal aux_offset, model_offset
        with aux_path.open("rb") as stream:
            stream.seek(aux_offset)
            aux = [json.loads(line) for line in stream]
            aux_offset = stream.tell()
        calls = audit_tail(args.worker_audit, model_offset, protocol["memos"])
        model_offset += len(calls)
        return aux, calls

    memos = MemOSMemory(worker, "fast", args.limit, args.budget)
    visible = persona.history(tasks[0][1])
    storage_policy = protocol["memos"].get("storage_audit")
    formation = {}
    recoverable = (httpx.HTTPError, APIError, RuntimeError, EmptyCompletionError)
    try:
        if storage_policy in STORAGE_AUDITS:
            await record_storage(worker, formation, "before_formation", policy=storage_policy)
        start = perf_counter()
        await memos.ingest([(ref, role, at, text) for _, ref, at, role, text in visible], 0)
        formation["formation_ms"] = (perf_counter() - start) * 1000
        if storage_policy in STORAGE_AUDITS:
            await record_storage(worker, formation, "after_formation", populated=True, policy=storage_policy)
    except recoverable as error:
        formation.update(error=type(error).__name__, error_stage="formation")
    formed = (formation, *worker_receipts())
    questions = []
    if checkpoint is not None:
        write_json(checkpoint, {"formation": formed, "questions": questions})
    for _, _, query, choices, label, _ in tasks:
        arm = {k: formation[k] for k in ("error", "error_stage") if k in formation}
        stage = "recall"
        answer_offset = len(gateway.audit)
        if "error" not in arm:
            try:
                if storage_policy == GRAPH_STORAGE_AUDIT:
                    await record_storage(worker, arm, "before_recall", populated=True, policy=storage_policy)
                start = perf_counter()
                context = await memos.search(query)
                recalled = perf_counter()
                if storage_policy in STORAGE_AUDITS:
                    await record_storage(worker, arm, "after_recall", populated=True, policy=storage_policy)
                arm.update(context=context, context_sha256=sha256(context.encode()).hexdigest(),
                           context_chars=len(context), recall_ms=(recalled - start) * 1000)
                stage = "answer"
                output, _ = await pm_response(omni.DialogueCall(gateway, protocol, arm, "answer"),
                                               args.model, context, query, choices)
                arm.update(answer=output, correct=extract_choice_answer(output, label)[0])
            except recoverable as error:
                arm.update(error=type(error).__name__, error_stage=stage)
        aux, calls = worker_receipts()
        questions.append((arm, aux, {"recall": calls, "answer": gateway.audit[answer_offset:]}))
        if checkpoint is not None:
            write_json(checkpoint, {"formation": formed, "questions": questions})
    return formed, questions


def batch_plan(native, candidates, count, skip=0):
    """在运行前固定开发题目，不计入用来跑通链路的最短历史。"""
    pilot = select_task(candidates)[0]["case"]
    seed = fingerprint([native["seed"], "shared-persona-memos-development-v1"])
    eligible = {(item[0]["case"], item[0]["index"]): item for item in candidates if item[0]["case"] != pilot}
    if not (1 < count and 0 <= skip and count + skip <= len(eligible)):
        raise ValueError("Pairing sample count exceeds the frozen development pool")
    population = [(key, "persona", item[1].stat().st_size, len(item[2])) for key, item in eligible.items()]
    prior = set(stratified(population, skip, seed)) if skip else set()
    selected = [key for key in stratified(population, count + skip, seed) if key not in prior]
    first = candidate_first_questions(selected, seed)
    tasks = [eligible[key] for key in selected]
    entries = []
    for identity, *_ in tasks:
        advanced_first = (identity["case"], identity["index"]) in first
        order = [configured.CONFIGURED, MEMOS] if advanced_first else [MEMOS, configured.CONFIGURED]
        entries.append({"identity": identity, "execution_order": order})
    return {"formal": False, "arm_order": ARM_ORDER, "seed": seed, "units_sha256": native["units_sha256"],
            "entries": entries, **({"skip": skip} if skip else {}),
            **({"answer_thinking": False} if not native["answer_thinking"] else {}),
            **({"task_inputs": native["task_inputs"]} if "task_inputs" in native else {})}, tasks


def infrastructure_error(document):
    """仅按存储、传输或模型收件识别基础设施异常，答错或模型输出截断不触发熔断。"""
    if document["shared_roles_verified"]:
        return None
    for name in (MEMOS, configured.CONFIGURED):
        arm = document["rows"][0]["arms"][name]
        error = arm.get("error")
        if error in {"QdrantNotReady", "ConnectTimeout", "ReadTimeout", "ConnectError",
                     "APIConnectionError", "APITimeoutError", "InternalServerError", "HTTPStatusError"}:
            return f"{name}:{error}"
        if not error:
            roles = {row["role"] for row in document["auxiliary_audit"][name]}
            for role in ("embedding", "rerank"):
                if role not in roles:
                    return f"{name}:missing_{role}"
    return None


def evaluation_identity(evaluation, transition):
    """兼容续跑只忽略经过迁移核验的评估器提交，SDK 配置和冻结摘要仍逐项比较。"""
    if transition is None:
        return evaluation
    if (evaluation["commit"] not in (transition["original_commit"], transition["evaluator_commit"])
            or evaluation.get("candidate_freeze_sha256") != transition["candidate_freeze_sha256"]):
        raise ValueError("Persona receipt differs from the approved evaluator transition")
    return {**evaluation, "commit": transition["original_commit"]}


def summarize_batch(planned, documents, transition=None):
    """只用两侧收件与判分均已核验的题目计算配对成绩，报告完整分母。"""
    eligible = [doc for doc in documents if doc["shared_roles_verified"]]
    assemblies = {fingerprint([evaluation_identity(doc["protocol"]["evaluation"], transition),
                               doc["candidate_assembly"]]) for doc in eligible}
    if len(assemblies) > 1:
        raise ValueError("Cannot combine different Advanced revisions or assemblies in one score")
    checked = [doc["rows"][0] for doc in eligible]
    summary = paired(checked, MEMOS, configured.CONFIGURED)
    summary.update(planned=planned, attempted=len(documents), invalid=len(documents) - len(checked))
    summary["timings_ms"] = {
        name: {field: timings([row["arms"][name][field] for row in checked])
               for field in ("formation_ms", "recall_ms")}
        for name in (configured.CONFIGURED, MEMOS)
    }
    return summary


def evaluator_transition(repository, original, plan, frozen, receipts):
    """只允许原提交的干净单文件子提交。其他评估适配器和整个 SDK 沿用冻结版本。"""
    git = ["git", "-C", str(repository)]
    runner = "benchmarks/omni_persona_matched_memos.py"
    head, parent = subprocess.check_output([*git, "rev-parse", "HEAD", "HEAD^"], text=True).splitlines()
    if (parent != original or not receipts
            or subprocess.check_output([*git, "status", "--porcelain"])
            or subprocess.check_output([*git, "diff", "--name-only", "-z", parent, head])
            != runner.encode() + b"\0"):
        raise ValueError("Expected a clean direct child of the frozen revision changing only the Persona evaluator")
    return {"original_commit": original, "evaluator_commit": head,
            "runner_sha256": omni.digest(repository / runner),
            "plan_sha256": omni.digest(plan),
            "candidate_freeze_sha256": frozen, "original_receipts": receipts}


async def run_batch(args, native, candidates):
    """按冻结清单逐题写下可信收件和原生评分，已完成回执可独立复算。"""
    directory = args.output.parent
    plan_path = directory / "batch.plan.json"
    policy_file = directory / "speed-policy.toml"
    runtime_file = directory / "batch.runtime.json"
    transition_file = directory / "batch.evaluator-update.json"
    transition = None
    repository = Path(__file__).resolve().parents[1]
    gate = GenerationGate(args.generation_gate) if args.worker_pool else None
    follow_gate = getattr(args, "follow_generation_gate", False)
    if args.verify or args.resume:
        saved = json.loads(plan_path.read_bytes())
        plan, tasks = batch_plan(native, candidates, len(saved["entries"]), saved.get("skip", 0))
        if scheduler := saved.get("scheduler"):
            if scheduler["policy_sha256"] != omni.digest(policy_file):
                raise ValueError("Different frozen Persona scheduling policy")
            plan["scheduler"] = scheduler
        if saved != plan:
            raise ValueError("Different frozen matched Persona development plan")
    else:
        plan, tasks = batch_plan(native, candidates, args.count, args.skip)
    workers = load_workers(args.worker_pool) if args.worker_pool else ()
    if getattr(args, "resume_evaluator_update", False) or transition_file.exists():
        original_runtime = json.loads(runtime_file.read_bytes())
        recorded = json.loads(transition_file.read_bytes()) if transition_file.exists() else None
        if args.verify:
            if recorded is None:
                raise ValueError("Missing recorded Persona evaluator transition")
            freeze_sha = recorded["candidate_freeze_sha256"]
        else:
            if not args.resume or (freeze := configured.active_freeze()) is None:
                raise ValueError("Persona evaluator update requires resume with an explicit frozen candidate")
            freeze_sha, _ = freeze
        receipt_paths = {str(i): directory / "tasks" / f"{i:03d}" / "paired.json"
                         for i in range(1, len(tasks) + 1)}
        original_receipts = recorded["original_receipts"] if recorded else {
            i: omni.digest(path) for i, path in receipt_paths.items() if path.is_file()
        }
        transition = evaluator_transition(repository, original_runtime["commit"], plan_path,
                                          freeze_sha, original_receipts)
        if ((recorded is not None and recorded != transition)
                or not original_receipts.keys() <= receipt_paths.keys()
                or any(not receipt_paths[i].is_file() or omni.digest(receipt_paths[i]) != expected
                       for i, expected in original_receipts.items())):
            raise ValueError("Persona evaluator transition or original receipts differ")
    if not args.verify:
        runtime = {
            "commit": subprocess.check_output(["git", "-C", str(repository), "rev-parse", "HEAD"], text=True).strip(),
            "environment": execution_environment(),
            "endpoint_sha256": sha256(os.environ["MODEL_ENDPOINT"].encode()).hexdigest(),
            "auxiliary_config_sha256": omni.digest(args.auxiliary_config),
        }
        scheduler = {"policy_sha256": omni.digest(args.speed_policy), "slots": len(workers),
                     "generation_gate": gate.identity,
                     **({"follow_generation_gate": True} if follow_gate else {})} if workers else None
        if args.resume:
            recorded_runtime = json.loads(runtime_file.read_bytes())
            if transition is not None:
                runtime["commit"] = transition["original_commit"]
            if recorded_runtime != runtime or plan.get("scheduler") != scheduler:
                raise ValueError("Resume requires the original revision, model services and scheduling contract")
        else:
            if scheduler:
                policy_file.write_bytes(args.speed_policy.read_bytes())
                plan["scheduler"] = scheduler
            write_json(runtime_file, runtime)
            write_json(plan_path, plan)

    documents = {}
    configuration = None

    def publish(*, final=False):
        results = {"summary": summarize_batch(len(tasks), list(documents.values()), transition),
                   "plan_sha256": omni.digest(plan_path)}
        if transition is not None:
            results["evaluator_update_sha256"] = omni.digest(transition_file)
        if not args.verify:
            write_json(args.output, results)
            summary = results["summary"]
            decision = "尚未完成冻结题单，暂不判定。"
            if final and summary["attempted"] == summary["planned"]:
                # 续跑只认每个原回执的执行环境和辅助配置，不能用当前机器替历史回执背书。
                matched = all(persona_environment(doc["protocol"]) for doc in documents.values()
                              if doc["shared_roles_verified"])
                decision = verdict("persona", MEMOS, "准确率", summary["valid"], summary["baseline_correct"],
                                   summary["candidate_correct"], matched=matched)
                print(decision, file=sys.stderr)
            write_batch_report(directory, summary, sorted(documents), decision=decision,
                               answer_thinking=native["answer_thinking"])
        return results

    async def execute(worker, item, *, restoring=False):
        nonlocal configuration
        i, (entry, task) = item
        case = copy(args)
        case.output = directory / "tasks" / f"{i:03d}" / "paired.json"
        if restoring:
            doc = await verify_pair(case, native, task)
        else:
            if args.resume and case.output.parent.exists():
                # 尚未完成的历史此次从空状态重跑，旧日志和产物保留。
                interrupted = directory / "interrupted"
                interrupted.mkdir(mode=0o700, exist_ok=True)
                case.output.parent.rename(interrupted / f"{i:03d}-{uuid4().hex}")
            if worker is not None:
                case.worker, case.worker_audit = worker.url, worker.audit
            doc = await run_pair(case, native, task, advanced_first=entry["execution_order"][0] == configured.CONFIGURED,
                                 gate=gate)
        if doc["protocol"]["execution_order"] != entry["execution_order"]:
            raise ValueError("Different matched Persona execution order")
        protocol = doc["protocol"]
        if protocol["memos"].get("generation_gate") != plan.get("scheduler", {}).get("generation_gate"):
            raise ValueError("Different generation gate for Persona history")
        memos = {key: value for key, value in protocol["memos"].items()
                 if key not in {"audit_file", "auxiliary_audit_file"}}
        # 新装配可能含元组。续跑用已签发 JSON 的表示比较，避免把同一配置误判为漂移。
        evaluation = protocol["evaluation"]
        if transition is not None:
            revision = "original_commit" if str(i) in transition["original_receipts"] else "evaluator_commit"
            expected = transition[revision]
            if evaluation["commit"] != expected:
                raise ValueError("Unexpected Persona evaluator revision for this receipt")
        current = fingerprint((doc["candidate_assembly"], evaluation_identity(evaluation, transition),
                               protocol["auxiliary"], memos))
        if configuration is None:
            configuration = current
        elif configuration != current:
            raise ValueError("Different models or SDK assembly across Persona histories")
        documents[i] = doc
        if not restoring:
            summary = publish()["summary"]
            print(f"Pair receipts {len(documents)}/{len(tasks)}, verified {summary['valid']}", flush=True)
        return doc["shared_roles_verified"], infrastructure_error(doc)

    pending = []
    for item in enumerate(zip(plan["entries"], tasks, strict=True), 1):
        result = directory / "tasks" / f"{item[0]:03d}" / "paired.json"
        if (args.verify or args.resume) and result.is_file():
            await execute(None, item, restoring=True)
        elif not args.verify:
            pending.append(item)
    if args.resume:
        print(f"Reverified {len(documents)}/{len(tasks)} saved pair receipts", flush=True)
        if transition is not None and not transition_file.exists():
            write_json(transition_file, transition)
    if not args.verify:
        publish()
    if workers and pending:
        admission = Admission(policy_file, gate, directory / "scheduling.jsonl", follow_gate=follow_gate)
        await dispatch(workers, pending, gate, admission, execute, follow_gate=follow_gate)
    else:
        previous_error = None
        for item in pending:
            _, reason = await execute(None, item)
            if reason and reason == previous_error:
                raise RuntimeError(f"Paused after repeated infrastructure failure: {reason}")
            previous_error = reason
    actual = publish(final=True)
    if args.verify and json.loads(args.output.read_bytes()) != actual:
        raise ValueError("Saved matched Persona development summary differs")
    return actual["summary"]


def write_batch_report(directory, summary, completed, *, decision, answer_thinking=True):
    """给每轮提供可导航的中文报告，保存分母、失败和实际时延。"""
    valid = summary["valid"]
    text = [
        "# PersonaMem-v2 统一模型开发配对", "", decision, "",
        f"已出回执 {summary['attempted']}/{summary['planned']} 题，共同有效 {valid} 题，无效 {summary['invalid']} 题。",
        f"两侧答题思考{'开启' if answer_thinking else '关闭'}。",
    ]
    if valid:
        a, b = summary["candidate_correct"], summary["baseline_correct"]
        text += [f"Advanced {a}/{valid}，MemOS OSS {b}/{valid}，相差 {(a-b)/valid*100:+.2f} 个百分点。",
                 f"Advanced 独胜 {summary['wins']} 题、独负 {summary['losses']} 题。"]
        for key, name in ((configured.CONFIGURED, "Advanced"), (MEMOS, "MemOS OSS")):
            stats = summary["timings_ms"][key]
            recall = " / ".join(f"{stats['recall_ms'][p] / 1000:.2f}" for p in ("p50", "p95", "p99"))
            text.append(f"{name} 答题前形成 P50 {stats['formation_ms']['p50'] / 1000:.2f} 秒，"
                        f"在线召回 P50/P95/P99 {recall} 秒。")
    text += ["", "[冻结题单与执行顺序](batch.plan.json) · [汇总](paired.json)", ""]
    if (directory / "batch.evaluator-update.json").exists():
        text += ["[已核验的评估器迁移](batch.evaluator-update.json)", ""]
    if (directory / "speed-policy.toml").exists():
        text += ["[分时策略](speed-policy.toml) · [实时调度记录](scheduling.jsonl)", ""]
    text.extend(f"- [第 {i} 题](tasks/{i:03d}/report.md)" for i in completed)
    (directory / "report.md").write_text("\n".join(text) + "\n", encoding="utf-8")


async def run(args):
    batch = (args.resume or args.count > 1
             or (args.verify and (args.output.parent / "batch.plan.json").is_file()))
    published_contexts = False
    answer_thinking = not args.answer_no_thinking
    if args.verify or args.resume or args.reuse_advanced_from:
        source = args.output if args.verify else (args.reuse_advanced_from or args.output)
        path = args.output.parent / "batch.plan.json" if batch else source.with_suffix(".plan.json")
        saved = json.loads(path.read_bytes())
        mode = saved.get("task_inputs")
        if mode not in (None, persona.NATIVE_TASKS):
            raise ValueError("Unknown matched Persona input contract")
        published_contexts = mode is None
        answer_thinking = saved.get("answer_thinking", True)
        if type(answer_thinking) is not bool:
            raise ValueError("Invalid saved answer thinking setting")
    native, candidates = persona.inputs(args.root, published_contexts=published_contexts)
    native["answer_thinking"] = answer_thinking
    if args.prepare_only:
        if batch:
            plan, _ = batch_plan(native, candidates, args.count, args.skip)
        else:
            plan = {"formal": False, "task_inputs": native["task_inputs"], "units_sha256": native["units_sha256"],
                    "answer_thinking": answer_thinking,
                    "selected": select_task(candidates)[0]}
        if args.output.exists():
            raise ValueError("Expected new comparison output")
        write_json(args.output, plan)
        print(json.dumps({"task_inputs": native["task_inputs"], "available": len(candidates), "planned": args.count}))
        return
    if batch:
        if args.verify:
            stats = await run_batch(args, native, candidates)
        else:
            if not args.resume:
                args.output.parent.mkdir(mode=0o700, parents=True, exist_ok=False)
            with (args.output.parent / "batch.lock").open("a+b") as lock:
                try:
                    flock(lock, LOCK_EX | LOCK_NB)
                except BlockingIOError as error:
                    raise ValueError("The Persona batch already has an active writer") from error
                stats = await run_batch(args, native, candidates)
        print(json.dumps(stats, ensure_ascii=False))
        return
    if args.reuse_advanced_from:
        task, = (item for item in candidates if item[0] == saved["selected"])
        if args.verify:
            doc = await verify_pair(args, native, task, reuse_advanced_from=args.reuse_advanced_from)
        else:
            doc = await run_pair(args, native, task, reuse_advanced_from=args.reuse_advanced_from,
                                 advanced_first=saved["execution_order"][0] == configured.CONFIGURED,
                                 gate=GenerationGate(args.generation_gate) if args.generation_gate else None)
    else:
        task = select_task(candidates)
        doc = await (verify_pair(args, native, task) if args.verify else run_pair(args, native, task))
    if args.verify:
        comparison = doc["verified"]
        valid = comparison["valid"] if doc["shared_roles_verified"] else 0
        print(json.dumps({"pairs": valid, "native_pairs": comparison["valid"],
                          "grades": comparison["verified"], "shared_roles_verified": doc["shared_roles_verified"]},
                         ensure_ascii=False))
    elif not doc["shared_roles_verified"]:
        raise ValueError("Incomplete matched model coverage")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    workers = parser.add_mutually_exclusive_group()
    workers.add_argument("--worker-audit", type=Path)
    workers.add_argument("--worker-pool", type=Path)
    parser.add_argument("--generation-gate", type=Path)
    parser.add_argument("--follow-generation-gate", action="store_true",
                        help="Join an existing gate while managing only local worker concurrency")
    parser.add_argument("--speed-policy", type=Path, default=Path(__file__).with_name("speed_policy.toml"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--resume", action="store_true", help="Audit saved pair receipts and run the pending histories")
    mode.add_argument("--prepare-only", action="store_true", help="Validate frozen native inputs and write a task plan")
    parser.add_argument("--resume-evaluator-update", action="store_true",
                        help="Resume frozen SDK with a verified Persona evaluator-only child commit")
    parser.add_argument("--answer-no-thinking", action="store_true", help="Disable thinking for both answer arms")
    parser.add_argument("--count", default=1, type=int)
    parser.add_argument("--skip", default=0, type=int)
    parser.add_argument("--worker", default="http://127.0.0.1:18863")
    parser.add_argument("--auxiliary-config", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--reuse-advanced-from", type=Path, help="Replay only MemOS on a single archived matched task")
    args = parser.parse_args()
    if not 1 <= args.count < persona.COUNT or args.skip < 0 or (args.skip and args.count == 1):
        parser.error("Invalid matched Persona development count")
    if not args.verify and not args.prepare_only and args.worker_audit is None and args.worker_pool is None:
        parser.error("Live pairing requires an audited isolated MemOS worker or worker pool")
    if (args.verify or args.resume) and args.answer_no_thinking:
        parser.error("Use the saved answer thinking setting when verifying or resuming")
    if args.resume and (args.count != 1 or args.skip):
        parser.error("Resume reads the saved count and skip")
    if args.resume_evaluator_update and not args.resume:
        parser.error("Evaluator-only updates require --resume")
    if args.follow_generation_gate and not args.worker_pool:
        parser.error("Following an existing generation gate requires --worker-pool")
    if args.worker_pool and (args.verify or args.generation_gate is None or (not args.resume and args.count < 2)):
        parser.error("Adaptive pairing requires a multi-history run and shared generation gate")
    if args.reuse_advanced_from and (args.count != 1 or args.resume or args.prepare_only or args.answer_no_thinking):
        parser.error("Advanced receipt reuse applies to one original matched task")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
