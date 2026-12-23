"""在固定问答面板中直接调用官方本地记忆产品 API 做配对比较。"""

from __future__ import annotations

import argparse
import asyncio
from collections import defaultdict
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib
from time import perf_counter
from uuid import uuid4

import httpx
from openai import AsyncOpenAI

from best_memory.openai_model import OpenAIModel
from compare import complete, panel
from benchmark_env import execution_environment
from smoke import digest, score_locomo


def budget_context(candidates, budget):
    """按产品的结果顺序保留完整证据，并去掉完全相同的正文。"""
    selected = []
    remaining = budget
    for text in dict.fromkeys(candidates):
        cost = len(text) + bool(selected)
        if cost <= remaining:
            selected.append(text)
            remaining -= cost
    return "\n".join(selected)


class EverOSMemory:
    """调用 v2 原生写入、刷新和检索接口；每个会话使用独立项目。"""

    def __init__(self, client, method, limit, budget):
        self.client = client
        self.scope = {"app_id": "best-memory-evaluation", "project_id": uuid4().hex}
        self.owners: dict[str, str] = {}
        self.method = method
        self.limit = limit
        self.budget = budget

    async def post(self, operation, body):
        response = await self.client.post(
            f"/api/v2/memory/{operation}", json={**self.scope, **body}
        )
        response.raise_for_status()
        return response.json()["data"]

    async def ingest(self, rows, start):
        sessions = defaultdict(list)
        for ordinal, (source_id, speaker, at, text) in enumerate(rows, start):
            role = "assistant" if speaker == "assistant" else "user"
            owner = (
                speaker
                if re.fullmatch(r"[A-Za-z0-9_-]{1,100}", speaker)
                else hashlib.sha256(speaker.encode()).hexdigest()
            )
            if role == "user":
                self.owners[owner] = speaker
            session = source_id.split(":", 1)[0] if ":" in source_id else f"history-{ordinal // 20}"
            timestamp = (
                int(at.timestamp() * 1000) + ordinal if at else 1735689600000 + ordinal * 1000
            )
            sessions[session].append(
                {
                    "sender_id": owner,
                    "sender_name": speaker,
                    "role": role,
                    "timestamp": timestamp,
                    "content": text,
                }
            )
        for session, messages in sessions.items():
            batch = []
            size = 0
            for message in messages:
                if batch and (len(batch) >= 20 or size + len(message["content"]) > 40000):
                    await self.post("add", {"session_id": session, "messages": batch})
                    batch, size = [], 0
                batch.append(message)
                size += len(message["content"])
            if batch:
                await self.post("add", {"session_id": session, "messages": batch})
            result = await self.post("flush", {"session_id": session})
            if result["status"] not in ("extracted", "no_extraction"):
                raise ValueError("Unexpected EverOS flush status")
        # 原生写入返回后，等待后台投影连续两次报告已追平。
        if sessions:
            stable = 0
            for _ in range(120):
                await asyncio.sleep(1)
                response = await self.client.get("/health")
                response.raise_for_status()
                state = response.json()["cascade"]
                if state["failed_permanent"]:
                    raise RuntimeError("EverOS index projection failed")
                stable = stable + 1 if state["healthy"] and not state["pending"] else 0
                if stable >= 2:
                    break
            else:
                raise TimeoutError("EverOS index projection did not catch up")

    async def search(self, query):
        profiles = []
        episodes = []
        for owner, speaker in self.owners.items():
            data = await self.post(
                "search",
                {
                    "user_id": owner,
                    "query": query,
                    "method": self.method,
                    "top_k": self.limit,
                    "include_profile": True,
                },
            )
            profiles.extend(
                f"{speaker}: {json.dumps(row['profile_data'], ensure_ascii=False)}"
                for row in data["profiles"]
            )
            for row in data["episodes"]:
                text = f"{row['timestamp']} {row['subject']}\n{row['episode']}"
                facts = "\n".join(fact["content"] for fact in row["atomic_facts"])
                episodes.append((row["score"], text + ("\n" + facts if facts else "")))
        candidates = profiles + [text for _, text in sorted(episodes, key=lambda item: -item[0])]
        return budget_context(candidates, self.budget)


