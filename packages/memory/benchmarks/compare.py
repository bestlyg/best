"""冻结代表性大样本，按相同模型和可见历史比较召回配置。"""

from __future__ import annotations

import argparse
import asyncio
from collections import defaultdict
import getpass
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter

from openai import AsyncOpenAI

from best_memory import AccessContext, SourceRef, SpaceRef, WaitFor, create_memory
from best_memory.openai_model import OpenAIModel
from best_memory.plugins.formation.curators import BatchModelCurator
from best_memory.plugins.formation.reviewers import BatchModelReviewer
from best_memory.plugins.formation.processors import CurateProcessor, ReviewProcessor
from best_memory.plugins.retrieval.model_retrieval import ModelQueryRetriever, ModelEvidenceRanker
from best_memory.plugins.retrieval.expansion import AdjacentSourceExpander, SourceLineageExpander
from best_memory.plugins.retrieval.retrievers import IndexedSourceRetriever
from best_memory.plugins.retrieval.ranking import (
    ModelEligibilityPolicy,
    CrossEncoderRanker,
    NeighborhoodRanker,
    SourceProjectionRanker,
)
from best_memory.plugins.retrieval.chunking import SlidingTextChunker, ContextualChunker
from best_memory.plugins.retrieval.spans import CoverageSpanSelector

from benchmark_env import execution_environment
from smoke import (
    PERSONA_SYSTEM,
    digest,
    evidence_text,
    formatted,
    ingest,
    read_locomo,
    read_personas,
    score_locomo,
    upstream_prompts,
)


async def complete(model, system, prompt):
    for attempt in range(3):
        try:
            return await model.complete(system, prompt)
        except Exception:
            if attempt == 2:
                raise
            await asyncio.sleep(2**attempt)


def panel(args):
    root = args.agentbench / "data/locomo"
    excluded = []
    for path in args.exclude_panel:
        excluded.extend(json.loads(path.read_text())["protocol"]["panel"])
    persona_users = frozenset(r["case"] for r in excluded if r["bench"] == "persona")
    locomo_questions = {(r["case"], r["index"]) for r in excluded if r["bench"] == "locomo"}
    for user, history, questions in read_personas(
        args.persona,
        args.ledger,
        args.count,
        args.seed,
        wide=True,
        excluded_users=persona_users,
        max_users=args.personas,
        split=args.persona_split,
    ):
        for index, category, query, options, gold in questions:
            suffix = (
                "Question: "
                + query
                + "\n"
                + "\n".join(
                    f"{letter}. {option}" for letter, option in zip("ABCD", options, strict=True)
                )
            )
            yield (
                "persona",
                user,
                index,
                category,
                query,
                history,
                formatted(history),
                PERSONA_SYSTEM,
                suffix,
                gold,
                None,
            )
    prompts = upstream_prompts(args.agentbench / "src/server/tasks/locomo/task.py")
    pool = []
    for path in sorted(root.glob("locomo*.json")):
        for index, question, history, full in read_locomo(path, 10000, args.seed):
            if (path.stem, index) not in locomo_questions:
                pool.append((path.stem, index, question, history, full))
    if args.locomo_panel:
        requested = [
            (r["case"], r["index"])
            for r in json.loads(args.locomo_panel.read_text())["protocol"]["panel"]
            if r["bench"] == "locomo"
        ]
        rows_by_id = {(p[0], p[1]): p for p in pool}
        selected = [rows_by_id[key] for key in requested]
    else:
        pool.sort(key=lambda p: hashlib.sha256(f"{args.seed}:{p[0]}:{p[1]}".encode()).digest())
        selected = pool[: args.count]
    if len(selected) != args.count:
        raise ValueError("LoCoMo panel size differs from count")
    for case, index, question, history, full in selected:
        query = question["question"]
        yield (
            "locomo",
            case,
            index,
            question["category"],
            query,
            history,
            full,
            prompts["SYSTEM_PROMPT"],
            f"Question: {query}\nAnswer:",
            question,
            prompts["ACCURACY_PROMPT"],
        )


