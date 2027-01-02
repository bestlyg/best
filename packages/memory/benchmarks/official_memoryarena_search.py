"""运行 MemoryArena 原生渐进搜索 Agent、任务环境与答案裁判。"""

from __future__ import annotations

import argparse
import asyncio
from collections import OrderedDict
from contextlib import AsyncExitStack, ExitStack, contextmanager, redirect_stdout, nullcontext
import getpass
from hashlib import sha256
from importlib.metadata import version
import importlib.util
import io
import json
import os
from pathlib import Path

import configured_candidate as configured
import evaluation_tiers as tiers
from auxiliary_models import AuxiliaryModels, open_shared_auxiliary
from product_baseline import (
    EXCERPT_FALLBACK, PRODUCT, WINDOW, WINDOW_ABLATIONS, WINDOW_SELECTORS, development, evaluation,
    fingerprint, frozen_config,
)
import re
from statistics import fmean
import subprocess
import sys
from tempfile import mkdtemp
from traceback import extract_tb
from time import monotonic
from types import SimpleNamespace
from unittest.mock import patch

from best_memory.plugins.retrieval.spans import CoverageSpanSelector
from benchmark_env import execution_environment
from generation_gate import GenerationGate
from generation_transport import Gateway as MemoryGateway
from onnx_embedding import LocalE5
from local_evaluation import write_json
from browsecomp_search_index import BrowseCompSearchIndex, SHARD_PATHS, digest
from memoryarena_backend import ArenaMemory, MEMORY_CONTEXT_OPEN, MEMORY_QUERY_SEPARATOR
from official_memoryarena_math import UPSTREAM, native_memory_client, save, select_shard
from prepare_memoryarena_search_panel import DATASET_SHA, NATIVE_SHA
from ts_candidate import TsBridgeError


TOKENIZER_SHA = "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"
ARMS = ("long_context", "best-memory-hybrid")
BASELINES = {"long_context": ("long_context", "LongContextMemorySystem"), "bm25": ("rag", "RAGMemorySystem")}
SEARCH_ROOT = Path("env/env_systems/web_search_env")
AGENT = SEARCH_ROOT / "search_agent/openai_client.py"
AGENT_TOKENS = 15000
JUDGE_TOKENS = 8000
AGENT_INPUT_BUDGET = 224_000
MODEL_CONTEXT_TOKENS = 262_144
ANSWER_EXTRACTION = "memoryarena-last-output-text-v1"
OMITTED_TOOL_RESULT = '{"status":"omitted_due_to_context_limit"}'
DUPLICATE_FIRST_TOOL_OMISSION = "duplicate-first-v1"
TASK_ITERATIONS = 35
MODEL_RETRIES = 2
QUERY_CHAR_LIMIT = 130000
QUERY_WHITESPACE = str.maketrans("\n\r\t", "   ")
MEMORY_PROFILES = ("full-source", "span-coverage", PRODUCT)
SPAN_COVERAGE = {"max_chunks_per_ref": 3, "span_context_chars": 1024}


def development_population(groups):
    """用完整序列长度分层，评估元数据不进入候选工厂。"""
    return [((group["native_id"], 0), "progressive-search", group["questions"], group["questions"])
            for group in groups]


def load_native(upstream):
    """保留固定版本的 Agent 和裁判代码，跳过本轮不会实例化的原生索引加载器。"""
    search_root = upstream / SEARCH_ROOT
    sys.path[:0] = [str(upstream), str(search_root), str(search_root / "search_agent")]
    from agent import search as orchestration
    from env.env_systems.browsecomp_plus_env import BrowseCompPlusEnvironment

    spec = importlib.util.spec_from_file_location("memoryarena_browsecomp_agent", upstream / AGENT)
    agent = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {
        "searcher.searchers": SimpleNamespace(SearcherType=None),
        "searcher.searchers.openai_searcher": SimpleNamespace(OpenAISearcher=None),
        "transformers": SimpleNamespace(AutoTokenizer=None),
        "rich": SimpleNamespace(print=print),
    }):
        spec.loader.exec_module(agent)
    spec = importlib.util.spec_from_file_location(
        "memoryarena_browsecomp_searcher_base", search_root / "searcher/searchers/base.py"
    )
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    return agent, orchestration, BrowseCompPlusEnvironment, base.BaseSearcher


class ToolTokenizer:
    """让官方工具使用已验证的原版 Qwen 分词资产，无需加载模型权重。"""

    def __init__(self, path):
        from tokenizers import Tokenizer

        if digest(path) != TOKENIZER_SHA:
            raise ValueError("Unexpected official search tokenizer")
        self.tokenizer = Tokenizer.from_file(str(path))

    def encode(self, text, *, add_special_tokens):
        return self.tokenizer.encode(text, add_special_tokens=add_special_tokens).ids

    def decode(self, ids, *, skip_special_tokens):
        return self.tokenizer.decode(ids, skip_special_tokens=skip_special_tokens)


class ContextTokenCounter:
    """Cache exact serialized input counts within a native query."""

    def __init__(self, tokenizer, *, max_entries=256, max_chars=2_000_000):
        if max_entries < 1 or max_chars < 1:
            raise ValueError("Context token count cache bounds must be positive")
        self.tokenizer = tokenizer
        self.max_entries = max_entries
        self.max_chars = max_chars
        self.counts = OrderedDict()
        self.cached_chars = 0

    def clear(self):
        self.counts.clear()
        self.cached_chars = 0

    def __call__(self, text):
        cached = self.counts.pop(text, None)
        if cached is not None:
            self.counts[text] = cached
            return cached

        count = len(self.tokenizer.encode(text, add_special_tokens=False))
        chars = len(text)
        if chars > self.max_chars:
            return count
        while len(self.counts) >= self.max_entries or self.cached_chars + chars > self.max_chars:
            oldest, _ = self.counts.popitem(last=False)
            self.cached_chars -= len(oldest)
        self.counts[text] = count
        self.cached_chars += chars
        return count


