"""使用 PersonaMem-v2 官方 MCQ 生成与判分方法，在相同角色协议下比较召回与完整历史。"""

from __future__ import annotations

import argparse
import asyncio
import csv
from collections import defaultdict
from contextlib import nullcontext
import getpass
import hashlib
import json
import os
from pathlib import Path

import evaluation_tiers as tiers
import subprocess
import sys
from time import perf_counter

from openai import AsyncOpenAI

from best_memory import AccessContext, SpaceRef
import configured_candidate as candidate
from local_evaluation import RecallArchive, history_directory, save_history, save_question
from product_baseline import PRODUCT, BUDGET, LIMIT, evaluation, fingerprint, product_memory, selection_digest
from onnx_embedding import LocalE5
from benchmark_env import execution_environment
from benchmark_order import ARM_ORDER, candidate_first_questions
from smoke import digest, evidence_text, ingest, read_personas


def delivery_fingerprints(selected, context):
    """分别绑定选中区间、交付顺序和实际发出的记忆正文，不在回执中保存正文。"""
    ordered = [([ref.source_id for ref in e.sources],
                [(s.start_char, s.end_char) for s in e.spans]) for e in selected]
    return {"selected_sha256": fingerprint(sorted(ordered)), "ordered_sha256": fingerprint(ordered),
            "context_sha256": hashlib.sha256(context.encode()).hexdigest()}