class MemOSMemory:
    """使用官方 MemOS Product API，每个 case 使用独立用户及 cube。"""

    def __init__(self, client, method, limit, budget):
        self.client = client
        self.user = uuid4().hex
        self.method = method
        self.limit = limit
        self.budget = budget

    async def post(self, operation, body, message):
        response = await self.client.post(
            f"/product/{operation}", json={"user_id": self.user, "mem_cube_id": self.user, **body}
        )
        response.raise_for_status()
        result = response.json()
        if result["code"] != 200 or result["message"] != message:
            raise RuntimeError("MemOS operation failed")
        return result["data"]

    async def ingest(self, rows, start):
        from datetime import UTC, datetime

        sessions = defaultdict(list)
        for ordinal, (source_id, speaker, at, text) in enumerate(rows, start):
            role = "assistant" if speaker == "assistant" else "user"
            session = source_id.split(":", 1)[0] if ":" in source_id else f"history-{ordinal // 20}"
            time = at or datetime.fromtimestamp(1735689600 + ordinal, UTC)
            sessions[session].append(
                {"role": role, "name": speaker, "chat_time": time.isoformat(), "content": text}
            )
        for session, messages in sessions.items():
            batch = []
            size = 0
            for message in messages:
                if batch and (len(batch) >= 20 or size + len(message["content"]) > 40000):
                    await self.add(session, batch)
                    batch, size = [], 0
                batch.append(message)
                size += len(message["content"])
            if batch:
                await self.add(session, batch)

    async def add(self, session, messages):
        await self.post(
            "add",
            {
                "writable_cube_ids": [self.user],
                "session_id": session,
                "conversation_id": session,
                "async_mode": "sync",
                "messages": messages,
            },
            "Memory added successfully",
        )

    async def search(self, query):
        data = await self.post(
            "search",
            {
                "readable_cube_ids": [self.user],
                "query": query,
                "top_k": self.limit,
                "mode": self.method,
                "context_format": "mixed",
                "include_preference": True,
                "pref_top_k": 9,
                "relativity": 0,
                "search_tool_memory": False,
                "tool_mem_top_k": 0,
                "include_skill_memory": False,
                "skill_mem_top_k": 0,
            },
            "Search completed successfully",
        )
        candidates = [
            ("Preference: " if kind == "pref_mem" else "") + row["memory"]
            for kind in ("text_mem", "pref_mem")
            for bucket in data[kind]
            for row in bucket["memories"]
        ]
        if data["pref_note"]:
            candidates.append(data["pref_note"])
        return budget_context(candidates, self.budget)