class SearchToolIndex:
    """桥接原生同步搜索工具和两臂共享的异步本地索引。"""

    def __init__(self, runtime, index, base):
        self.runtime, self.index, self.base = runtime, index, base

    def search_description(self, k):
        return self.base.search_description(self, k)

    def search(self, query, k, *, allowed_docids):
        if allowed_docids is not None:
            raise ValueError("Progressive search uses the complete public corpus")
        return self.runtime.run(self.index.search(query, k))


def bound_agent_context(messages, tools, tokenizer, *, tool_omission_policy=None, count_tokens=None):
    """给整轮对话分配输入预算，优先保留最近的工具调用及其完整响应。"""
    def size(value):
        encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                             default=lambda item: item.model_dump(exclude_none=True))
        if count_tokens is not None:
            return count_tokens(encoded)
        return len(tokenizer.encode(encoded, add_special_tokens=False))

    # 计入工具定义、调用参数和消息包装。与模型的上下文上限之间另留输出和渲染余量。
    costs = [size(message) + 6 for message in messages]
    initial = total = size(tools) + sum(costs)
    bounded = list(messages)
    omitted = []
    latest = max((i for i, message in enumerate(messages) if message["role"] == "assistant"), default=0)
    candidates = [i for i in range(latest) if messages[i]["role"] == "tool"]
    if total > AGENT_INPUT_BUDGET and tool_omission_policy == DUPLICATE_FIRST_TOOL_OMISSION:
        newer_results = set()
        repeated = set()
        for i in reversed(range(len(messages))):
            message = messages[i]
            content = message.get("content")
            if message["role"] == "tool" and isinstance(content, str):
                result = (message.get("name"), content)
                if i < latest and result in newer_results:
                    repeated.add(i)
                newer_results.add(result)
        candidates.sort(key=lambda i: i not in repeated)
    for i in candidates:
        if total <= AGENT_INPUT_BUDGET:
            break
        replacement = {**messages[i], "content": OMITTED_TOOL_RESULT}
        saved = costs[i] - size(replacement) - 6
        if saved > 0:
            bounded[i] = replacement
            total -= saved
            omitted.append(i)
    if total > AGENT_INPUT_BUDGET:
        raise ValueError("Agent context exceeds input budget after removing previous tool results")
    return bounded, {"input_estimate_before": initial, "input_estimate_after": total,
                     "omitted_tool_indices": sorted(omitted)}


class Gateway:
    """转接网关的 Chat Completions，保持原生工具和裁判消息。"""

    def __init__(self, client, tokenizer, generation_gate=None, *, tool_omission_policy=None):
        self.client = client
        self.tokenizer = tokenizer
        self.count_context_tokens = ContextTokenCounter(tokenizer)
        self.generation_gate = generation_gate
        self.tool_omission_policy = tool_omission_policy
        self.judge_outputs = []
        self.agent_inputs = []
        self.last_rejection = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.agent))
        self.responses = SimpleNamespace(create=self.judge)

    def complete(self, stage, **request):
        """记录被网关拒绝的请求阶段、尺寸和服务端诊断，省略请求正文及凭据。"""
        from openai import APIStatusError

        try:
            with (self.generation_gate.request() if self.generation_gate else nullcontext()):
                return self.client.chat.completions.create(
                    **request, extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                )
        except APIStatusError as error:
            payload = error.body.get("error", error.body) if isinstance(error.body, dict) else {}
            reason = payload.get("message") if isinstance(payload, dict) else payload
            if reason is None and isinstance(error.body, str):
                reason = error.body
            if isinstance(reason, str):
                # 网关可能在诊断中回显受保护的链接或凭据。
                reason = reason.replace(self.client.api_key, "[redacted]")
                reason = re.sub(r"https?://[^\s'\"<>]+|\bBearer\s+\S+|\bsk-[\w-]+", "[redacted]", reason,
                                flags=re.IGNORECASE)
            messages = request["messages"]
            self.last_rejection = {
                "stage": stage, "status": error.status_code, "messages": len(messages),
                "tool_results": sum(message["role"] == "tool" for message in messages),
                "content_utf8_bytes": sum(len((message.get("content") or "").encode()) for message in messages),
                "max_tokens": request["max_tokens"],
                "reason": " ".join(reason.split())[:300] if isinstance(reason, str) else None,
            }
            raise

    def agent(self, *, max_completion_tokens, **request):
        request["messages"], input_record = bound_agent_context(
            request["messages"], request["tools"], self.tokenizer,
            tool_omission_policy=self.tool_omission_policy, count_tokens=self.count_context_tokens,
        )
        response = self.complete("agent", **request, max_tokens=max_completion_tokens)
        if response.model != request["model"] or not response.choices:
            raise ValueError("Unexpected search agent response")
        self.agent_inputs.append({**input_record, "max_output_tokens": max_completion_tokens,
                                  "prompt_tokens": response.usage.prompt_tokens if response.usage else None})
        return response

    def judge(self, *, model, input, max_output_tokens):
        result = self.complete(
            "judge",
            model=model, messages=[{"role": "user", "content": input}], max_tokens=max_output_tokens,
            temperature=0,
        )
        if result.model != model or not result.choices:
            raise ValueError("Unexpected search judge response")
        output = result.choices[0].message.content or ""
        self.judge_outputs.append(output)
        return SimpleNamespace(output_text=output)