async def run(args, model):
    embedding = None
    scorer = None
    if args.profile in (
        "dense",
        "dense-cross-encoder",
        "semantic-timeline",
        "chunked-timeline",
        "multi-span-timeline",
        "coverage-span-timeline",
        "contextual-timeline",
        "qwen-embedding-timeline",
        "focused",
        "consolidated-timeline",
        "source-projection-timeline",
    ):
        if args.embedding_dir is None:
            raise ValueError("Dense profile requires --embedding-dir")
        from onnx_embedding import LocalBgeM3, LocalE5, LocalQwen3Embedding

        encoder = {
            "semantic-timeline": LocalBgeM3,
            "qwen-embedding-timeline": LocalQwen3Embedding,
        }.get(args.profile, LocalE5)
        embedding = encoder(args.embedding_dir)
    if args.profile in ("cross-encoder", "dense-cross-encoder"):
        if args.reranker_dir is None:
            raise ValueError("Cross encoder profile requires --reranker-dir")
        from onnx_embedding import LocalBgeReranker

        scorer = LocalBgeReranker(args.reranker_dir)
    if args.profile == "notes":
        from evidence_notes import NoteFormationModel

        args.formation_model = NoteFormationModel(args.formation_model)
    tasks = list(panel(args))
    assert len(tasks) == args.count * 2
    manifest = [{"bench": t[0], "case": t[1], "index": t[2], "category": t[3]} for t in tasks]
    helpers = [Path(__file__).with_name(name) for name in ("smoke.py", "benchmark_env.py")]
    if embedding or scorer:
        helpers.append(Path(__file__).with_name("onnx_embedding.py"))
    if args.profile == "notes":
        helpers.append(Path(__file__).with_name("evidence_notes.py"))
    if args.profile == "windows":
        helpers.append(Path(__file__).with_name("context_windows.py"))
    protocol = {
        "execution_environment": execution_environment(),
        "model_endpoint": args.base_url,
        "seed": args.seed,
        "model": args.model,
        "profile": args.profile,
        "budget": args.budget,
        "limit": args.limit,
        "personas": args.personas,
        "embedding": embedding.manifest if embedding else None,
        "vector_max_chunks_per_ref": 3
        if args.profile in ("multi-span-timeline", "coverage-span-timeline")
        else 1,
        "reranker": scorer.manifest if scorer else None,
        "reasoned": False,
        "harness_sha": digest(Path(__file__)),
        "helpers_sha": {path.name: digest(path) for path in helpers},
        "answer_max_tokens": args.answer_max_tokens,
        "answer_thinking": args.answer_thinking,
        "retrieval_thinking": args.retrieval_thinking,
        "retrieval_max_tokens": args.retrieval_max_tokens,
        "formation_max_tokens": 4096
        if args.profile in ("notes", "batch-notes", "consolidated-timeline", "source-projection-timeline")
        else None,
        "formation_response_format": (
            "json_schema"
            if args.profile in ("batch-notes", "consolidated-timeline", "source-projection-timeline")
            else "json_object"
            if args.profile == "notes"
            else None
        ),
        "engine_tree_sha": hashlib.sha256(
            "".join(
                digest(p)
                for p in sorted(
                    (Path(__file__).resolve().parents[1] / "src/best_memory").rglob("*.py")
                )
            ).encode()
        ).hexdigest(),
        "panel": manifest,
        "persona_split": args.persona_split,
        "persona_sha": digest(args.persona / "benchmark/text" / f"{args.persona_split}.csv"),
        "ledger_sha": digest(args.ledger),
        "locomo_sha": {
            p.name: digest(p)
            for p in sorted((args.agentbench / "data/locomo").glob("locomo*.json"))
        },
    }
    if args.frozen_panel:
        frozen = json.loads(args.frozen_panel.read_text())["protocol"]
        for name in ("seed", "persona_split", "panel", "persona_sha", "ledger_sha", "locomo_sha"):
            if protocol[name] != frozen[name]:
                raise ValueError(f"Frozen holdout differs: {name}")
        if frozen["exclusions_sha"] not in {digest(path) for path in args.exclude_panel}:
            raise ValueError("Frozen holdout exclusions differ")
        protocol["frozen_panel_sha"] = digest(args.frozen_panel)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rows = {}
    if args.output.exists():
        previous = json.loads(args.output.read_text())
        if previous["protocol"] != protocol:
            raise ValueError("Checkpoint protocol differs")
        rows = {
            (r["bench"], r["case"], r["index"]): r
            for r in previous["rows"]
            if all(isinstance(a.get("correct"), bool) for a in r["arms"].values())
        }

    baseline_rows = {}
    if args.reuse_baseline:
        baseline = json.loads(args.reuse_baseline.read_text())
        for name in ("seed", "model", "model_endpoint", "execution_environment", "panel", "persona_sha", "ledger_sha", "locomo_sha"):
            if baseline["protocol"][name] != protocol[name]:
                raise ValueError("Baseline protocol differs")
        if (
            baseline["protocol"].get("reasoned", False)
            or baseline["protocol"].get("answer_thinking", False) != args.answer_thinking
            or baseline["protocol"].get("answer_max_tokens", 256) != args.answer_max_tokens
        ):
            raise ValueError("Baseline answer generation protocol differs")
        baseline_rows = {
            (r["bench"], r["case"], r["index"]): r["arms"]["full_context"]
            for r in baseline["rows"]
            if isinstance(r["arms"]["full_context"].get("correct"), bool)
        }

    groups = defaultdict(list)
    for task in tasks:
        if task[:3] not in rows:
            groups[(task[0], task[1], len(task[5]))].append(task)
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
            {k: a.get("correct", a.get("error")) for k, a in row["arms"].items()},
            flush=True,
        )

    async def evaluate(group):
        async with semaphore:
            bench, case = group[0][:2]
            history = group[0][5]
            space = SpaceRef("evaluation", f"{bench}:{case}")
            access = AccessContext("evaluation", case, frozenset({space}), frozenset({space}))
            ordinal = {source_id: i for i, (source_id, *_rest) in enumerate(history)}
            async with create_memory(
                formation=True,
                embedding=embedding,
                max_chunks_per_ref=3
                if args.profile in ("multi-span-timeline", "coverage-span-timeline")
                else 1,
            ) as memory:
                if args.profile in ("adjacent", "model", "dense"):
                    memory.recall_strategy.expanders = (AdjacentSourceExpander(memory.store),)
                if args.profile in ("model", "hybrid"):
                    memory.recall_strategy.retrievers = tuple(
                        ModelQueryRetriever(retriever, args.retrieval_model)
                        for retriever in memory.recall_strategy.retrievers
                    )
                    memory.recall_strategy.ranker = (
                        ModelEvidenceRanker(args.retrieval_model, max_candidates=80)
                        if args.profile == "hybrid"
                        else ModelEvidenceRanker(args.retrieval_model)
                    )
                if args.profile in (
                    "timeline",
                    "hybrid",
                    "neighborhood",
                    "semantic-timeline",
                    "chunked-timeline",
                    "multi-span-timeline",
                    "coverage-span-timeline",
                    "contextual-timeline",
                    "qwen-embedding-timeline",
                    "consolidated-timeline",
                    "source-projection-timeline",
                ):
                    memory.recall_strategy.retrievers = (IndexedSourceRetriever(memory.store), *memory.recall_strategy.retrievers)
                if args.profile in (
                    "semantic-timeline",
                    "chunked-timeline",
                    "multi-span-timeline",
                    "coverage-span-timeline",
                    "contextual-timeline",
                    "qwen-embedding-timeline",
                ):
                    memory.processors.clear()
                    memory.eager_processors = ()
                    memory.recall_strategy.expanders = (AdjacentSourceExpander(memory.store),)
                if args.profile in (
                    "chunked-timeline",
                    "multi-span-timeline",
                    "coverage-span-timeline",
                    "contextual-timeline",
                    "qwen-embedding-timeline",
                    "focused",
                    "consolidated-timeline",
                    "source-projection-timeline",
                ):
                    memory.recall_strategy.chunker = SlidingTextChunker(max_chars=800, overlap=160)
                if args.profile == "coverage-span-timeline":
                    memory.recall_strategy.span_selector = CoverageSpanSelector()
                if args.profile == "contextual-timeline":
                    memory.recall_strategy.chunker = ContextualChunker(memory.recall_strategy.chunker)
                if args.profile in ("consolidated-timeline", "source-projection-timeline"):
                    memory.processors["batch"] = CurateProcessor(BatchModelCurator(memory.store, args.formation_model))
                    memory.recall_strategy.expanders = (
                        AdjacentSourceExpander(memory.store),
                        SourceLineageExpander(limit=12),
                    )
                    if args.profile == "source-projection-timeline":
                        memory.recall_strategy.ranker = SourceProjectionRanker()
                if args.profile == "focused":
                    memory.processors.clear()
                    memory.eager_processors = ()
                    memory.recall_strategy.expanders = (AdjacentSourceExpander(memory.store),)
                    memory.recall_strategy.ranker = ModelEvidenceRanker(
                        args.retrieval_model, include_unranked=False
                    )
                if args.profile == "neighborhood":
                    memory.processors.clear()
                    memory.eager_processors = ()
                    memory.recall_strategy.ranker = NeighborhoodRanker(memory.store)
                    memory.recall_strategy.expanders = (AdjacentSourceExpander(memory.store, radius=2),)
                if args.profile in ("dense", "dense-cross-encoder"):
                    # 原料先保留历史授权，再同步向量，避免同一原话产生重复向量。
                    memory.processors.clear()
                    memory.eager_processors = ()
                    memory.recall_strategy.ranker = ModelEvidenceRanker(args.retrieval_model)
                if scorer:
                    memory.recall_strategy.ranker = CrossEncoderRanker(scorer)
                    memory.recall_strategy.expanders = (AdjacentSourceExpander(memory.store),)
                if args.profile in ("windows", "notes"):
                    memory.processors.clear()
                    memory.eager_processors = ()
                if args.profile == "notes":
                    memory.recall_strategy.expanders = (SourceLineageExpander(limit=12),)
                if args.profile == "batch-notes":
                    memory.processors = {"batch": ReviewProcessor(BatchModelReviewer(memory.store, args.formation_model))}
                    memory.eager_processors = ()
                    memory.eligibility = ModelEligibilityPolicy(args.retrieval_model)
                    memory.recall_strategy.expanders = (SourceLineageExpander(limit=12),)
                formation_start = perf_counter()
                formation_error = None
                try:
                    if args.profile == "batch-notes":
                        await ingest(memory, access, space, history, wait_for=WaitFor.ACCEPTED)
                        for attempt in range(3):
                            try:
                                await memory.run_processor(access, space, "batch")
                                break
                            except Exception:
                                if attempt == 2:
                                    raise
                                await asyncio.sleep(2**attempt)
                    else:
                        await ingest(memory, access, space, history)
                    if args.profile in ("consolidated-timeline", "source-projection-timeline"):
                        for attempt in range(3):
                            try:
                                await memory.run_processor(access, space, "batch")
                                break
                            except Exception:
                                if attempt == 2:
                                    raise
                                await asyncio.sleep(2**attempt)
                    if args.profile == "windows":
                        from context_windows import publish_windows

                        await publish_windows(memory, access, space, history)
                    if args.profile == "notes":
                        from evidence_notes import publish_notes

                        await publish_notes(memory, access, space, history, args.formation_model)
                    if embedding:
                        await memory.sync_index(access, space)
                except Exception as exc:
                    formation_error = type(exc).__name__
                formation_seconds = perf_counter() - formation_start
                for _, _, index, category, query, _, full, system, suffix, gold, judge in group:
                    start = perf_counter()
                    recall_error = formation_error
                    evidence = ()
                    for attempt in range(0 if formation_error else 3):
                        try:
                            evidence = await memory.recall(
                                access, query, args.budget, limit=args.limit
                            )
                            break
                        except Exception as exc:
                            if attempt == 2:
                                recall_error = type(exc).__name__
                                evidence = ()
                                break
                            await asyncio.sleep(2**attempt)
                    recall_seconds = perf_counter() - start
                    focus = evidence_text(evidence[:20])
                    if args.profile in (
                        "chronological",
                        "model",
                        "timeline",
                        "dense",
                        "hybrid",
                        "windows",
                        "notes",
                        "batch-notes",
                        "cross-encoder",
                        "dense-cross-encoder",
                        "neighborhood",
                        "semantic-timeline",
                        "chunked-timeline",
                        "multi-span-timeline",
                        "coverage-span-timeline",
                        "contextual-timeline",
                        "qwen-embedding-timeline",
                        "focused",
                        "consolidated-timeline",
                        "source-projection-timeline",
                    ):
                        evidence = sorted(
                            evidence,
                            key=lambda e: min(
                                (ordinal.get(ref.source_id, 0) for ref in e.sources), default=0
                            ),
                        )
                    arms = {}
                    for name, context in (
                        (
                            "best_memory",
                            (
                                ("Relevant excerpts:\n" + focus + "\n\nChronological memory:\n")
                                if args.profile
                                in (
                                    "timeline",
                                    "hybrid",
                                    "semantic-timeline",
                                    "chunked-timeline",
                                    "multi-span-timeline",
                                    "coverage-span-timeline",
                                    "contextual-timeline",
                                    "qwen-embedding-timeline",
                                    "consolidated-timeline",
                                    "source-projection-timeline",
                                )
                                else ""
                            )
                            + evidence_text(evidence),
                        ),
                        ("full_context", full),
                    ):
                        if name == "best_memory" and recall_error:
                            arms[name] = {"error": recall_error}
                            continue
                        if name == "full_context" and (bench, case, index) in baseline_rows:
                            arms[name] = baseline_rows[(bench, case, index)]
                            continue
                        start = perf_counter()
                        try:
                            prediction = await complete(
                                args.answer_model, system, f"Memories:\n\n{context}\n\n{suffix}"
                            )
                            result = {"answer": prediction, "seconds": perf_counter() - start}
                            if bench == "persona":
                                result["correct"] = prediction.strip().rstrip(".").upper() == gold
                            else:
                                for attempt in range(3):
                                    try:
                                        result.update(
                                            await score_locomo(model, judge, full, gold, prediction)
                                        )
                                        break
                                    except Exception:
                                        if attempt == 2:
                                            raise
                                        await asyncio.sleep(2**attempt)
                            arms[name] = result
                        except Exception as exc:
                            arms[name] = {"error": type(exc).__name__}
                    checkpoint(
                        dict(
                            bench=bench,
                            case=case,
                            index=index,
                            category=category,
                            recall_seconds=recall_seconds,
                            formation_seconds=formation_seconds,
                            evidence_count=len(evidence),
                            source_refs=sorted(
                                {ref.source_id for item in evidence for ref in item.sources}
                            ),
                            direct_source_refs=sorted(
                                {
                                    item.ref.source_id
                                    for item in evidence
                                    if isinstance(item.ref, SourceRef)
                                }
                            ),
                            direct_source_spans=[
                                {
                                    "source_id": item.ref.source_id,
                                    "start_char": span.start_char,
                                    "end_char": span.end_char,
                                }
                                for item in evidence
                                if isinstance(item.ref, SourceRef)
                                for span in item.spans
                            ],
                            arms=arms,
                        )
                    )

    await asyncio.gather(*(evaluate(group) for group in groups.values()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--persona", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--agentbench", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--count", type=int, default=120)
    parser.add_argument("--seed", default="best-memory-dev-v1")
    parser.add_argument("--budget", type=int, default=12000)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument(
        "--profile",
        choices=[
            "adjacent",
            "chronological",
            "model",
            "timeline",
            "dense",
            "hybrid",
            "windows",
            "notes",
            "batch-notes",
            "cross-encoder",
            "dense-cross-encoder",
            "neighborhood",
            "semantic-timeline",
            "chunked-timeline",
            "multi-span-timeline",
            "coverage-span-timeline",
            "contextual-timeline",
            "qwen-embedding-timeline",
            "focused",
            "consolidated-timeline",
            "source-projection-timeline",
        ],
        default="adjacent",
    )
    parser.add_argument("--reuse-baseline", type=Path)
    parser.add_argument("--limit", type=int, default=40)
    parser.add_argument("--embedding-dir", type=Path)
    parser.add_argument("--reranker-dir", type=Path)
    parser.add_argument("--exclude-panel", type=Path, action="append", default=[])
    parser.add_argument("--persona-split", choices=["benchmark", "val"], default="benchmark")
    parser.add_argument("--locomo-panel", type=Path)
    parser.add_argument("--frozen-panel", type=Path)
    parser.add_argument("--personas", type=int)
    parser.add_argument("--answer-thinking", action="store_true")
    parser.add_argument("--answer-max-tokens", type=int, default=256)
    parser.add_argument("--retrieval-thinking", action="store_true")
    parser.add_argument("--retrieval-max-tokens", type=int, default=256)
    args = parser.parse_args()
    api_key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")

    async def execute():
        async with AsyncOpenAI(
            base_url=args.base_url,
            api_key=api_key,
            timeout=180 if args.answer_thinking or args.retrieval_thinking else 120,
            max_retries=0,
        ) as client:
            model = OpenAIModel(
                client,
                args.model,
                max_tokens=256,
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
            )
            args.answer_model = OpenAIModel(
                client,
                args.model,
                max_tokens=args.answer_max_tokens,
                extra_body={"chat_template_kwargs": {"enable_thinking": args.answer_thinking}},
            )
            args.retrieval_model = OpenAIModel(
                client,
                args.model,
                max_tokens=args.retrieval_max_tokens,
                extra_body={"chat_template_kwargs": {"enable_thinking": args.retrieval_thinking}},
            )
            args.formation_model = OpenAIModel(
                client,
                args.model,
                max_tokens=4096,
                extra_body={
                    "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {"type": "json_object"},
                },
            )
            await run(args, model)

    asyncio.run(execute())


if __name__ == "__main__":
    main()