async def run(args, key):
    baseline = json.loads(args.baseline.read_text())
    protocol = baseline["protocol"]
    tasks = list(panel(args))
    manifest = [{"bench": t[0], "case": t[1], "index": t[2], "category": t[3]} for t in tasks]
    expected = {
        "execution_environment": execution_environment(),
        "model_endpoint": args.base_url,
        "panel": manifest,
        "model": args.model,
        "seed": args.seed,
        "persona_split": args.persona_split,
        "persona_sha": digest(args.persona / "benchmark/text" / f"{args.persona_split}.csv"),
        "ledger_sha": digest(args.ledger),
        "locomo_sha": {
            p.name: digest(p)
            for p in sorted((args.agentbench / "data/locomo").glob("locomo*.json"))
        },
    }
    for name, value in expected.items():
        if protocol[name] != value:
            raise ValueError(f"Baseline differs: {name}")
    if (
        protocol["reasoned"]
        or protocol["answer_thinking"] != args.answer_thinking
        or protocol["answer_max_tokens"] != args.answer_max_tokens
    ):
        raise ValueError("Baseline answer protocol differs")
    originals = {(r["bench"], r["case"], r["index"]): r for r in baseline["rows"]}
    if len(originals) != len(tasks) or any(
        sum(
            r["bench"] == b and all(isinstance(a.get("correct"), bool) for a in r["arms"].values())
            for r in originals.values()
        )
        < min(100, args.count)
        for b in ("persona", "locomo")
    ):
        raise ValueError("Complete panel with sufficient valid baseline pairs required")
    async with httpx.AsyncClient(base_url=args.server_url, timeout=300, trust_env=False) as server:
        health = await server.get("/health")
        health.raise_for_status()
        state = health.json()
        if args.product == "everos":
            if (
                state["version"] != "1.8.0"
                or not state["capabilities"]["embed"]
                or not state["capabilities"]["rerank"]
            ):
                raise ValueError("Unexpected EverOS runtime")
            factory = EverOSMemory
            runtime = {
                "version": state["version"],
                "dependencies_sha": digest(args.upstream / "uv.lock"),
            }
        else:
            if state["service"] != "memos" or state["status"] != "healthy":
                raise ValueError("Unexpected MemOS runtime")
            factory = MemOSMemory
            runtime = {
                "version": tomllib.loads((args.upstream / "pyproject.toml").read_text())["project"][
                    "version"
                ],
                "api_version": state["version"],
                "dependencies_sha": digest(args.upstream / "docker/requirements.txt"),
                "worker_sha": digest(Path(__file__).with_name("memos_worker.py")),
                "relativity": 0,
                "context_format": "mixed",
                "preference_limit": 9,
            }
        protocol = {
            **protocol,
            "profile": f"{args.product}-oss",
            "environment_helper_sha": digest(Path(__file__).with_name("benchmark_env.py")),
            "product": args.product,
            "product_runtime": runtime,
            "product_commit": subprocess.check_output(
                ["git", "-C", str(args.upstream), "rev-parse", "HEAD"], text=True
            ).strip(),
            "product_method": args.method,
            "product_budget": args.budget,
            "product_limit": args.limit,
            "product_unsegmented_session_messages": 20,
            "product_embedding": json.loads((args.embedding_dir / "manifest.json").read_text()),
            "product_reranker": json.loads((args.reranker_dir / "manifest.json").read_text()),
            "product_server_sha": digest(Path(__file__).with_name("local_model_server.py")),
            "product_harness_sha": digest(Path(__file__)),
            "baseline_sha": digest(args.baseline),
        }
        rows = {}
        if args.output.exists():
            previous = json.loads(args.output.read_text())
            if previous["protocol"] != protocol:
                raise ValueError("Product checkpoint protocol differs")
            rows = {
                (r["bench"], r["case"], r["index"]): r
                for r in previous["rows"]
                if isinstance(r["arms"][args.product].get("correct"), bool)
            }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        groups = defaultdict(list)
        for task in tasks:
            if task[:3] not in rows:
                groups[task[:2]].append(task)
        async with AsyncOpenAI(
            base_url=args.base_url, api_key=key, timeout=180, max_retries=0
        ) as client:
            answer = OpenAIModel(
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
            for group in groups.values():
                group.sort(key=lambda row: len(row[5]))
                memory = factory(server, args.method, args.limit, args.budget)
                visible = ()
                formation_error = None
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
                    start = perf_counter()
                    if not formation_error:
                        try:
                            if tuple(history[: len(visible)]) != visible:
                                raise ValueError("History prefix differs")
                            await memory.ingest(history[len(visible) :], len(visible))
                            visible = tuple(history)
                        except Exception as exc:
                            formation_error = type(exc).__name__
                    formation_seconds = perf_counter() - start
                    arms = dict(originals[(bench, case, index)]["arms"])
                    if formation_error:
                        result = {"error": formation_error, "stage": "formation"}
                    else:
                        try:
                            start = perf_counter()
                            context = await memory.search(query)
                            recall_seconds = perf_counter() - start
                            prediction = await complete(
                                answer, system, f"Memories:\n\n{context}\n\n{suffix}"
                            )
                            result = {
                                "answer": prediction,
                                "recall_seconds": recall_seconds,
                                "context_chars": len(context),
                            }
                            if bench == "persona":
                                result["correct"] = prediction.strip().rstrip(".").upper() == gold
                            else:
                                result.update(
                                    await score_locomo(judge_model, judge, full, gold, prediction)
                                )
                        except Exception as exc:
                            result = {"error": type(exc).__name__, "stage": "recall_or_answer"}
                    arms[args.product] = result
                    rows[(bench, case, index)] = {
                        "bench": bench,
                        "case": case,
                        "index": index,
                        "category": category,
                        "formation_seconds": formation_seconds,
                        "arms": arms,
                    }
                    temporary = args.output.with_suffix(".tmp")
                    temporary.write_text(
                        json.dumps(
                            {"protocol": protocol, "rows": list(rows.values())},
                            ensure_ascii=False,
                            indent=2,
                        )
                    )
                    temporary.replace(args.output)
                    print(
                        len(rows),
                        "/",
                        len(tasks),
                        bench,
                        case,
                        index,
                        {k: a.get("correct", a.get("error")) for k, a in arms.items()},
                        flush=True,
                    )


def main():
    parser = argparse.ArgumentParser()
    for name in (
        "persona",
        "ledger",
        "agentbench",
        "output",
        "baseline",
        "upstream",
        "embedding-dir",
        "reranker-dir",
    ):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--product", required=True, choices=["everos", "memos"])
    parser.add_argument("--server-url", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--method")
    parser.add_argument("--count", type=int, default=120)
    parser.add_argument("--seed", default="best-memory-val-v1")
    parser.add_argument("--persona-split", default="val", choices=["val", "benchmark"])
    parser.add_argument("--personas", type=int)
    parser.add_argument("--locomo-panel", type=Path)
    parser.add_argument("--exclude-panel", type=Path, action="append", default=[])
    parser.add_argument("--budget", type=int, default=90000)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--answer-thinking", action="store_true")
    parser.add_argument("--answer-max-tokens", type=int, default=256)
    args = parser.parse_args()
    methods = ("agentic", "hybrid") if args.product == "everos" else ("fast", "fine", "mixture")
    args.method = args.method or methods[0]
    if args.method not in methods:
        parser.error("Unsupported method for selected product")
    if not 1 <= args.limit <= 100 or args.budget < 1:
        parser.error("limit must be 1..100 and budget positive")
    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")
    asyncio.run(run(args, key))


if __name__ == "__main__":
    main()