@contextmanager
def memory_backend(name, user_id, runtime, embedding, reference, budget, limit, *, baseline=ARMS[0],
                   profile="full-source", transition_fields=None, logical_timestamps=False, deliveries=None,
                   evidence_plugin=None, assembly=None, archive_attempt=None):
    """每组每臂装配独立记忆实例，官方环境只调用 add 和 wrap_user_prompt。"""
    if name == baseline:
        yield reference(user_id=user_id)
        return
    if profile == PRODUCT and transition_fields:
        raise ValueError("Transition filters are research-only")
    spans = profile == "span-coverage"
    backend = ArenaMemory(user_id, embedding, budget, limit, vector_project_matches=spans, token_budget=120000,
                          max_chunks_per_ref=SPAN_COVERAGE["max_chunks_per_ref"] if spans else 1,
                          logical_timestamps=logical_timestamps, product=profile == PRODUCT,
                          deliveries=deliveries, overflow=WINDOW if evidence_plugin == "overflow" else None,
                          evidence_plugin=None if evidence_plugin == "overflow" else evidence_plugin,
                          assembly=assembly, archive_attempt=archive_attempt)
    if transition_fields:
        from best_memory.plugins.retrieval.transitions import TransitionFields, TransitionOverlapFilter

        backend.engine.recall_strategy.delivery_filters = (
            TransitionOverlapFilter(TransitionFields(**transition_fields), backend.engine.store),
        )
    if spans:
        backend.engine.recall_strategy.span_selector = CoverageSpanSelector()
        backend.engine.recall_strategy.span_context_chars = SPAN_COVERAGE["span_context_chars"]

    def wrap(question):
        return runtime.run(backend.wrap_user_prompt(
            question, context_budget=memory_context_budget(question) if spans else None,
        ))

    runtime.run(backend.start())
    try:
        yield SimpleNamespace(recall_ms=backend.timings, add=lambda chunk: runtime.run(backend.add(chunk)),
                              add_many=lambda chunks: runtime.run(backend.add_many(chunks)),
                              wrap_user_prompt=wrap, assembly=backend.configured_assembly,
                              pending_formation=lambda: backend.formation_calls,
                              archive_directory=backend.archive_directory)
    finally:
        runtime.run(backend.close())


def memory_context_budget(query):
    """预留完整的当前问题和包装标记，返回传输可用的正文字符数。"""
    budget = QUERY_CHAR_LIMIT - len(MEMORY_CONTEXT_OPEN) - len(MEMORY_QUERY_SEPARATOR) - len(query)
    if budget < 1:
        raise ValueError("Progressive-search question exceeds the transport limit")
    return budget


def normalize_query(wrapped, query):
    """沿用原生的传输限制与换行归一化，只裁剪记忆正文并完整保留当前问题。"""
    suffix = MEMORY_QUERY_SEPARATOR + query
    if not wrapped.startswith(MEMORY_CONTEXT_OPEN) or not wrapped.endswith(suffix):
        raise ValueError("Unexpected progressive-search memory prompt format")
    context = wrapped[len(MEMORY_CONTEXT_OPEN):-len(suffix)]
    normalized = MEMORY_CONTEXT_OPEN + context[:memory_context_budget(query)] + suffix
    return normalized.translate(QUERY_WHITESPACE).strip()


class SearchAnswerTooLong(ValueError):
    """原生答案本身已无法交给同一个裁判，保留原始步骤的证据，不提交空答案。"""

    def __init__(self, index, tokens, raw_log):
        super().__init__("Native search answer exceeds the judge context window")
        self.evidence = {"step": index, "answer_tokens": tokens, "raw_log": str(raw_log), "sha256": digest(raw_log)}


def search_arm_failure(error):
    origin = extract_tb(error.__traceback__)[-1]
    error_type = "RuntimeError" if isinstance(error, TsBridgeError) else type(error).__name__
    result = {"error": error_type, "location": f"{Path(origin.filename).name}:{origin.lineno}"}
    if isinstance(error, TsBridgeError):
        result["bridge_failure"] = error.details
    if isinstance(error, SearchAnswerTooLong):
        result["oversize_answer"] = error.evidence
    if (status := getattr(error, "status_code", None)) is not None:
        result["http_status"] = status
    return result


def native_search_answer(result):
    """与固定版 agent/search.py 一致。工具调用之后仍能读到上一条文本，无文本时使用完整结果。"""
    for block in reversed(result["result"]):
        if block["type"] == "output_text":
            return block["output"]
    return str(result)


