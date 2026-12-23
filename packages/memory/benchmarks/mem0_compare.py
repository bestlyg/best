"""在同一冻结问题面板上运行真实 Mem0 OSS，并复用已有配对基线。"""

from __future__ import annotations

import argparse
import asyncio
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import getpass
from importlib.metadata import version
import json
import os
from pathlib import Path
from time import perf_counter
from functools import partial
from unittest.mock import patch

from openai import AsyncOpenAI

from best_memory.openai_model import OpenAIModel
from compare import complete, panel
from mem0_adapter import Mem0BenchmarkMemory, Mem0LocalE5
from benchmark_env import execution_environment
from smoke import digest, score_locomo


def messages_for_rows(rows):
    """按原始消息顺序转为 Mem0 接受的角色与文本，保留实际发生时间和说话者。"""
    for _, speaker, at, text in rows:
        if speaker in ("user", "assistant"):
            yield {"role": speaker, "content": text}
        else:
            timestamp = f"{at.isoformat()} " if at else ""
            yield {"role": "user", "content": f"{timestamp}{speaker}: {text}"}


def ingest_batches(memory, rows, batch_chars=24000):
    """顺序按输入体积分批写入，保留 Mem0 原生默认形成策略。"""
    batch = []
    size = 0
    for message in messages_for_rows(rows):
        if batch and size + len(message["content"]) > batch_chars:
            memory.add(batch)
            batch, size = [], 0
        batch.append(message)
        size += len(message["content"])
    if batch:
        memory.add(batch)