async def run(args, key):
    selection = candidate.request(args)
    upstream = args.upstream.resolve()
    sys.path.insert(0, str(upstream))
    from inference import PersonaBenchmarkEvaluator

    # 只使用官方评估器的历史加载、选项构造和判分方法；模型客户端由当前评估环境提供。
    evaluator = PersonaBenchmarkEvaluator.__new__(PersonaBenchmarkEvaluator)
    evaluator.chat_history_cache = {}
    excluded = {
        str(row["case"])
        for path in args.exclude_panel
        for row in json.loads(path.read_text())["protocol"]["panel"]
        if row["bench"] == "persona"
    }
    groups = list(
        read_personas(
            args.persona,
            args.ledger,
            args.count,
            args.seed,
            wide=True,
            excluded_users=frozenset(excluded),
            split=args.persona_split,
        )
    )
    if args.screen:
        population = [((u, i), category, sum(len(t[-1]) for t in history), len(query))
                      for u, history, questions in groups for i, category, query, *_ in questions]
        chosen = set(tiers.sample(args, "persona", population))
        groups = [(u, h, [q for q in questions if (u, q[0]) in chosen]) for u, h, questions in groups]
        args.count = len(chosen)
    panel = [
        {"bench": "persona", "case": user, "index": index, "category": category}
        for user, _, questions in groups
        for index, category, *_ in questions
    ]
    if len(panel) != args.count:
        raise ValueError("Persona panel size differs from count")
    first = candidate_first_questions([(r["case"], r["index"]) for r in panel], args.seed)
    csv_path = args.persona / "benchmark/text" / f"{args.persona_split}.csv"
    rows_by_user = defaultdict(list)
    with csv_path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            rows_by_user[row["persona_id"]].append(row)
    ledger = json.loads(args.ledger.read_text())
    embedding = LocalE5(args.embedding_dir, cache_queries=False)
    protocol = {
        "evaluation": (candidate.evaluation(args, selection) if selection
                       else evaluation(PRODUCT, args.model, args.embedding_dir, args.budget, args.limit)),
        "execution_environment": execution_environment(),
        "environment_helper_sha": digest(Path(__file__).with_name("benchmark_env.py")),
        "model_endpoint": args.base_url,
        "benchmark": "PersonaMem-v2 official MCQ methods",
        "upstream_commit": subprocess.check_output(
            ["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True
        ).strip(),
        "official_inference_sha": digest(upstream / "inference.py"),
        "transport": "original system and conversation roles; append official final system instruction verbatim to last user message",
        "options_order": "original CSV and official create_mcq_options with frozen ledger seed",
        "model": args.model,
        "seed": args.seed,
        "persona_split": args.persona_split,
        "delivery_fingerprints": True,
        "arm_order": ARM_ORDER,
        "order_helper_sha": digest(Path(__file__).with_name("benchmark_order.py")),
        "count": args.count,
        "panel": panel,
        "persona_sha": digest(csv_path),
        "ledger_sha": digest(args.ledger),
        "embedding": embedding.manifest,
        "budget": args.budget,
        "limit": args.limit,
        "answer_max_tokens": args.answer_max_tokens,
        "answer_thinking": args.answer_thinking,
        "harness_sha": digest(Path(__file__)),
        "ingest_sha": digest(Path(__file__).with_name("smoke.py")),
        "encoder_sha": digest(Path(__file__).with_name("onnx_embedding.py")),
        "engine_tree_sha": hashlib.sha256(
            "".join(
                digest(p)
                for p in sorted(
                    (Path(__file__).resolve().parents[1] / "src/best_memory").rglob("*.py")
                )
            ).encode()
        ).hexdigest(),
    }
    if args.frozen_panel:
        frozen = json.loads(args.frozen_panel.read_text())["protocol"]
        expected = [r for r in frozen["panel"] if r["bench"] == "persona"]
        if (
            panel != expected
            or any(
                protocol[k] != frozen[k]
                for k in ("seed", "persona_split", "persona_sha", "ledger_sha")
            )
            or frozen["exclusions_sha"] not in {digest(p) for p in args.exclude_panel}
        ):
            raise ValueError("Frozen Persona holdout differs")
        protocol["frozen_panel_sha"] = digest(args.frozen_panel)
    control = tiers.bind(args, protocol, "full_context")
    if args.passage_cache:
        embedding.passage_cache = args.passage_cache
    results = {}
    assembly = None
    if args.output.exists():
        previous = json.loads(args.output.read_text())
        if fingerprint(previous["protocol"]) != fingerprint(protocol):
            raise ValueError("Checkpoint protocol differs")
        results = {(row["case"], row["index"]): row for row in previous["rows"]}
        assembly = previous.get("candidate_assembly")
        if len(results) != len(previous["rows"]) or not results.keys() <= {(r["case"], r["index"]) for r in panel}:
            raise ValueError("Invalid Persona checkpoint identities")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    semaphore = asyncio.Semaphore(args.concurrency)

    def checkpoint(row):
        if prior := results.get((row["case"], row["index"])):
            row["previous_attempts"] = [*prior.get("previous_attempts", []), prior["arms"]]
        results[row["case"], row["index"]] = row
        temporary = args.output.with_suffix(".tmp")
        document = {"protocol": protocol, "rows": list(results.values())}
        if assembly is not None:
            document["candidate_assembly"] = assembly
        temporary.write_text(json.dumps(document, ensure_ascii=False, indent=2))
        temporary.replace(args.output)
        print(
            len(results),
            "/",
            args.count,
            row["case"],
            row["index"],
            {k: v.get("correct", v.get("error")) for k, v in row["arms"].items()},
            flush=True,
        )

    async with AsyncOpenAI(
        base_url=args.base_url, api_key=key, timeout=180, max_retries=0
    ) as client:

        async def answer(messages, correct, option_mapping):
            for attempt in range(3):
                try:
                    response = await client.chat.completions.create(
                        model=args.model,
                        messages=messages,
                        temperature=0,
                        max_tokens=args.answer_max_tokens,
                        extra_body={
                            "chat_template_kwargs": {"enable_thinking": args.answer_thinking}
                        },
                    )
                    content = response.choices[0].message.content
                    if response.model != args.model or not content:
                        raise ValueError("Invalid response model or content")
                    final = evaluator.extract_final_answer(content)
                    result = {
                        "answer_calls": attempt + 1,
                        "answer": final,
                        "correct": evaluator.check_mcq_correctness(final, correct, option_mapping),
                    }
                    if args.local_archive:
                        result["response_text"] = content
                        if response.usage:
                            result["usage"] = response.usage.model_dump()
                    return result
                except Exception as exc:
                    if attempt == 2:
                        return {"error": type(exc).__name__, "answer_calls": attempt + 1}
                    await asyncio.sleep(2**attempt)

        async def evaluate(group):
            nonlocal assembly
            async with semaphore:
                user, history, questions = group
                questions = [q for q in questions if (user, q[0]) not in results or not all(
                    type(arm.get("correct")) is bool for arm in results[user, q[0]]["arms"].values()
                )]
                if not questions:
                    return
                path = args.persona / ledger[user]["history"]
                original = evaluator.load_chat_history(str(path), size="32k")
                if not original or original[0]["role"] != "system":
                    raise ValueError("Official history lacks initial system message")
                space = SpaceRef("evaluation", f"persona:{user}")
                access = AccessContext("evaluation", user, frozenset({space}), frozenset({space}))
                # 官方历史为同一会话。按输入位置核对，避免逐字排序把 turn-10 放到 turn-2 前。
                ordinal = ({row[0]: i for i, row in enumerate(history)}
                           if args.screen and not args.session_order and not selection else None)
                directory = history_directory(args, user)
                memory_context = (candidate.open_candidate(args, selection, embedding, client, storage_root=directory)
                                  if selection
                                  else product_memory(embedding, session_order=args.session_order))
                async with memory_context as opened:
                    model = None
                    archive = None
                    if selection:
                        app, model, actual = opened
                        memory = app.engine
                        if assembly is not None and fingerprint(actual) != fingerprint(assembly):
                            raise ValueError("Candidate assembly differs across histories or retries")
                        assembly = actual
                        if directory:
                            archive = RecallArchive(memory.recall_strategy)
                    else:
                        memory = opened
                    formation = perf_counter()
                    formation_error = None
                    try:
                        await ingest(memory, access, space, history)
                        await memory.sync_index(access, space)
                    except Exception as exc:
                        formation_error = type(exc).__name__
                    formation_seconds = perf_counter() - formation
                    formation_calls = model.calls if model else 0
                    if directory:
                        await save_history(directory, user, memory, access, original)
                    for index, category, query, options, _ in questions:
                        row = rows_by_user[user][index]
                        instruction, mapping = evaluator.create_mcq_options(
                            row["correct_answer"],
                            json.loads(row["incorrect_answers"]),
                            seed=f"personamem-v2/0/{user}/{index}",
                        )
                        if list(mapping.values()) != options:
                            raise ValueError("Official option order differs from ledger")
                        # Qwen 网关要求 system 只出现在首条消息，保留官方指令原文与末尾位置。
                        suffix = query + "\n\n" + instruction
                        start = perf_counter()
                        selected = ()
                        recall_error = formation_error
                        before_recall = model.calls if model else 0
                        recall_state = {}
                        for attempt in range(0 if formation_error else 3):
                            try:
                                with (archive.capture() if archive else nullcontext((None, {}))) as (trace, recall_state):
                                    selected = await memory.recall(
                                        access, query, args.budget, limit=args.limit, trace=trace,
                                        overhead=lambda e, i: len(evidence_text((e,))) - len(e.text) + int(i > 0),
                                    )
                                break
                            except Exception as exc:
                                if attempt == 2:
                                    recall_error = type(exc).__name__
                                else:
                                    await asyncio.sleep(2**attempt)
                        context = evidence_text(selected)
                        recall_seconds = perf_counter() - start
                        usage = {}
                        if model:
                            usage = {"formation_calls": formation_calls,
                                     "recall_calls": model.calls - before_recall}
                            formation_calls = 0
                        if recall_state.get("timings_ms"):
                            usage["recall_timing_ms"] = recall_state["timings_ms"]
                        projection = {}
                        if ordinal is not None and not recall_error:
                            ordered = sorted(selected, key=lambda e: ordinal[e.ref.source_id])
                            expected = delivery_fingerprints(ordered, evidence_text(ordered))
                            projection["session_delivery_sha256"] = fingerprint(
                                [expected["ordered_sha256"], expected["context_sha256"]])
                        arms = {}
                        messages = {
                            "full_context": [*original, {"role": "user", "content": suffix}],
                            "best_memory": [original[0], {
                                "role": "user",
                                "content": "Memories:\n\n" + context + "\n\n" + suffix,
                            }],
                        }
                        order = list(messages)
                        if (user, index) in first:
                            order.reverse()
                        requested = []
                        for name in order:
                            if name == "full_context" and (user, index) in control:
                                arms[name] = control[user, index]["arms"][name]
                                continue
                            if name == "best_memory" and recall_error:
                                arms[name] = {"error": recall_error}
                                continue
                            start = perf_counter()
                            requested.append(name)
                            arms[name] = await answer(messages[name], row["correct_answer"], mapping)
                            arms[name]["seconds"] = perf_counter() - start
                        result = {
                            "bench": "persona",
                            "case": user,
                            "index": index,
                            "category": category,
                            "arm_order": order,
                            "requested_arms": requested,
                            "formation_seconds": formation_seconds,
                            "recall_seconds": recall_seconds,
                            **usage,
                            "evidence_count": len(selected),
                            "delivery": delivery_fingerprints(selected, context) if not recall_error else None,
                            "selection_sha256": selection_digest(selected) if not recall_error else None,
                            **projection,
                            "source_refs": sorted({ref.source_id for e in selected for ref in e.sources}),
                            "arms": arms,
                        }
                        if directory:
                            save_question(
                                directory, index, question={"text": query, "options": mapping,
                                                            "reference": row["correct_answer"]},
                                context=context, selected=selected, recall=recall_state,
                                requests={"settings": {"model": args.model, "temperature": 0,
                                                       "max_tokens": args.answer_max_tokens, "thinking": args.answer_thinking},
                                          "full_context": {"history": "../history.json", "append": messages["full_context"][-1:]},
                                          "best_memory": {"messages": messages["best_memory"]}}, results=result,
                            )
                        checkpoint(result)

        await asyncio.gather(*(evaluate(group) for group in groups))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--persona", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--embedding-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--persona-split", choices=["val", "benchmark"], default="val")
    parser.add_argument("--seed", default="best-memory-val-v1")
    parser.add_argument("--count", type=int, default=120)
    parser.add_argument("--exclude-panel", type=Path, action="append", default=[])
    parser.add_argument("--frozen-panel", type=Path)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--budget", type=int, default=BUDGET)
    parser.add_argument("--limit", type=int, default=LIMIT)
    parser.add_argument("--answer-thinking", action="store_true")
    parser.add_argument("--answer-max-tokens", type=int, default=8192)
    tiers.arguments(parser, passages=True)
    candidate.arguments(parser)
    args = parser.parse_args()
    if args.count < 100 or not args.answer_thinking or args.answer_max_tokens != 8192:
        parser.error("Product Persona evaluation needs at least 100 questions and --answer-thinking --answer-max-tokens 8192")
    if candidate.request(args) and not args.screen:
        parser.error("Configured Persona candidates require an explicit development tier")
    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")
    asyncio.run(run(args, key))
    if args.passage_cache:
        args.passage_cache.finish(args.output)


if __name__ == "__main__":
    main()