def evaluate_arm(native, gateway, handler, memory, root, group, sequence, truth, model, panels):
    """按官方顺序运行子题和最终题，再用同一原生裁判判分。"""
    agent, orchestration, environment, _ = native
    steps = []
    gateway.judge_outputs.clear()

    def run_query(query, memory_client, output_dir, model, max_iterations=30, **_unused):
        wrapped = memory_client.wrap_user_prompt(query)
        normalized = normalize_query(wrapped, query)
        request = agent.build_request(query=normalized, model=model, max_tokens=AGENT_TOKENS,
                                      tool_handler=handler, query_template="QUERY_TEMPLATE_NO_GET_DOCUMENT",
                                      temperature=0)
        gateway.agent_inputs.clear()
        gateway.count_context_tokens.clear()
        response, trace, usage, tools = agent.run_conversation_with_tools(
            gateway, request, handler, max_iterations
        )
        agent._persist_response(output_dir, request, response, trace, usage, tools, query_id=group["native_id"])
        (raw_log,) = Path(output_dir).glob("run_*.json")
        result = json.loads(raw_log.read_text())
        answer = native_search_answer(result)
        # 每个子题也要交给裁判。整份日志可能达到数百万 token，在写入后续历史前识别必然超限的组。
        tokens = len(gateway.tokenizer.encode(answer, add_special_tokens=False))
        if tokens + JUDGE_TOKENS > MODEL_CONTEXT_TOKENS:
            error = SearchAnswerTooLong(len(steps) + 1, tokens, raw_log)
            if gateway.tool_omission_policy:
                error.evidence["transport_inputs"] = list(gateway.agent_inputs)
            raise error
        steps.append({"answer": answer, "raw_log": str(raw_log), "sha256": digest(raw_log),
                      "transport_inputs": list(gateway.agent_inputs)})
        return {"answer": answer, "trace": result["result"], "tool_call_counts": result["tool_call_counts"],
                "retrieved_docids": result["retrieved_docids"], "full_result": result,
                "memory_context": wrapped.replace(query, "").strip(), "query_with_memory": wrapped}

    before_final = sequence["correct_answers"]
    task = environment({
        "query_id": group["native_id"], "subqueries": sequence["subqueries"], "correct_answers": [],
        "original_query": truth["query"], "output_dir": root, "memory_client": memory, "max_iterations": TASK_ITERATIONS,
        "ground_truth_path": panels / "browsecomp_plus_decrypted.jsonl", "agent_model": model, "judge_model": model,
    })
    with patch.object(orchestration, "run_query_with_agent_and_memory", run_query), patch("openai.OpenAI", return_value=gateway):
        result = task.run_full()
    if len(steps) != group["questions"]:
        raise ValueError("Native progressive-search sequence did not complete")
    final_text, = gateway.judge_outputs
    checks = [environment.evaluate_answer_with_judge(
        gateway, gold["subquery"], step["answer"], gold["correct_answer"], model, JUDGE_TOKENS
    ) for step, gold in zip(steps[:-1], before_final, strict=True)]
    checks.append(result["judgement"])
    judge_texts = [*gateway.judge_outputs[1:], final_text]
    for step, judgment, text in zip(steps, checks, judge_texts, strict=True):
        step.update(judgment=judgment, judge_text=text)
    if not all(map(scored_judgment, checks)):
        return {"error": "InvalidOfficialJudgment", "steps": steps}
    return {"correct": checks[-1]["correct"], "progress": fmean(check["correct"] for check in checks), "steps": steps}


def scored_judgment(check):
    """官方解析器显式报错时，即使有默认布尔值也不能计分。"""
    return not check["parse_error"] and type(check["correct"]) is bool


def verify_answer_protocol(protocol):
    """冻结轮次只能按原采集版本回放，禁止把旧空答实验登记成原生取值。"""
    if (protocol.get("answer_extraction") != ANSWER_EXTRACTION
            or protocol["model_context_tokens"] != MODEL_CONTEXT_TOKENS
            or protocol["judge_tokens"] != JUDGE_TOKENS or protocol["tokenizer_sha256"] != TOKENIZER_SHA
            or ("tool_omission_policy" in protocol
                and protocol["tool_omission_policy"] != DUPLICATE_FIRST_TOOL_OMISSION)):
        raise ValueError("Different native search answer or judge budget protocol")


def verified_steps(arm, questions):
    """请求中断时没有完整结果。裁判解析失败仍须交付整条轨迹和实际缺判分的步骤。"""
    failed = "error" in arm
    oversize = arm.get("error") == "SearchAnswerTooLong"
    if oversize != ("oversize_answer" in arm):
        raise ValueError("Expected evidence for an oversized search answer")
    if failed and {"correct", "progress", "score"}.intersection(arm):
        raise ValueError("Failed search arm cannot have a grade")
    if failed and arm["error"] != "InvalidOfficialJudgment":
        if "steps" in arm:
            raise ValueError("Unexpected steps for an interrupted search arm")
        return ()
    steps = arm.get("steps", ())
    if len(steps) != questions or (not failed and type(arm.get("correct")) is not bool):
        raise ValueError("Incomplete progressive-search chain")
    missing_grade = any(not scored_judgment(step["judgment"]) for step in steps)
    if failed != missing_grade:
        raise ValueError("Search outcome differs from the recorded judgments")
    return steps


def summarize(rows, arms=ARMS):
    """只对完整有效的同题双臂按原生公式汇总最终成功率和进度。"""
    valid = [row for row in rows if all(type(row["arms"].get(name, {}).get("correct")) is bool for name in arms)]
    metrics = {
        name: {"sr": fmean(row["arms"][name]["correct"] for row in valid),
               "ps": fmean(row["arms"][name]["progress"] for row in valid)}
        for name in arms
    } if valid else {}
    return len(valid), metrics


def restore_search_request(messages, previous_calls):
    """Recover the tool objects that native JSON logs serialize with default=str."""
    from openai.types.chat import ChatCompletion

    assistant_messages = [message for message in messages if message["role"] == "assistant"]
    if not any(isinstance(tool, str) for message in assistant_messages for tool in message.get("tool_calls") or ()):
        return messages
    restored = dict()
    for message, call in zip(assistant_messages, previous_calls, strict=True):
        response = ChatCompletion.model_validate(call["raw_response"]).choices[0].message
        if (message["content"] != (response.content or "")
                or message.get("tool_calls") != [str(tool) for tool in response.tool_calls or ()]):
            raise ValueError("Archived Search request differs from its preceding native response")
        restored[id(message)] = {**message, "tool_calls": response.tool_calls}
    return [restored.get(id(message), message) for message in messages]


