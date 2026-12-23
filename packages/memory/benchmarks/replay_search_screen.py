"""在原检出重建一次 Search 开发配对的实际 SDK 注入、原生传输与判分。"""

import argparse
import asyncio
from contextlib import redirect_stdout
from importlib.metadata import version
import io
import json
from pathlib import Path
import subprocess

from audit_arena_delivery import search_body
from development_passages import PassageCache
from memoryarena_backend import MEMORY_CONTEXT_OPEN, MEMORY_QUERY_SEPARATOR
import official_memoryarena_search as runner
from onnx_embedding import LocalE5
from product_baseline import (
    BUDGET, EXCERPT_FALLBACK, LIMIT, MODEL, PRODUCT, WINDOW_ABLATIONS, WINDOW_SELECTORS, development,
    evaluation, fingerprint,
)
from product_report import timings
from smoke import digest


def replay(root, path):
    """两臂独立消费已发生的上一步。失败的残缺轨迹既不能补写，也不能冒充已核验的交付。"""
    raw = path.read_bytes()
    doc = json.loads(raw)
    p = doc["protocol"]
    upstream = root / "upstream/MemoryArena"
    panels = root / "receipts/memoryarena-search-panels-v1"
    sequences = panels / "browsecomp_all_jsons.jsonl"
    panel = panels / "panel.json"
    assets = root / "assets/memoryarena-browsecomp-b27b02bc"
    models = root / "models/multilingual-e5-small"
    protocol = evaluation(PRODUCT, MODEL, models, BUDGET, LIMIT)
    runner.verify_answer_protocol(p)
    base, candidate = p["arms"]
    native_control = "candidate_evidence_plugin" in p
    plugin = p["candidate_evidence_plugin"] if native_control else candidate
    groups = runner.select_shard(json.loads(panel.read_bytes())["panels"], "dev", p["smoke"],
                                 p["shard_count"], p["shard_index"])
    cases = [group["native_id"] for group in groups]
    git = ["git", "-C", str(upstream)]
    logs = path.resolve().with_name(f"{path.stem}-native-logs")
    policies = tuple(WINDOW_SELECTORS) if native_control else (*WINDOW_SELECTORS, EXCERPT_FALLBACK)
    if (p["formal"] or p["split"] != "dev" or plugin not in policies
            or p["groups"] != cases or [row["case"] for row in doc["rows"]] != cases
            or any(row["index"] != 0 or set(row["arms"]) != {base, candidate} for row in doc["rows"])
            or Path(p["raw_logs"]) != logs or p["panel"] != digest(panel)):
        raise ValueError("Unexpected Search development pair")
    baseline = None
    reference = None
    experiment = development(protocol, session_order=False, evidence_plugin=plugin)
    if native_control:
        if (base != "bm25" or candidate != runner.ARMS[1] or p["evaluation"] != experiment
                or p["baseline_options"] != {"retrieval_method": "bm25"}
                or p["baseline_source_sha256"] != digest(upstream / "memory/memory_systems/rag.py")
                or p["baseline_dependencies"] != {name: version(name) for name in ("tiktoken", "rank-bm25")}):
            raise ValueError("Different native BM25 baseline or SDK configuration")
        baseline = base
    elif (len(groups) != 1 or (base != PRODUCT and (base, plugin) not in WINDOW_ABLATIONS)
          or p["evaluation"] != development(protocol, session_order=False, evidence_plugin=None if base == PRODUCT else base)
          or p["experiment"] != experiment):
        raise ValueError("Different SDK window comparison configuration")
    if (digest(sequences) != runner.NATIVE_SHA or p["dataset"] != runner.DATASET_SHA
            or p["ground_truth_sha256"] != digest(panels / "browsecomp_plus_decrypted.jsonl")
            or p["indexes"] != {Path(f).stem: digest(assets / "e5-index" / Path(f).stem / "manifest.json")
                                for f in runner.SHARD_PATHS}
            or p["upstream"] != runner.UPSTREAM
            or subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != runner.UPSTREAM
            or subprocess.check_output([*git, "diff", "HEAD", "--name-only"])
            or p["runner_sha256"] != digest(Path(runner.__file__)) or p["engine_commit"] != protocol["commit"]
            or (p["model"], p["candidate_budget"], p["candidate_limit"]) != (MODEL, BUDGET, LIMIT)
            or p["candidate_memory_profile"] != PRODUCT or p["reasoning"] or p["temperature"] != 0
            or (p["top_k"], p["snippet_tokens"], p["max_subquery_iterations"], p["max_final_iterations"])
            != (10, 512, runner.TASK_ITERATIONS, 30)
            or p["agent_input_budget"] != runner.AGENT_INPUT_BUDGET or p["agent_tokens"] != runner.AGENT_TOKENS):
        raise ValueError("Different Search inputs, SDK or model budget")
    question_sets = {r["id"]: r["question"] for r in map(json.loads, sequences.read_bytes().splitlines()) if r["id"] in cases}
    if any(len(question_sets[group["native_id"]]) != group["questions"] for group in groups):
        raise ValueError("Different number of native questions")
    runner.load_native(upstream)
    from evaluate_with_openai import parse_judge_response
    from search_agent.prompts import format_query

    if native_control:
        reference = runner.native_memory_client(upstream, *runner.BASELINES[base], **p["baseline_options"])
    tokenizer = runner.ToolTokenizer(assets / "qwen3-tokenizer.json")
    encoder = LocalE5(models, cache_queries=False)
    cache = PassageCache(root / "receipts/development-passages")
    encoder.passage_cache = cache
    def replay_arm(case, questions, name, arm, policy):
        is_sdk = name != baseline
        deliveries = [] if is_sdk else None
        histories, lengths = [], []
        calls = 0
        history = None

        def inspect(index, native, answer):
            nonlocal calls, history
            question = questions[index - 1]
            wrapped = memory.wrap_user_prompt(question)
            suffix = MEMORY_QUERY_SEPARATOR + question
            body = wrapped[len(MEMORY_CONTEXT_OPEN):-len(suffix)]
            budget = runner.memory_context_budget(question)
            if (not wrapped.startswith(MEMORY_CONTEXT_OPEN) or not wrapped.endswith(suffix)
                    or (is_sdk and len(body) > budget)
                    or body[:budget].translate(runner.QUERY_WHITESPACE) != search_body(native, question, format_query)):
                raise ValueError("Native search injection differs from replay")
            if is_sdk and (deliveries[-1]["history_sha256"] != history
                           or deliveries[-1] != arm["deliveries"][index - 1]):
                raise ValueError("Native search evidence differs from SDK replay")
            histories.append(history)
            lengths.append(len(body[:budget]) if body != "None" else 0)
            calls += len(native["api_calls"])
            if index < len(questions):
                # 原生 run_full 将回答和工具轨迹写入下一步，不能用裁判信息或另一侧的答案。
                entry = f"Subquery {index}: {question}\n\nPredicted Answer: {answer}"
                if native["result"]:
                    entry += "\n\nTrace: " + json.dumps(native["result"], ensure_ascii=False)
                memory.add(entry)
                history = fingerprint([history, entry])

        with asyncio.Runner() as runtime, runner.memory_backend(
            name, case, runtime, encoder, reference, BUDGET, LIMIT, baseline=baseline, profile=PRODUCT,
            deliveries=deliveries, evidence_plugin=policy,
        ) as memory:
            runner.verify_search_arm(case, name, arm, len(questions), logs, parse_judge_response,
                                     input_budget=p["agent_input_budget"], inspect_step=inspect, tokenizer=tokenizer)
        if deliveries and (len(deliveries) != len(arm["deliveries"]) or len(arm["recall_ms"]) != len(deliveries)):
            raise ValueError("Incomplete Search delivery record")
        result = dict(verified=len(histories), error=arm.get("error"), verified_agent_calls=calls,
                      judgments=len(histories), elapsed_seconds=arm["elapsed_seconds"],
                      empty=sum(n == 0 for n in lengths), context_chars=sum(lengths))
        if is_sdk:
            result.update(recorded=len(arm["deliveries"]), ranges=sum(len(r["ranges"]) for r in deliveries),
                          chars=sum(r["chars"] for r in deliveries),
                          recall_ms=timings(arm["recall_ms"]) if deliveries else None)
        return result, histories, deliveries

    results = {}
    deliveries = []
    for row in doc["rows"]:
        case = row["case"]
        questions = question_sets[case]
        control, control_history, before = replay_arm(case, questions, base, row["arms"][base],
                                                      None if native_control or base == PRODUCT else base)
        treatment, treatment_history, after = replay_arm(case, questions, candidate, row["arms"][candidate], plugin)
        changed = next((i for i, (a, b) in enumerate(zip(control_history, treatment_history), 1) if a != b), None)
        results[case] = {"verified": {base: control, candidate: treatment}, "first_history_difference": changed}
        deliveries.append([before, after])
    valid, metrics = runner.summarize(doc["rows"], (base, candidate))
    if (valid, metrics) != (doc["jointly_valid"], doc["official_metrics"]) or path.read_bytes() != raw:
        raise ValueError("Search result differs from native grades")
    scope = {"groups": results} if native_control else results[cases[0]]
    return dict(formal=False, commit=p["engine_commit"], receipt=digest(path), auditor=digest(Path(__file__)),
                **scope, valid=valid, metrics=metrics, deliveries=fingerprint(deliveries if native_control else deliveries[0]),
                encoded=cache.encoded, reused=cache.reused)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    with redirect_stdout(io.StringIO()):
        report = replay(args.root, args.receipt)
    print(json.dumps(report, indent=2, allow_nan=False))
