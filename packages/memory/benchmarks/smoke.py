"""官方数据快照上的小样对照。只读取历史和原问题建立记忆。"""

from __future__ import annotations

import argparse
import ast
import asyncio
import csv
import getpass
import hashlib
import json
import os
import random
import math
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from openai import AsyncOpenAI

from best_memory import AccessContext, Source, SourceRef, SpaceRef, WaitFor, create_memory
from best_memory.openai_model import OpenAIModel
from best_memory.plugins.retrieval.expansion import AdjacentSourceExpander

PERSONA_SYSTEM = """Choose the most appropriate response for the current user based on their conversation history.
Infer actual preferences from evidence, distinguish the user from other people, and respect changes and requests to forget.
Consider all four options, then return only the letter A, B, C, or D."""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_personas(
    root: Path,
    ledger: Path,
    count: int,
    seed: str = "smoke-v1",
    *,
    wide: bool = False,
    excluded_users: frozenset[str] = frozenset(),
    max_users: int | None = None,
    split: str = "benchmark",
):
    with (root / "benchmark/text" / f"{split}.csv").open(newline="", encoding="utf-8") as stream:
        grouped = defaultdict(list)
        for row in csv.DictReader(stream):
            grouped[row["persona_id"]].append(row)
    manifest = json.loads(ledger.read_text())
    users = sorted(
        (u for u in grouped if split != "val" or u in manifest),
        key=lambda user: hashlib.sha256((seed + ":" + user).encode()).digest(),
    )
    selected = []
    if wide:
        eligible_users = [u for u in users if u not in excluded_users]
        if max_users is not None:
            eligible_users = eligible_users[:max_users]
        pool = [(u, i, row) for u in eligible_users for i, row in enumerate(grouped[u])]
        pool.sort(key=lambda p: hashlib.sha256(f"{seed}:{p[0]}:{p[1]}".encode()).digest())
        selected = pool[:count]
    categories = set()
    for user in () if wide else users[:2]:
        rows = grouped[user]
        available = sorted(
            enumerate(rows), key=lambda p: hashlib.sha256(f"{user}:{p[0]}".encode()).digest()
        )
        for index, row in available:
            if len(selected) >= count:
                break
            if row["pref_type"] in categories:
                continue
            categories.add(row["pref_type"])
            selected.append((user, index, row))
    if not wide and len(selected) < count:
        for user in users[:2]:
            for index, row in enumerate(grouped[user]):
                if len(selected) >= count:
                    break
                if not any(u == user and i == index for u, i, _ in selected):
                    selected.append((user, index, row))
    for user in dict.fromkeys(u for u, _, _ in selected):
        entry = manifest[user]
        history_path = (root / entry["history"]).resolve()
        if (
            not history_path.is_relative_to(root.resolve())
            or digest(history_path) != entry["sha256"]
        ):
            raise ValueError("Persona history fingerprint mismatch")
        history = json.loads(history_path.read_text())["chat_history"]
        history = [
            (f"turn-{i}", row["role"], None, row["content"])
            for i, row in enumerate(history[1:], 1)
            if row["content"]
        ]
        questions = []
        for uid, index, row in selected:
            if uid != user:
                continue
            options = [row["correct_answer"], *ast.literal_eval(row["incorrect_answers"])]
            random.Random(f"personamem-v2/0/{user}/{index}").shuffle(options)
            if (
                hashlib.sha256(json.dumps(options, ensure_ascii=False).encode()).hexdigest()
                != entry["ordered_options_sha"][index]
            ):
                raise ValueError("Option order fingerprint mismatch")
            questions.append(
                (
                    index,
                    row["pref_type"],
                    ast.literal_eval(row["user_query"])["content"],
                    options,
                    "ABCD"[options.index(row["correct_answer"])],
                )
            )
        yield user, history, questions


def upstream_prompts(path):
    tree = ast.parse(path.read_text())
    result = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in {
                    "SYSTEM_PROMPT",
                    "ACCURACY_PROMPT",
                }:
                    result[target.id] = ast.literal_eval(node.value)
    return result


def read_locomo(path, count, seed: str = "smoke-v1"):
    case = json.loads(path.read_text())[0]
    convo = case["conversation"]
    histories = {}
    all_rows = []
    official = []
    for session in sorted(
        int(k[8:]) for k in convo if k.startswith("session_") and k[8:].isdigit()
    ):
        date = convo[f"session_{session}_date_time"]
        at = datetime.strptime(date, "%I:%M %p on %d %B, %Y").replace(tzinfo=UTC)
        official.append(f"--- Session {session} started at {date} ---")
        for message in convo[f"session_{session}"]:
            lines = [message["text"]]
            images = message.get("img_url") or []
            if isinstance(images, str):
                images = [images]
            if images:
                lines.append("  [images] " + ", ".join(str(item) for item in images))
            for field, label in (("blip_caption", "caption"), ("query", "query")):
                if value := str(message.get(field, "") or "").strip():
                    lines.append(f"  [{label}] {value}")
            text = "\n".join(lines)
            all_rows.append((message["dia_id"], message["speaker"], at, text))
            official.append(f"{message['speaker']}: {text}")
        histories[session] = (tuple(all_rows), "\n".join(official))
    selected = []
    categories = defaultdict(list)
    for i, q in enumerate(case["qa"]):
        if q["category"] in (1, 2, 3, 4):
            categories[q["category"]].append((i, q))
    for values in categories.values():
        values.sort(key=lambda p: hashlib.sha256(f"{seed}:{p[0]}".encode()).digest())
    for offset in range(count):
        for category in sorted(categories):
            if len(selected) < count and offset < len(categories[category]):
                selected.append(categories[category][offset])
    for index, q in selected:
        visible = q.get("where_ground_truth") or ([q["where"]] if q.get("where") else [])
        horizon = max(map(int, visible)) if visible else None
        yield index, q, *histories.get(horizon, ((), ""))