def verify_search_transport(calls, measurements, budget, *, tokenizer=None, tool_omission_policy=None):
    """复核每次 Agent 请求的裁剪位置和网关报告的实际输入量。"""
    for index, (call, measured) in enumerate(zip(calls, measurements, strict=True)):
        request = call["raw_request"]
        messages = request["messages"]
        latest = max((i for i, message in enumerate(messages) if message["role"] == "assistant"), default=-1)
        omitted = measured["omitted_tool_indices"]
        before = measured["input_estimate_before"]
        after = measured["input_estimate_after"]
        if (omitted != sorted(set(omitted))
                or any(not 0 <= i < latest or messages[i]["role"] != "tool" for i in omitted)
                or not 0 < after <= min(before, budget)
                or bool(omitted) != (before > budget)
                or measured["max_output_tokens"] != request["max_completion_tokens"]
                or measured["prompt_tokens"] != (call["raw_response"].get("usage") or {}).get("prompt_tokens")):
            raise ValueError("Progressive-search transport evidence differs from native calls")
        if tool_omission_policy is not None:
            if tokenizer is None or tool_omission_policy != DUPLICATE_FIRST_TOOL_OMISSION:
                raise ValueError("Expected tokenizer and registered Search tool omission policy")
            messages = restore_search_request(messages, calls[:index])
            _, expected = bound_agent_context(messages, request["tools"], tokenizer,
                                               tool_omission_policy=tool_omission_policy)
            if any(measured[key] != value for key, value in expected.items()):
                raise ValueError("Progressive-search tool omission differs from deterministic replay")


def verify_search_arm(case, name, arm, questions, native_root, parse_judge_response, *, input_budget=None,
                      inspect_step=None, read_answer=native_search_answer, tokenizer=None, tool_omission_policy=None):
    """从原生轨迹和裁判文本核验已保存的一臂，供续跑和正式合并共用。"""
    steps = verified_steps(arm, questions)
    if not steps and "oversize_answer" not in arm:
        return
    attempt = Path(arm["native_logs"]).resolve()
    if (len({step["raw_log"] for step in steps}) != len(steps)
            or not attempt.is_relative_to(native_root / case / name)):
        raise ValueError("Incomplete progressive-search arm")
    group = attempt / f"query_{case}"

    def read_step(index, step):
        # 同组子题共用 query_id。仅检查文件摘要无法识别错序，需按原生目录定位每一步。
        raw = Path(step["raw_log"]).resolve()
        expected = group / "final_query" if index == questions else group / "subqueries" / f"subquery_{index}"
        if raw.parent != expected or digest(raw) != step["sha256"]:
            raise ValueError("Progressive-search native log fingerprint differs")
        native = json.loads(raw.read_text())
        if (native["query_id"] != case or Path(native["metadata"]["output_dir"]).resolve() != expected
                or not native["api_calls"]):
            raise ValueError("Progressive-search native step differs")
        return native

    if "oversize_answer" in arm:
        evidence = arm["oversize_answer"]
        index = evidence["step"]
        if tokenizer is None or type(index) is not int or not 1 <= index <= questions:
            raise ValueError("Expected tokenizer and recorded step for oversized search answer")
        native = read_step(index, evidence)
        answer = read_answer(native)
        tokens = len(tokenizer.encode(answer, add_special_tokens=False))
        if tokens != evidence["answer_tokens"] or tokens + JUDGE_TOKENS <= MODEL_CONTEXT_TOKENS:
            raise ValueError("Cannot reproduce oversized search answer")
        if tool_omission_policy is not None and input_budget is not None:
            verify_search_transport(native["api_calls"], evidence["transport_inputs"], input_budget,
                                    tokenizer=tokenizer, tool_omission_policy=tool_omission_policy)
        return
    scores = []
    for index, step in enumerate(steps, 1):
        native = read_step(index, step)
        answer = read_answer(native)
        if answer != step["answer"]:
            raise ValueError("Progressive-search answer differs from native response")
        if input_budget is not None:
            verify_search_transport(native["api_calls"], step["transport_inputs"], input_budget,
                                    tokenizer=tokenizer, tool_omission_policy=tool_omission_policy)
        judgment = parse_judge_response(step["judge_text"])
        if judgment != step["judgment"] or judgment["correct"] is not step["judgment"]["correct"]:
            raise ValueError("Progressive-search native judgment differs")
        scores.append(judgment["correct"])
        if inspect_step is not None:
            inspect_step(index, native, answer)
    if "error" not in arm and (arm["correct"] is not scores[-1] or arm["progress"] != fmean(scores)):
        raise ValueError("Progressive-search arm score differs")


def verify_search_auxiliary(manifest, document):
    """Check shared-memory service receipts independently of the public search tool."""
    protocol = document["protocol"]
    if "auxiliary_manifest" not in protocol:
        return
    baseline, candidate = protocol["arms"]
    raw = manifest.read_bytes()
    if not (sha256(raw).hexdigest() == protocol["evaluation"]["config"]["host_embedding_sha256"]
            == protocol["auxiliary_manifest"]):
        raise ValueError("Search candidate and runner use different auxiliary manifests")
    spec = AuxiliaryModels(**json.loads(raw)["configuration"])
    for row in document["rows"]:
        arms = row["arms"]
        if "auxiliary_audit" in arms.get(baseline, {}):
            raise ValueError("Native Search control cannot claim candidate auxiliary receipts")
        if candidate not in arms:
            continue
        arm = arms[candidate]
        roles = spec.verified_roles(arm["auxiliary_audit"])
        if type(arm.get("correct")) is bool and len(arm["steps"]) > 1 and "embedding" not in roles:
            raise ValueError("Search candidate is missing shared memory embedding receipts")


