"""直接运行官方 LoCoMo Task/Session/评分器，使用 MemoryMechanism 适配器。"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import getpass
import json
import logging
import os
from pathlib import Path

from product_baseline import PRODUCT, evaluation
import sys
from threading import Lock
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import patch

from openai import OpenAI

from agentmemorybench_adapter import AgentMemoryBenchMemory
from benchmark_env import execution_environment
from smoke import digest


class JudgeUnavailable(BaseException):
    """终止官方评分器的无限重试；该题标为无效。"""


class BoundedJudge:
    """将真实官方评分请求交给同一模型客户端，并限制故障重试时长。"""

    def __init__(self, client):
        self.client = client
        self.chat = SimpleNamespace(completions=self)
        self.started = monotonic()
        self.calls = 0

    def create(self, **kwargs):
        if self.calls >= 16 or monotonic() - self.started > 120:
            raise JudgeUnavailable("Judge retry budget exceeded")
        self.calls += 1
        return self.client.chat.completions.create(**kwargs)


class SyncModelAgent:
    """为官方 SessionWrapper 提供统一的真实生成模型。"""

    def __init__(self, client, body):
        self.client = client
        self.body = body

    def inference(self, history, tools=None):
        for attempt in range(3):
            try:
                response = self.client.chat.completions.create(messages=history, **self.body)
                if response.model != self.body["model"]:
                    raise ValueError("Unexpected response model")
                content = response.choices[0].message.content
                if not content:
                    raise ValueError("Model returned no content")
                return {"role": "assistant", "content": content}
            except Exception:
                if attempt == 2:
                    raise
                sleep(2**attempt)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--agentbench", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--count", type=int, default=120)
    parser.add_argument("--budget", type=int, default=90000)
    parser.add_argument("--limit", type=int, default=400)
    parser.add_argument("--seed", default="official-locomo-v1")
    parser.add_argument("--exclude", type=Path, action="append", default=[])
    parser.add_argument("--panel", type=Path)
    parser.add_argument("--embedding-dir", type=Path)
    parser.add_argument("--reranker-dir", type=Path)
    parser.add_argument("--memory-profile", choices=(PRODUCT, "hybrid", "hybrid-window", "hybrid-rerank"), default="hybrid")
    parser.add_argument("--answer-thinking", action="store_true")
    parser.add_argument("--answer-max-tokens", type=int, default=256)
    parser.add_argument("--concurrency", type=int, default=2)
    args = parser.parse_args()
    if args.memory_profile == "hybrid-rerank" and not (args.embedding_dir and args.reranker_dir):
        parser.error("Rerank profile requires --embedding-dir and --reranker-dir")
    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")
    upstream = args.agentbench.resolve()
    sys.path.insert(0, str(upstream))
    from src.runner.main import LocomoSessionWrapper
    from src.server.tasks.locomo import task as official

    logging.basicConfig(level=logging.ERROR)
    paths = sorted((upstream / "data/locomo").glob("locomo*.json"))
    excluded = {
        (r["case"], r["index"])
        for path in args.exclude
        for r in json.loads(path.read_text())["protocol"]["panel"]
        if r["bench"] == "locomo"
    }
    choices = []
    for path in paths:
        questions = json.loads(path.read_text())[0]["qa"]
        for index, question in enumerate(questions):
            if question["category"] in (1, 2, 3, 4) and (path.stem, index) not in excluded:
                choices.append((path.stem, index))
    choices.sort(key=lambda p: sha256(f"{args.seed}:{p[0]}:{p[1]}".encode()).digest())
    if args.panel:
        requested = json.loads(args.panel.read_text())["protocol"]
        if requested["locomo_sha"] != {path.name: digest(path) for path in paths}:
            raise ValueError("Panel fixtures differ")
        selected = [(r["case"], r["index"]) for r in requested["panel"] if r["bench"] == "locomo"]
        if len(set(selected)) != len(selected) or not set(selected) <= set(choices):
            raise ValueError("Invalid official panel")
    else:
        selected = choices[: args.count]
    if len(selected) != args.count:
        raise ValueError("Not enough independent questions")
    body = {
        "model": args.model,
        "temperature": 0,
        "max_tokens": args.answer_max_tokens,
        "extra_body": {"chat_template_kwargs": {"enable_thinking": args.answer_thinking}},
    }
    judge_body = dict(
        body, max_tokens=256, extra_body={"chat_template_kwargs": {"enable_thinking": False}}
    )
    protocol = {
        "evaluation": evaluation(args.memory_profile, args.model, args.embedding_dir, args.budget, args.limit, overrides=(args.reranker_dir,)),
        "execution_environment": execution_environment(),
        "environment_helper_sha": digest(Path(__file__).with_name("benchmark_env.py")),
        "model_endpoint": args.base_url,
        "model": args.model,
        "seed": args.seed,
        "budget": args.budget,
        "limit": args.limit,
        "memory_profile": args.memory_profile,
        "panel": [{"bench": "locomo", "case": case, "index": index} for case, index in selected],
        "locomo_sha": {path.name: digest(path) for path in paths},
        "official_task_sha": digest(Path(official.__file__)),
        "official_session_sha": digest(upstream / "src/runner/main.py"),
        "adapter_sha": digest(Path(__file__).with_name("agentmemorybench_adapter.py")),
        "harness_sha": digest(Path(__file__)),
        "answer_max_tokens": args.answer_max_tokens,
        "answer_thinking": args.answer_thinking,
        "embedding": json.loads((args.embedding_dir / "manifest.json").read_text())
        if args.embedding_dir
        else None,
        "reranker_manifest_sha": digest(args.reranker_dir / "manifest.json") if args.reranker_dir else None,
        "engine_tree_sha": sha256(
            "".join(
                digest(p)
                for p in sorted(
                    (Path(__file__).resolve().parents[1] / "src/best_memory").rglob("*.py")
                )
            ).encode()
        ).hexdigest(),
    }
    rows = {}
    if args.output.exists():
        previous = json.loads(args.output.read_text())
        if previous["protocol"] != protocol:
            raise ValueError("Checkpoint protocol differs")
        rows = {
            (r["case"], r["index"]): r
            for r in previous["rows"]
            if all(isinstance(a.get("correct"), bool) for a in r["arms"].values())
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    lock = Lock()

    def checkpoint(row):
        with lock:
            rows[(row["case"], row["index"])] = row
            temp = args.output.with_suffix(".tmp")
            temp.write_text(
                json.dumps(
                    {"protocol": protocol, "rows": list(rows.values())},
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n"
            )
            temp.replace(args.output)
            print(
                len(rows),
                "/",
                len(selected),
                row["case"],
                row["index"],
                {k: a.get("correct", a.get("error")) for k, a in row["arms"].items()},
                flush=True,
            )

    # 只注入运行时模型配置；调用官方 Task 及 Session 中原有的生成、评判逻辑。
    judge_config = {
        "url": args.base_url,
        "base_url": args.base_url,
        "api_key": key,
        "body": judge_body,
    }
    tasks = {}
    with patch.object(official, "load_evaluate_agent_config", return_value=judge_config):
        for path in paths:
            tasks[path.stem] = official.LocomoBaseTask(
                str(path), llm_judge_agent=args.model, name=path.stem
            )

    def evaluate(case):
        task = tasks[case]
        pending = [index for c, index in selected if c == case and (c, index) not in rows]
        if not pending:
            return

        def horizon(index):
            item = task.qa_list[index]
            visible = item.get("where_ground_truth") or (
                [item["where"]] if item.get("where") is not None else []
            )
            return max(map(int, visible)) if visible else 0

        pending.sort(key=horizon)
        memory = AgentMemoryBenchMemory(
            {"budget": args.budget, "limit": args.limit, "embedding_dir": args.embedding_dir,
             "profile": args.memory_profile, "reranker_dir": args.reranker_dir}
        )
        injected = set()
        client = OpenAI(
            base_url=args.base_url,
            api_key=key,
            timeout=180 if args.answer_thinking else 45,
            max_retries=0,
        )
        agent = SyncModelAgent(client, body)
        original_client = task.llm_judge_client
        try:
            for index in pending:
                for session in task.session_ids:
                    if session <= horizon(index) and session not in injected:
                        memory.update_memory(
                            case,
                            task.get_session_history(session),
                            {"type": "session_injection", "session_id": session},
                        )
                        injected.add(session)
                arms = {}
                for name, mechanism in (("best_memory", memory), ("full_context", None)):
                    start = monotonic()
                    task.llm_judge_client = BoundedJudge(client)
                    try:
                        session = LocomoSessionWrapper(
                            index, agent, mechanism, case, task, "online"
                        )
                        result = task.sync_start_sample(index, session).result
                        metrics = result["metrics"]
                        if result.get("predicted_answer") is None or metrics.get("llm_judge_error"):
                            raise ValueError(
                                "Official evaluator did not produce a valid answer and judge"
                            )
                        arms[name] = {
                            "recall_ms": memory.take_timings() if mechanism else [],
                            "answer": result["predicted_answer"],
                            "correct": bool(metrics["llm_score"]),
                            "f1": metrics["f1_score"],
                            "bleu": metrics["bleu_score"],
                            "seconds": monotonic() - start,
                        }
                    except (Exception, JudgeUnavailable) as exc:
                        arms[name] = {"error": type(exc).__name__}
                checkpoint(
                    {
                        "bench": "locomo",
                        "case": case,
                        "index": index,
                        "category": task.qa_list[index]["category"],
                        "arms": arms,
                    }
                )
        finally:
            memory.close()
            client.close()
            if original_client:
                original_client.close()

    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        list(pool.map(evaluate, sorted({case for case, _ in selected})))


if __name__ == "__main__":
    main()