def formatted(rows):
    return "\n".join(
        f"{at.isoformat() + ' ' if at else ''}{speaker}: {text}" for _, speaker, at, text in rows
    )


def evidence_text(evidence):
    return "\n".join(
        f"{e.occurred_at.isoformat() + ' ' if e.occurred_at else ''}"
        f"{e.speaker}{' [subject: ' + e.subject + ']' if e.subject != e.speaker else ''}: {e.text}"
        for e in evidence
    )


async def ingest(engine, access, space, rows, *, wait_for=WaitFor.PUBLISHED):
    await engine.observe(
        access,
        space,
        [
            Source(
                SourceRef(space, "inline", source_id, "1"),
                {
                    "ordinal": i,
                    "session": source_id.split(":")[0] if ":" in source_id else "history",
                },
                speaker,
                at,
                text,
            )
            for i, (source_id, speaker, at, text) in enumerate(rows)
        ],
        wait_for=wait_for,
    )


async def answer_pair(model, system, suffix, best, baseline):
    outputs = {}
    for arm, context in (("best_memory", best), ("full_context", baseline)):
        start = perf_counter()
        try:
            prediction = await model.complete(system, f"Memories:\n\n{context}\n\n{suffix}")
            outputs[arm] = {"answer": prediction, "answer_seconds": perf_counter() - start}
        except Exception as exc:
            outputs[arm] = {"error": type(exc).__name__, "answer_seconds": perf_counter() - start}
    return outputs


def normalize_prediction(text):
    cleaned = str(text or "").strip()
    # 与 LoCoMo 官方评估器保持相同的最终答案提取行为。
    boxed = None
    for match in re.finditer(r"\\box(?:ed)?\{", cleaned):
        depth = 1
        start = match.end()
        end = start
        while end < len(cleaned):
            if cleaned[end] == "{":
                depth += 1
            elif cleaned[end] == "}":
                depth -= 1
                if depth == 0:
                    break
            end += 1
        boxed = cleaned[start:end].strip()
    if boxed is not None:
        return boxed
    if "final answer:" in cleaned.lower():
        cleaned = cleaned[cleaned.lower().index("final answer:") + len("final answer:") :].strip()
    if "</think>" in cleaned:
        cleaned = cleaned.split("</think>", 1)[1].strip()
    return cleaned


def lexical_scores(predicted, gold):
    def tokenize(text):
        return [token.lower() for token in re.findall(r"\w+|[^\w\s]", str(text))]

    pred, ref = tokenize(predicted), tokenize(gold)
    if not pred or not ref:
        return 0.0, 0.0
    overlap = sum((Counter(pred) & Counter(ref)).values())
    if not overlap:
        return 0.0, 0.0
    precision, recall = overlap / len(pred), overlap / len(ref)
    return 2 * precision * recall / (precision + recall), precision * min(
        1.0, math.exp(1.0 - len(ref) / len(pred))
    )


async def score_locomo(model, prompt_template, context, question, prediction):
    raw_gold = question["answer"]
    values = raw_gold if isinstance(raw_gold, list) else [raw_gold]
    golds = [
        str(value).strip() for value in values if value is not None and str(value).strip()
    ] or [""]
    pred = normalize_prediction(prediction)
    if pred in golds:
        return {"correct": True, "judge": "EXACT", "f1": 1.0, "bleu": 1.0}
    if not pred or not any(golds):
        return {"correct": False, "judge": "EMPTY", "f1": 0.0, "bleu": 0.0}
    results = []
    for gold in golds:
        prompt = prompt_template.format(
            session_context=context,
            question=question["question"],
            gold_answer=gold,
            predicted_answer=pred,
        )
        judged = await model.complete(
            "You are a helpful assistant designed to output JSON.", prompt
        )
        obj = json.loads(judged.removeprefix("```json").removesuffix("```").strip())
        label = obj["label"].upper()
        if label not in ("CORRECT", "WRONG"):
            raise ValueError("Invalid judge label")
        f1, bleu = lexical_scores(pred, gold)
        results.append({"correct": label == "CORRECT", "judge": label, "f1": f1, "bleu": bleu})
    return max(results, key=lambda row: (row["correct"], row["f1"], row["bleu"]))