def complete_search_group(row, order, run_arm, checkpoint):
    """逐臂提交，继续运行时保留已验证的判分和历史无效尝试。"""
    for name in order:
        previous = row["arms"].get(name)
        if previous is not None and type(previous.get("correct")) is bool:
            continue
        result = run_arm(name)
        if previous is not None:
            row.setdefault("previous_attempts", {}).setdefault(name, []).append(previous)
        row["arms"][name] = result
        checkpoint()


def run(args, selected, protocol):
    """按原协议继续缺失或无效的评估臂，保留已核验的完整序列。"""
    from openai import AsyncOpenAI, OpenAI

    native = load_native(args.upstream)
    from evaluate_with_openai import parse_judge_response

    agent, orchestration, environment, base = native
    truth = environment.load_ground_truth(args.panels / "browsecomp_plus_decrypted.jsonl")
    arms = tuple(protocol["arms"])
    baseline = arms[0] if arms[0] in BASELINES else None
    selection = configured.request(args)
    candidate_plugin = args.candidate_evidence_plugin or args.evidence_plugin
    reference = None
    if baseline is not None:
        module, factory = BASELINES[baseline]
        reference = native_memory_client(args.upstream, module, factory, **protocol["baseline_options"])
    index = BrowseCompSearchIndex(args.assets, args.index, args.embedding)
    shared_manifest = args.embedding_dir / "manifest.json" if args.shared_auxiliary else None
    if shared_manifest is not None:
        embedding = None
    else:
        embedding = (LocalE5(args.embedding, cache_queries=False)
                     if args.memory_profile in (PRODUCT, configured.CONFIGURED) else index.encoder)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    native_root = Path(protocol["raw_logs"]).resolve()
    tokenizer = ToolTokenizer(args.tokenizer)
    rows = {}
    assembly = None
    if args.output.exists():
        receipt = json.loads(args.output.read_text())
        if fingerprint(receipt["protocol"]) != fingerprint(protocol):
            raise ValueError("Cannot resume a different progressive-search protocol")
        rows = {line["case"]: line for line in receipt["rows"]}
        assembly = receipt.get("candidate_assembly")
        verify_search_auxiliary(shared_manifest, receipt)
        if len(rows) != len(receipt["rows"]) or list(rows) != protocol["groups"][:len(rows)]:
            raise ValueError("Invalid progressive-search receipt identities")
        for position, row in enumerate(rows.values()):
            names = set(row["arms"])
            if not names or names - set(arms) or (position < len(rows) - 1 and names != set(arms)):
                raise ValueError("Invalid progressive-search checkpoint arms")
            for name, arm in row["arms"].items():
                verify_search_arm(row["case"], name, arm, selected[position]["questions"], native_root,
                                  parse_judge_response, input_budget=protocol["agent_input_budget"], tokenizer=tokenizer,
                                  tool_omission_policy=protocol.get("tool_omission_policy"))

    def checkpoint(**state):
        receipt = {"protocol": protocol, "rows": list(rows.values()), **state}
        if assembly is not None:
            receipt["candidate_assembly"] = assembly
        save(args.output, receipt)

    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model API key: ")
    gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    if gate:
        gate.metrics = args.output.with_suffix(".generation.jsonl")
    with (asyncio.Runner() as runtime,
          OpenAI(base_url=args.base_url, api_key=key, timeout=180, max_retries=MODEL_RETRIES) as client,
          ExitStack() as cleanup):
        if shared_manifest is not None:
            auxiliary = AsyncExitStack()
            cleanup.callback(lambda: runtime.run(auxiliary.aclose()))
            embedding = runtime.run(auxiliary.enter_async_context(open_shared_auxiliary(shared_manifest)))
        host = None
        if selection:
            model_client = AsyncOpenAI(base_url=args.base_url, api_key=key, timeout=180, max_retries=0)
            cleanup.callback(lambda: runtime.run(model_client.close()))
            host = args, selection, MemoryGateway(model_client, args.model, gate) if gate else model_client
        gateway = Gateway(client, tokenizer, gate, tool_omission_policy=protocol.get("tool_omission_policy"))
        handler = agent.SearchToolHandler(SearchToolIndex(runtime, index, base), k=10, include_get_document=False)
        handler.snippet_max_tokens, handler.tokenizer = 512, tokenizer
        for group in selected:
            case = group["native_id"]
            prior = rows.get(case)
            if prior and all(type(prior["arms"].get(name, {}).get("correct")) is bool for name in arms):
                continue
            with redirect_stdout(io.StringIO()):
                sequence = orchestration.load_correct_answers(case, args.panels)
            if sequence["original_query"] != truth[case]["query"]:
                raise ValueError("Frozen progressive-search final query differs")
            row = rows.setdefault(case, {"case": case, "index": 0, "arms": {}})
            reverse = sha256(f"{protocol['panel']}:{case}".encode()).digest()[0] & 1

            def run_arm(name):
                nonlocal assembly
                gateway.last_rejection = None
                if shared_manifest is not None and name != baseline:
                    embedding.audit.clear()
                if host and gate:
                    host[2].audit.clear()
                root = native_root / case / name
                root.mkdir(parents=True, exist_ok=True)
                attempt = Path(mkdtemp(prefix="run-", dir=root))
                started = monotonic()
                deliveries = [] if (candidate_plugin or selection) and name != baseline else None
                memory = None
                try:
                    with memory_backend(name, case, runtime, embedding, reference, args.budget, args.limit,
                                        baseline=baseline,
                                        profile=args.memory_profile, deliveries=deliveries,
                                        evidence_plugin=candidate_plugin if name == arms[1] else args.compare_from,
                                        assembly=host if name != baseline else None, archive_attempt=attempt.name) as memory:
                        with redirect_stdout(io.StringIO()):
                            result = evaluate_arm(native, gateway, handler, memory, attempt, group,
                                                  sequence, truth[case], args.model, args.panels)
                        if name != baseline:
                            result["recall_ms"] = memory.recall_ms
                except Exception as error:
                    result = search_arm_failure(error)
                    if gateway.last_rejection is not None:
                        result["gateway_rejection"] = gateway.last_rejection
                if shared_manifest is not None and name != baseline:
                    result["auxiliary_audit"] = list(embedding.audit)
                if candidate_plugin:
                    result["elapsed_seconds"] = monotonic() - started
                if deliveries is not None:
                    result["deliveries"] = deliveries
                if selection and name != baseline:
                    if memory is not None:
                        actual = memory.assembly
                        if assembly is not None and fingerprint(assembly) != fingerprint(actual):
                            raise ValueError("Configured search assembly changed across histories or retries")
                        assembly = actual
                        if memory.archive_directory:
                            directory = memory.archive_directory
                            write_json(directory / "trajectory.json", {
                                "case": case, "arm": name, "receipt": os.path.relpath(args.output, directory),
                                "native_logs": os.path.relpath(attempt, directory),
                                "steps": [{"index": index, "path": os.path.relpath(step["raw_log"], directory),
                                           "sha256": step["sha256"], "judgment": step["judgment"]}
                                          for index, step in enumerate(result.get("steps", ()), 1)],
                                "error": result.get("error"),
                            })
                    row["formation_calls"] = (sum(d["formation_calls"] for d in deliveries)
                                              + (memory.pending_formation() if memory else 0))
                    row["recall_calls"] = sum(d["recall_calls"] for d in deliveries)
                return {**result, "native_logs": str(attempt)}

            complete_search_group(row, arms[::-1] if reverse else arms, run_arm, checkpoint)
            index.encoder.cache.clear()
            print(len(rows), "/", len(selected), case, {arm: result.get("correct", result.get("error"))
                  for arm, result in row["arms"].items()}, flush=True)
    if candidate_plugin or selection:
        for group in selected:
            case = group["native_id"]
            for name in arms:
                arm = rows[case]["arms"][name]
                verify_search_arm(case, name, arm, group["questions"], native_root, parse_judge_response,
                                  input_budget=protocol["agent_input_budget"], tokenizer=tokenizer,
                                  tool_omission_policy=protocol.get("tool_omission_policy"))
                if (name != baseline and "correct" in arm
                        and [d["history_size"] for d in arm["deliveries"]] != list(range(group["questions"]))):
                    raise ValueError("Incomplete SDK search history")
    verify_search_auxiliary(shared_manifest, {"protocol": protocol, "rows": rows.values()})
    valid, metrics = summarize(rows.values(), arms)
    checkpoint(jointly_valid=valid, official_metrics=metrics)
    print(json.dumps({"jointly_valid": valid, "official_metrics": metrics}))
    if (args.evidence_plugin and not valid) or (args.shard_count == 1 and not args.screen
                                              and valid < (1 if args.smoke else 100)):
        raise RuntimeError("Insufficient jointly valid progressive-search groups")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("upstream", "panels", "assets", "index", "embedding", "tokenizer", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--generation-gate", type=Path, help="Use the shared model request limit")
    parser.add_argument("--duplicate-first-tool-omission", action="store_true",
                        help="Omit identical older tool results first on context overflow in a configured development run")
    parser.add_argument("--shared-auxiliary", action="store_true",
                        help="Use the frozen auxiliary manifest for candidate memory")
    parser.add_argument("--baseline", choices=BASELINES, default=ARMS[0])
    parser.add_argument("--memory-profile", choices=(*MEMORY_PROFILES, configured.CONFIGURED), default=MEMORY_PROFILES[0])
    parser.add_argument("--split", default="dev", choices=("dev", "holdout"))
    parser.add_argument("--smoke", action="store_true")
    windows = parser.add_mutually_exclusive_group()
    windows.add_argument("--evidence-plugin", choices=("overflow", *WINDOW_SELECTORS, EXCERPT_FALLBACK),
                         help="Compare both SDK variants on one complete development group without a third arm")
    windows.add_argument("--candidate-evidence-plugin", choices=WINDOW_SELECTORS,
                         help="Compare the registered SDK window policy against native BM25 on development groups")
    parser.add_argument("--compare-from", choices=WINDOW_SELECTORS,
                        help="Use the earlier SDK window policy in a registered development ablation")
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--budget", default=2000000, type=int)
    parser.add_argument("--limit", default=160, type=int)
    tiers.arguments(parser)
    configured.arguments(parser)
    args = parser.parse_args()
    args.embedding_dir = args.output.parent / "auxiliary" if args.shared_auxiliary else args.embedding
    selection = configured.request(args)
    if bool(selection) != (args.memory_profile == configured.CONFIGURED) or bool(args.screen) != bool(selection):
        parser.error("Configured search requires an explicit development tier and candidate assembly")
    if selection and (args.evidence_plugin or args.candidate_evidence_plugin or args.compare_from
                      or args.reuse_control or args.session_order):
        parser.error("Configured search requires a fresh native comparison")
    if args.shared_auxiliary and (args.split != "dev" or not selection or not args.local_archive
                                  or not args.generation_gate):
        parser.error("Shared Search memory models require an archived configured development run and generation gate")
    if args.duplicate_first_tool_omission and (args.split != "dev" or not selection or not args.generation_gate):
        parser.error("Duplicate-first tool omission requires a fresh configured Search development comparison")
    if args.compare_from and (args.compare_from, args.evidence_plugin) not in WINDOW_ABLATIONS:
        parser.error("Expected a registered window ablation")
    if args.candidate_evidence_plugin and (args.split, args.memory_profile, args.baseline) != ("dev", PRODUCT, "bm25"):
        parser.error("Native window comparisons require the recommended profile, BM25 and the development split")
    if args.budget < 1 or args.limit < 1 or (args.smoke and args.split != "dev"):
        parser.error("Positive memory budgets and a development-only smoke are required")
    args.upstream = args.upstream.resolve()
    args.panels = args.panels.resolve()
    if args.generation_gate and not (args.generation_gate / "limit").is_file():
        parser.error("Progressive Search requires an initialized generation gate")
    if subprocess.check_output(["git", "-C", str(args.upstream), "rev-parse", "HEAD"], text=True).strip() != UPSTREAM:
        raise ValueError("Unexpected official MemoryArena commit")
    if subprocess.check_output(["git", "-C", str(args.upstream), "diff", "HEAD", "--name-only"], text=True).strip():
        raise ValueError("Official MemoryArena source changed")
    panels = json.loads((args.panels / "panel.json").read_text())
    if (panels["dataset_sha256"] != DATASET_SHA or panels["native_sha256"] != NATIVE_SHA
            or digest(args.panels / "browsecomp_all_jsons.jsonl") != NATIVE_SHA):
        raise ValueError("Unexpected progressive-search panel or sequences")
    selected = select_shard(panels["panels"], args.split, args.smoke, args.shard_count, args.shard_index)
    if selection:
        units = set(tiers.sample(args, "search", development_population(selected)))
        selected = [group for group in selected if (group["native_id"], 0) in units]
    if args.evidence_plugin and (args.split != "dev" or args.memory_profile != PRODUCT or len(selected) != 1):
        parser.error("SDK pairing requires one complete recommended development group")
    protocol = {
        "evaluation": (configured.evaluation(args, selection) if selection
                       else evaluation(args.memory_profile, args.model, args.embedding, args.budget, args.limit)),
        "upstream": UPSTREAM, "engine_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "runner_sha256": digest(Path(__file__)), "panel": digest(args.panels / "panel.json"), "dataset": DATASET_SHA,
        "ground_truth_sha256": digest(args.panels / "browsecomp_plus_decrypted.jsonl"),
        "indexes": {Path(name).stem: digest(args.index / Path(name).stem / "manifest.json") for name in SHARD_PATHS},
        "tokenizer_sha256": digest(args.tokenizer), "model": args.model, "endpoint": args.base_url,
        "environment": execution_environment(), "groups": [group["native_id"] for group in selected],
        "shard_count": args.shard_count, "shard_index": args.shard_index,
        "raw_logs": str(args.output.resolve().with_name(f"{args.output.stem}-native-logs")),
        "agent_tokens": AGENT_TOKENS, "judge_tokens": JUDGE_TOKENS, "temperature": 0,
        "answer_extraction": ANSWER_EXTRACTION, "model_context_tokens": MODEL_CONTEXT_TOKENS,
        "max_subquery_iterations": TASK_ITERATIONS, "max_final_iterations": 30, "top_k": 10, "snippet_tokens": 512,
        "candidate_budget": args.budget, "candidate_limit": args.limit, "token_budget": 120000,
        "candidate_memory_profile": args.memory_profile,
        "candidate_span_coverage": SPAN_COVERAGE if args.memory_profile == "span-coverage" else None,
        "split": args.split, "smoke": args.smoke, "reasoning": False, "judge_transport": "chat-completions",
        "model_retries": MODEL_RETRIES, "query_char_limit": QUERY_CHAR_LIMIT,
        "agent_input_budget": AGENT_INPUT_BUDGET, "omitted_tool_result": OMITTED_TOOL_RESULT,
    }
    if args.generation_gate:
        protocol["generation_gate"] = GenerationGate(args.generation_gate).identity
    if args.shared_auxiliary:
        protocol["auxiliary_manifest"] = digest(args.embedding_dir / "manifest.json")
    if args.duplicate_first_tool_omission:
        protocol["tool_omission_policy"] = DUPLICATE_FIRST_TOOL_OMISSION
    if args.evidence_plugin:
        # 两侧从同一份产品契约独立派生。只允许登记过的单因素窗口对照。
        contract = development(protocol["evaluation"], session_order=False, evidence_plugin=args.compare_from)
        if args.evidence_plugin == "overflow":
            config = dict(contract["config"], profile="experimental/overflow", sdk=frozen_config(overflow=WINDOW))
            experiment = dict(contract, config=config, config_sha256=fingerprint(config))
        else:
            experiment = development(protocol["evaluation"], session_order=False, evidence_plugin=args.evidence_plugin)
        protocol.update(evaluation=contract, arms=[args.compare_from or PRODUCT, args.evidence_plugin],
                        formal=False, experiment=experiment)
    else:
        baseline_module, _ = BASELINES[args.baseline]
        dependencies = ("tiktoken", "rank-bm25") if args.baseline == "bm25" else ("tiktoken",)
        protocol.update(arms=[args.baseline, ARMS[1]],
                        baseline_options={"retrieval_method": "bm25"} if args.baseline == "bm25" else {},
                        baseline_source_sha256=digest(args.upstream / "memory/memory_systems" / f"{baseline_module}.py"),
                        baseline_dependencies={name: version(name) for name in dependencies})
        if args.candidate_evidence_plugin:
            contract = development(protocol["evaluation"], session_order=False, evidence_plugin=args.candidate_evidence_plugin)
            protocol.update(evaluation=contract, candidate_evidence_plugin=args.candidate_evidence_plugin, formal=False)
    if selection:
        tiers.bind(args, protocol, args.baseline)
    run(args, selected, protocol)


if __name__ == "__main__":
    main()