async def run(args, key):
    baseline = json.loads(args.baseline.read_text())
    if (
        baseline["protocol"].get("reasoned", False)
        or baseline["protocol"].get("answer_thinking", False) != args.answer_thinking
        or baseline["protocol"].get("answer_max_tokens", 256) != args.answer_max_tokens
    ):
        raise ValueError("Baseline answer protocol differs")
    tasks = list(panel(args))
    manifest = [{"bench": t[0], "case": t[1], "index": t[2], "category": t[3]} for t in tasks]
    for field, actual in {
        "execution_environment": execution_environment(),
        "model_endpoint": args.base_url,
        "panel": manifest,
        "model": args.model,
        "seed": args.seed,
        "persona_sha": digest(args.persona / "benchmark/text" / f"{args.persona_split}.csv"),
        "ledger_sha": digest(args.ledger),
        "locomo_sha": {
            p.name: digest(p)
            for p in sorted((args.agentbench / "data/locomo").glob("locomo*.json"))
        },
    }.items():
        if baseline["protocol"][field] != actual:
            raise ValueError(f"Baseline differs: {field}")
    prior_rows = {(r["bench"], r["case"], r["index"]): r for r in baseline["rows"]}
    if len(prior_rows) != len(tasks) or any(
        sum(
            row["bench"] == bench
            and all(isinstance(arm.get("correct"), bool) for arm in row["arms"].values())
            for row in prior_rows.values()
        )
        < min(100, args.count)
        for bench in ("persona", "locomo")
    ):
        raise ValueError("Complete panel with sufficient valid baseline pairs is required")

    import fastembed

    bm25_manifest = json.loads((args.bm25_dir / "manifest.json").read_text())
    if bm25_manifest["repo"] != "Qdrant/bm25":
        raise ValueError("Unexpected BM25 snapshot")
    for filename, expected in bm25_manifest["files"].items():
        if digest(args.bm25_dir / filename) != expected:
            raise ValueError("BM25 asset fingerprint differs")

    class LocalSparseEmbedding(fastembed.SparseTextEmbedding):
        """保持原生类协议，从已冻结磁盘位置加载 BM25 资产。"""

        def __init__(self, *args_, **kwargs):
            if kwargs.get("model_name") == "Qdrant/bm25":
                kwargs["specific_model_path"] = str(args.bm25_dir.resolve())
            super().__init__(*args_, **kwargs)

    embedder = Mem0LocalE5(args.embedding_dir)
    protocol = {
        **baseline["protocol"],
        "profile": "mem0-oss",
        "environment_helper_sha": digest(Path(__file__).with_name("benchmark_env.py")),
        "mem0_version": version("mem0ai"),
        "mem0_embedding": embedder.manifest,
        "mem0_bm25": bm25_manifest,
        "mem0_runtime_versions": {
            name: version(name)
            for name in ("spacy", "en-core-web-sm", "fastembed", "qdrant-client", "openai")
        },
        "mem0_budget": args.budget,
        "mem0_limit": args.limit,
        "mem0_formation_batch_chars": 24000,
        "mem0_formation_max_tokens": 4096,
        "baseline_sha": digest(args.baseline),
        "mem0_adapter_sha": digest(Path(__file__).with_name("mem0_adapter.py")),
        "mem0_harness_sha": digest(Path(__file__)),
    }
    rows = {}
    if args.output.exists():
        prev = json.loads(args.output.read_text())
        if prev["protocol"] != protocol:
            raise ValueError("Mem0 checkpoint protocol differs")
        rows = {
            (r["bench"], r["case"], r["index"]): r
            for r in prev["rows"]
            if isinstance(r["arms"]["mem0"].get("correct"), bool)
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    groups = defaultdict(list)
    for task in tasks:
        if task[:3] not in rows:
            groups[task[:2]].append(task)
    semaphore = asyncio.Semaphore(args.concurrency)

    def checkpoint(row):
        rows[(row["bench"], row["case"], row["index"])] = row
        temporary = args.output.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(
                {"protocol": protocol, "rows": list(rows.values())}, ensure_ascii=False, indent=2
            )
        )
        temporary.replace(args.output)
        print(
            len(rows),
            "/",
            len(tasks),
            row["bench"],
            row["case"],
            row["index"],
            {k: v.get("correct", v.get("error")) for k, v in row["arms"].items()},
            flush=True,
        )

    async with AsyncOpenAI(
        base_url=args.base_url,
        api_key=key,
        timeout=180 if args.answer_thinking else 120,
        max_retries=0,
    ) as client:
        answer_model = OpenAIModel(
            client,
            args.model,
            max_tokens=args.answer_max_tokens,
            extra_body={"chat_template_kwargs": {"enable_thinking": args.answer_thinking}},
        )
        judge_model = OpenAIModel(
            client,
            args.model,
            max_tokens=256,
            extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        )

        async def evaluate(group):
            async with semaphore:
                loop = asyncio.get_running_loop()
                group.sort(key=lambda row: len(row[5]))
                with ThreadPoolExecutor(max_workers=1) as executor:
                    memory = await loop.run_in_executor(
                        executor,
                        partial(
                            Mem0BenchmarkMemory,
                            embedder,
                            base_url=args.base_url,
                            api_key=key,
                            model=args.model,
                        ),
                    )
                    visible = []
                    formation_error = None
                    try:
                        for (
                            bench,
                            case,
                            index,
                            category,
                            query,
                            history,
                            full,
                            system,
                            suffix,
                            gold,
                            judge,
                        ) in group:
                            formation_start = perf_counter()
                            if not formation_error:
                                try:
                                    if visible != list(history[: len(visible)]):
                                        raise ValueError(
                                            "History visibility is not a growing prefix"
                                        )
                                    if len(history) > len(visible):
                                        await loop.run_in_executor(
                                            executor,
                                            ingest_batches,
                                            memory,
                                            history[len(visible) :],
                                        )
                                        visible = list(history)
                                except Exception as exc:
                                    formation_error = type(exc).__name__
                            formation_seconds = perf_counter() - formation_start
                            prior = prior_rows[(bench, case, index)]["arms"]
                            arms = {**prior}
                            if formation_error:
                                arms["mem0"] = {"error": formation_error, "stage": "formation"}
                            else:
                                try:
                                    start = perf_counter()
                                    context = await loop.run_in_executor(
                                        executor, memory.search, query, args.budget, args.limit
                                    )
                                    recall_seconds = perf_counter() - start
                                    prediction = await complete(
                                        answer_model, system, f"Memories:\n\n{context}\n\n{suffix}"
                                    )
                                    result = {
                                        "answer": prediction,
                                        "recall_seconds": recall_seconds,
                                        "context_chars": len(context),
                                    }
                                    if bench == "persona":
                                        result["correct"] = (
                                            prediction.strip().rstrip(".").upper() == gold
                                        )
                                    else:
                                        result.update(
                                            await score_locomo(
                                                judge_model, judge, full, gold, prediction
                                            )
                                        )
                                    arms["mem0"] = result
                                except Exception as exc:
                                    arms["mem0"] = {
                                        "error": type(exc).__name__,
                                        "stage": "recall_or_answer",
                                    }
                            checkpoint(
                                {
                                    "bench": bench,
                                    "case": case,
                                    "index": index,
                                    "category": category,
                                    "formation_seconds": formation_seconds,
                                    "arms": arms,
                                }
                            )
                    finally:
                        await loop.run_in_executor(executor, memory.close)

        # 保留 native BM25 算法，仅从指纹校验的本地官方资产加载。
        with patch.object(fastembed, "SparseTextEmbedding", LocalSparseEmbedding):
            await asyncio.gather(*(evaluate(group) for group in groups.values()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--persona", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--agentbench", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--embedding-dir", required=True, type=Path)
    parser.add_argument("--bm25-dir", required=True, type=Path)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--count", type=int, default=120)
    parser.add_argument("--seed", default="best-memory-val-v1")
    parser.add_argument("--persona-split", default="val", choices=["val", "benchmark"])
    parser.add_argument("--personas", type=int)
    parser.add_argument("--locomo-panel", type=Path)
    parser.add_argument("--exclude-panel", type=Path, action="append", default=[])
    parser.add_argument("--budget", type=int, default=90000)
    parser.add_argument("--limit", type=int, default=400)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--answer-thinking", action="store_true")
    parser.add_argument("--answer-max-tokens", type=int, default=256)
    args = parser.parse_args()
    os.environ["MEM0_TELEMETRY"] = "False"
    os.environ["MEM0_DIR"] = str((args.output.parent / "mem0-state").resolve())
    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")
    asyncio.run(run(args, key))


if __name__ == "__main__":
    main()