async def run(args, model):
    output = {
        "model": model.model,
        "profile": f"in-memory FTS5 and episode reviewer; {args.profile}; no model distillation",
        "locomo_scoring": "official normalization and per-candidate judgment",
        "temperature": 0,
        "sampling": f"fixed {args.sample_seed} hash order",
        "rows": [],
        "persona_csv_sha256": digest(args.persona / "benchmark/text/benchmark.csv"),
        "persona_ledger_sha256": digest(args.ledger),
        "locomo_sha256": digest(args.agentbench / "data/locomo/locomo0.json"),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)

    def checkpoint(row):
        output["rows"].append(row)
        args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n")
        print(
            row["bench"],
            row["index"],
            {key: val.get("correct", val.get("error")) for key, val in row["arms"].items()},
            flush=True,
        )

    for user, history, questions in read_personas(
        args.persona, args.ledger, args.count, args.sample_seed
    ):
        space = SpaceRef("evaluation", "persona-" + user)
        access = AccessContext("evaluation", user, frozenset({space}), frozenset({space}))
        async with create_memory(formation=True) as memory:
            if args.profile == "adjacent":
                memory.recall_strategy.expanders = (AdjacentSourceExpander(memory.store),)
            start = perf_counter()
            await ingest(memory, access, space, history)
            ingest_seconds = perf_counter() - start
            for index, category, query, options, gold in questions:
                start = perf_counter()
                evidence = await memory.recall(access, query, args.budget, limit=40)
                recall_seconds = perf_counter() - start
                prompt = (
                    "Question: "
                    + query
                    + "\n"
                    + "\n".join(
                        f"{letter}. {option}"
                        for letter, option in zip("ABCD", options, strict=True)
                    )
                )
                arms = await answer_pair(
                    model, PERSONA_SYSTEM, prompt, evidence_text(evidence), formatted(history)
                )
                for v in arms.values():
                    v["correct"] = v.get("answer", "").strip().rstrip(".").upper() == gold
                checkpoint(
                    dict(
                        bench="personamem-v2",
                        case=user,
                        index=index,
                        category=category,
                        correct_letter=gold,
                        ingest_seconds=ingest_seconds,
                        recall_seconds=recall_seconds,
                        evidence_count=len(evidence),
                        arms=arms,
                    )
                )
    prompts = upstream_prompts(args.agentbench / "src/server/tasks/locomo/task.py")
    for index, question, history, full in read_locomo(
        args.agentbench / "data/locomo/locomo0.json", args.count, args.sample_seed
    ):
        space = SpaceRef("evaluation", "locomo")
        access = AccessContext("evaluation", "benchmark", frozenset({space}), frozenset({space}))
        async with create_memory(formation=True) as memory:
            if args.profile == "adjacent":
                memory.recall_strategy.expanders = (AdjacentSourceExpander(memory.store),)
            start = perf_counter()
            await ingest(memory, access, space, history)
            ingest_seconds = perf_counter() - start
            query = question["question"]
            start = perf_counter()
            evidence = await memory.recall(access, query, args.budget, limit=40)
            recall_seconds = perf_counter() - start
            arms = await answer_pair(
                model,
                prompts["SYSTEM_PROMPT"],
                f"Question: {query}\nAnswer:",
                evidence_text(evidence),
                full,
            )
            for v in arms.values():
                if "error" in v:
                    continue
                try:
                    v.update(
                        await score_locomo(
                            model, prompts["ACCURACY_PROMPT"], full, question, v["answer"]
                        )
                    )
                except Exception as exc:
                    v["judge_error"] = type(exc).__name__
            checkpoint(
                dict(
                    bench="agentmemorybench-locomo",
                    index=index,
                    category=question["category"],
                    ingest_seconds=ingest_seconds,
                    recall_seconds=recall_seconds,
                    evidence_count=len(evidence),
                    arms=arms,
                )
            )
    output["summary"] = {}
    for bench in set(r["bench"] for r in output["rows"]):
        rows = [r for r in output["rows"] if r["bench"] == bench]
        output["summary"][bench] = {
            arm: {
                "correct": sum(r["arms"][arm].get("correct") is True for r in rows),
                "scored": sum(
                    "correct" in r["arms"][arm] and "error" not in r["arms"][arm] for r in rows
                ),
                "total": len(rows),
            }
            for arm in ("best_memory", "full_context")
        }
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(output["summary"], ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--persona", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--agentbench", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--count", type=int, default=4)
    parser.add_argument("--budget", type=int, default=12000)
    parser.add_argument("--sample-seed", default="smoke-v1")
    parser.add_argument("--profile", choices=["default", "adjacent"], default="default")
    args = parser.parse_args()
    api_key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")

    async def execute():
        async with AsyncOpenAI(
            base_url=args.base_url, api_key=api_key, timeout=90, max_retries=0
        ) as client:
            model = OpenAIModel(
                client,
                args.model,
                max_tokens=256,
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
            )
            await run(args, model)

    asyncio.run(execute())


if __name__ == "__main__":
    main()
