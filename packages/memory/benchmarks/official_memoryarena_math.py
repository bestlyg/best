"""运行 MemoryArena 原生数学和物理推理 Agent、环境、MemoryClient 和评分器。"""

from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager, nullcontext
from functools import partial
from hashlib import sha256
import getpass
import importlib.util
from itertools import count
import json
import logging
import os
from pathlib import Path

from product_baseline import PRODUCT, evaluation, fingerprint
import socket
import subprocess
import sys
from tempfile import mkdtemp
from threading import Thread
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import patch

from openai import APIConnectionError, APIStatusError

from best_memory.plugins.retrieval.passages import BeforeSectionFilter, SectionBoundary
from auxiliary_models import AuxiliaryModels
from benchmark_env import execution_environment
import configured_candidate as candidate
from generation_gate import GenerationGate
from memoryarena_backend import TRAJECTORY_EPOCH, make_app, trajectory_timestamp
from onnx_embedding import LocalE5
from smoke import digest


UPSTREAM = "6cd9de14b71915e39ac742a20dc33785e14b6aab"
DATA_SHA = "ff5b0ad575847c7476a02d1e35661592a833bd0cff384cb54bc6f35b46de7803"
PHYSICS_DATA_SHA = "580862006af2ff2bfc8c5d2d2b9a60bf33a46cbb64f27d60a2bfe039aec61cf6"
DATA_REVISION = "da1a37c8b19280e18627ca01cf368195a5e1d92e"
PAPER_RESERVE_SHA = "4c2add398d7d98a4f05fa0cd18e193d19cf4805ade68154cab4bc5014e0da46f"
JUDGE_TIMEOUT = 180
JUDGE_RETRIES = 1
# 对同一裁判请求最多尝试两次，给 SDK 的 Retry-After 预留 60 秒。
ENVIRONMENT_TIMEOUT = 2 * JUDGE_TIMEOUT + 70
MEMORY_TIMEOUT = 300
ACTION_CHECKPOINT = "actions.json"
ADVANCED_CONTROL = "best-memory-advanced"
SDK_ARM = "best-memory-hybrid"


def freeze_panel(dataset: Path, panel_path: Path, seed: str, *, physics_dataset: Path | None = None):
    """以完整论文序列分隔开发和留出，保持官方序列内问题顺序。"""
    if digest(dataset) != DATA_SHA:
        raise ValueError("Unexpected MemoryArena dataset")
    papers = {str(row["id"]): row for row in (json.loads(line) for line in dataset.read_text().splitlines())}
    ordered = sorted(papers, key=lambda key: sha256(f"{seed}:{key}".encode()).digest())
    if len(ordered) != 40:
        raise ValueError("Unexpected paper count")
    panel = {"dataset_sha": DATA_SHA, "dataset_revision": DATA_REVISION, "seed": seed,
             "dev": ordered[:20], "holdout": ordered[20:]}
    if physics_dataset is not None:
        if digest(physics_dataset) != PHYSICS_DATA_SHA:
            raise ValueError("Unexpected MemoryArena physics dataset")
        physics = {str(row["id"]): row for row in map(json.loads, physics_dataset.read_bytes().splitlines())}
        names = {row["paper_name"].strip().casefold() for row in (*papers.values(), *physics.values())}
        if len(physics) != 20 or len(names) != 60:
            raise ValueError("Unexpected or overlapping formal reasoning papers")
        physics_order = sorted(physics, key=lambda key: sha256(f"{seed}:{key}".encode()).digest())
        papers.update({f"phys:{key}": row for key, row in physics.items()})
        panel["dev"].extend(f"phys:{key}" for key in physics_order[:10])
        panel["holdout"].extend(f"phys:{key}" for key in physics_order[10:])
        panel["physics_dataset_sha"] = PHYSICS_DATA_SHA
    counts = {name: sum(len(papers[key]["questions"]) for key in panel[name]) for name in ("dev", "holdout")}
    if min(counts.values()) < 100:
        raise ValueError("Insufficient independent questions")
    panel["questions"] = counts
    if panel_path.exists():
        if json.loads(panel_path.read_text()) != panel:
            raise ValueError("Frozen panel differs")
    else:
        panel_path.parent.mkdir(parents=True, exist_ok=True)
        panel_path.write_text(json.dumps(panel, indent=2) + "\n")
    return papers, panel


def sealed_paper_panel(path: Path, base: Path, panel, papers):
    """从已冻结的联合面板选择完整论文，不改变原序列与原始面板。"""
    raw = path.read_bytes()
    seal = sha256(raw).hexdigest()
    if seal != PAPER_RESERVE_SHA:
        raise ValueError("Unexpected sealed formal reasoning panel")
    reserve = json.loads(raw)
    order = reserve["order"]
    excluded = set(reserve["excluded"])
    if (reserve["base_panel_sha256"] != digest(base)
            or reserve["math_sha256"] != panel["dataset_sha"]
            or reserve["physics_sha256"] != panel.get("physics_dataset_sha")
            or not excluded < set(panel["holdout"])
            or order != [key for key in panel["holdout"] if key not in excluded]):
        raise ValueError("Sealed papers differ from the official panel and order")
    sessions = sum(len(papers[key]["questions"]) for key in order)
    if sessions != reserve["sessions"] or sessions < 100:
        raise ValueError("Expected at least 100 sessions from complete sealed papers")
    return dict(panel, holdout=order, questions=dict(panel["questions"], holdout=sessions),
                paper_reserve_sha256=seal)


def select_shard(panel, split, smoke, count, index):
    """按完整任务序列划分进程，保持同一冻结面板的确定性分配。"""
    selected = panel[split]
    if not 1 <= count <= len(selected) or not 0 <= index < count:
        raise ValueError("Invalid MemoryArena shard selection")
    if smoke and (split != "dev" or count != 1):
        raise ValueError("Smoke requires the unsharded development panel")
    return selected[:1] if smoke else selected[index::count]


@contextmanager
def serve(app):
    """只在远程回环接口启动原生环境或记忆后端。"""
    import uvicorn

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
    worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    worker.start()
    try:
        deadline = monotonic() + 30
        while not server.started:
            if not worker.is_alive() or monotonic() >= deadline:
                raise RuntimeError("Local evaluation server did not start")
            sleep(0.05)
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        worker.join(timeout=30)
        listener.close()


class NativeMemoryClient:
    """原生记忆方法的进程内客户端，保持官方存入和提示包装逻辑。"""

    def __init__(self, user_id, *, memory_type, **kwargs):
        self.memory = memory_type(user_id=user_id)

    def wrap_user_prompt(self, question):
        return self.memory.wrap_user_prompt(question)

    def add(self, chunk):
        self.memory.add_chunk(chunk)


def native_memory_client(upstream: Path, module: str, factory: str, *, format_timestamp=None, **options):
    """直接加载指定官方记忆实现，避免初始化无关的第三方记忆系统。"""
    spec = importlib.util.spec_from_file_location(
        f"memoryarena_native_{module}", upstream / "memory/memory_systems" / f"{module}.py",
    )
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    if format_timestamp is not None:
        loaded.time = SimpleNamespace(strftime=format_timestamp)
    return partial(NativeMemoryClient, memory_type=partial(getattr(loaded, factory), **options))


def native_long_context_client(upstream: Path, *, logical_timestamps=False):
    """装配原生长上下文基线。数学恢复时每条独立轨迹使用相同的事件时钟。"""
    if not logical_timestamps:
        return native_memory_client(upstream, "long_context", "LongContextMemorySystem")

    def create(*args, **kwargs):
        indices = count()
        client = native_memory_client(
            upstream, "long_context", "LongContextMemorySystem",
            format_timestamp=lambda fmt: trajectory_timestamp(next(indices)).strftime(fmt),
        )
        return client(*args, **kwargs)

    return create


EMPTY_STOP_RESPONSE = "EmptyStopResponse"
EMPTY_LENGTH_RESPONSE = "EmptyLengthResponse"


class GatewayChatClient:
    """保留原生 ChatCompletion 响应，适配宿主模型服务的输出预算与思考配置。"""

    def __init__(self, client, model, max_tokens, thinking, timeout=180, audit=None, receipt=None, generation_gate=None,
                 temperature=0, retry_empty_stop=False, retry_empty_length=False):
        self.client = client
        self.model = model
        self.max_tokens = max_tokens
        self.thinking = thinking
        self.timeout = timeout
        self.audit = audit
        self.receipt = receipt
        self.generation_gate = generation_gate
        self.temperature = temperature
        self.empty_response_retries = {
            reason: error for reason, error, enabled in (
                ("stop", EMPTY_STOP_RESPONSE, retry_empty_stop),
                ("length", EMPTY_LENGTH_RESPONSE, retry_empty_length),
            ) if enabled
        }
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, *, final_response=False, **kwargs):
        # 宿主对工具选择、推理工具和裁判分别指定固定输出预算，适配模型服务的 thinking token 消耗。
        kwargs.pop("max_completion_tokens", None)
        kwargs.pop("max_tokens", None)
        kwargs.pop("timeout", None)
        extra = dict(kwargs.pop("extra_body", None) or {})
        extra["chat_template_kwargs"] = {
            **extra.get("chat_template_kwargs", {}), "enable_thinking": self.thinking,
        }
        if self.audit is None:
            with self.generation_gate.request() if self.generation_gate else nullcontext():
                result = self.client.chat.completions.create(
                    **kwargs, max_tokens=self.max_tokens, timeout=self.timeout, extra_body=extra,
                )
        else:
            if kwargs["model"] != self.model or kwargs.get("temperature") != self.temperature:
                raise ValueError("Native task requested a different model or temperature")
            kwargs["top_p"] = 1
            record = {"model": kwargs["model"], "temperature": kwargs["temperature"], "top_p": 1,
                      "max_tokens": self.max_tokens, "thinking": self.thinking, "timeout_seconds": self.timeout,
                      "request_sha256": fingerprint([kwargs, self.max_tokens, extra])}
            if final_response:
                record["final_response"] = True
            for attempt in range(2):
                row = dict(record, attempt=attempt + 1, verified_response=False)
                started = monotonic()
                try:
                    with self.generation_gate.request() if self.generation_gate else nullcontext():
                        if self.generation_gate:
                            row["admission_ms"] = round((monotonic() - started) * 1000, 2)
                        result = self.client.chat.completions.create(
                            **kwargs, max_tokens=self.max_tokens, timeout=self.timeout, extra_body=extra,
                        )
                    row["response_model"] = result.model
                    row["verified_response"] = result.model == self.model and bool(result.choices)
                    if result.choices:
                        choice = result.choices[0]
                        row.update(finish_reason=choice.finish_reason,
                                   visible_chars=len((choice.message.content or "").strip()),
                                   tool_calls=len(choice.message.tool_calls or ()))
                        retry_error = self.empty_response_retries.get(choice.finish_reason)
                        if (retry_error and not final_response and row["verified_response"]
                                and not row["visible_chars"] and not row["tool_calls"]):
                            row["verified_response"] = False
                            row["error"] = retry_error
                    if attempt or row.get("error") not in self.empty_response_retries.values():
                        break
                except (APIConnectionError, APIStatusError) as error:
                    row["error"] = type(error).__name__
                    if isinstance(error, APIStatusError):
                        row["http_status"] = error.status_code
                    if attempt or (isinstance(error, APIStatusError) and error.status_code not in {502, 503, 504}):
                        raise
                finally:
                    row["elapsed_ms"] = round((monotonic() - started) * 1000, 2)
                    self.audit.append(row)
                    if self.receipt is not None:
                        with self.receipt.open("a", encoding="utf-8") as stream:
                            stream.write(json.dumps(row) + "\n")
                sleep(1)
        if result.model != self.model or not result.choices:
            raise ValueError("Unexpected model response")
        message = result.choices[0].message
        if not final_response and not ((message.content and message.content.strip()) or
                                       (kwargs.get("tools") and message.tool_calls)):
            raise RuntimeError(f"Model returned no content (finish_reason={result.choices[0].finish_reason})")
        return result


def read_paper_result(runner, cfg, key, count):
    """读取官方逐会话日志，基础设施异常不计为答错。"""
    path = Path(runner._get_paper_result_file(cfg, key))
    if not path.is_file():
        return []
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if len(rows) != count or [row["query_id"] for row in rows] != list(range(count)):
        raise ValueError("Official paper result is incomplete")
    return rows


def read_math_attempt(runner, cfg, key, count, attempt):
    """核验一次原生执行的完整序列和已记录的原生文件指纹。"""
    attempt_cfg = dict(cfg, output={"json_output_dir": attempt["directory"]})
    path = Path(runner._get_paper_result_file(attempt_cfg, key))
    checksum = digest(path) if path.is_file() else None
    try:
        logs = read_paper_result(runner, attempt_cfg, key, count)
    except (ValueError, KeyError):
        logs = []
    if not all(type(row.get("is_correct")) is bool and row.get("response") for row in logs):
        logs = []
    if attempt["status"] == "valid" and (not logs or attempt["sha256"] != checksum):
        raise ValueError("Committed mathematical attempt differs from native logs")
    if (action_sha := attempt.get("actions_sha256")) is not None:
        if digest(Path(attempt["directory"]) / ACTION_CHECKPOINT) != action_sha:
            raise ValueError("Mathematical action checkpoint fingerprint differs")
    return logs, checksum


class PaperActions:
    """在裁判调用前保存原生动作；重跑只复用提示完全一致的顺序前缀。"""

    def __init__(self, path, previous):
        self.path = path
        self.previous = json.loads(previous.read_text())["actions"] if previous and previous.is_file() else ()
        self.records = []
        self.replayed = 0

    def next_action(self, generate, agent, prompt):
        index = len(self.records)
        prompt_sha = sha256(prompt.encode()).hexdigest()
        prior = self.previous[index] if index < len(self.previous) else None
        if prior is not None and prior["prompt_sha256"] == prompt_sha:
            action = prior["action"]
            self.replayed += 1
        else:
            self.previous = ()
            action = generate(agent, prompt)
        answer = action.get("answer") if action["type"] == "final" else action.get("result")
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Native mathematical agent produced no answer")
        self.records.append({"prompt_sha256": prompt_sha, "action": action})
        save(self.path, {"actions": self.records})
        return action


def run_paper_arm(runner, cfg, key, tasks, attempts, checkpoint, *, start_memory=None):
    """复用整臂结果或精确匹配的动作前缀，重跑仍使用原生环境与评分器。"""
    root = Path(cfg["output"]["json_output_dir"]).resolve() / key / cfg["memory"]["memory_system_name"]
    prior = attempts[-1] if attempts else None
    previous_actions = None
    if prior is not None:
        previous_root = Path(prior["directory"]).resolve()
        if prior["status"] not in ("running", "valid", "invalid") or not previous_root.is_relative_to(root):
            raise ValueError("Invalid mathematical attempt checkpoint")
        previous_actions = previous_root / ACTION_CHECKPOINT
        logs, checksum = read_math_attempt(runner, cfg, key, len(tasks), prior)
        if prior["status"] != "invalid":
            prior.update(status="valid" if logs else "invalid", sha256=checksum)
            if previous_actions.is_file():
                prior["actions_sha256"] = digest(previous_actions)
            checkpoint()
            if logs:
                return logs
    import requests

    if start_memory is not None:
        cfg = dict(cfg, memory=dict(cfg["memory"], base_url=start_memory()))
    root.mkdir(parents=True, exist_ok=True)
    attempt = {"directory": mkdtemp(prefix="attempt-", dir=root), "status": "running"}
    attempts.append(attempt)
    checkpoint()
    actions = PaperActions(Path(attempt["directory"]) / ACTION_CHECKPOINT, previous_actions)
    native_act = runner.MathAgent.act
    native_environment = runner.EnvironmentClient

    def act(agent, prompt):
        return actions.next_action(native_act, agent, prompt)

    with requests.Session() as transport:
        env = None

        def open_environment(*args, **kwargs):
            nonlocal env
            # 裁判 SDK 重试自身的请求，外层 POST 重试会重复提交同一个有状态的环境步骤。
            env = native_environment(*args, session=transport, **kwargs)
            return env

        with patch.object(runner.MathAgent, "act", act), patch.object(runner, "EnvironmentClient", open_environment):
            try:
                runner.run_task_with_memory_and_env(
                    dict(cfg, output={"json_output_dir": attempt["directory"]}), tasks, key,
                )
            except Exception as error:
                attempt["error"] = type(error).__name__
                if env is not None:
                    try:
                        env.close()
                    except requests.RequestException as cleanup_error:
                        attempt["cleanup_error"] = type(cleanup_error).__name__
    if actions.path.is_file():
        attempt.update(actions_sha256=digest(actions.path), replayed_actions=actions.replayed)
        print("Native actions checkpointed", len(actions.records), "replayed", actions.replayed, flush=True)
    logs, checksum = read_math_attempt(runner, cfg, key, len(tasks), attempt)
    attempt.update(status="valid" if logs else "invalid", sha256=checksum)
    checkpoint()
    return logs


def paper_metrics(official_eval, logs, directory):
    """调用官方 progress score、最终 pass rate 与 pass@k 计算。"""
    logger = logging.getLogger("memoryarena.metrics")
    native = {key: ([dict(row, memory_context=row.get("memory_context") or "") for row in rows], len(rows))
              for key, rows in logs.items()}
    if not native:
        return None
    values = official_eval.get_passrate_at_k(native, logger=logger)
    directory.mkdir(parents=True, exist_ok=True)
    official_eval.print_result(*values, str(directory), logger=logger)
    return json.loads((directory / "all_results.json").read_text())


def reasoning_metrics(official_eval, logs, directory, *, combined):
    """混合轮次报告总分及各自的官方数学、物理指标。"""
    result = {name: paper_metrics(official_eval, rows, directory / f"paired-{name}")
              for name, rows in logs.items()}
    if combined:
        result["by_task"] = {}
        for task, is_physics in (("math", False), ("phys", True)):
            by_method = {name: {key: row for key, row in rows.items() if key.startswith("phys:") == is_physics}
                         for name, rows in logs.items()}
            result["by_task"][task] = {
                "jointly_valid": sum(len(row) for row in next(iter(by_method.values())).values()),
                "official_metrics": {name: paper_metrics(official_eval, rows, directory / task / f"paired-{name}")
                                     for name, rows in by_method.items()},
            }
    return result


def save(path: Path, payload):
    """保存已结算的完整论文配对。"""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
    temporary.replace(path)



def verify_reasoning_auxiliary(document):
    """独立校验共享辅助模型的配置和推理候选实际收件。"""
    protocol = document["protocol"]
    if "auxiliary_manifest" not in protocol:
        return
    root = Path(protocol["raw_logs"])
    raw = (root / "auxiliary-manifest.json").read_bytes()
    if (sha256(raw).hexdigest() != protocol["auxiliary_manifest"]
            or protocol["auxiliary_manifest"] != protocol["embedding"]
            or protocol["auxiliary_manifest"] != protocol["evaluation"]["config"]["host_embedding_sha256"]):
        raise ValueError("Formal reasoning auxiliary configuration differs from the frozen manifest")
    sdk_trace = (root / "sdk-deliveries.json").read_bytes()
    if sha256(sdk_trace).hexdigest() != document["sdk_delivery_sha256"]:
        raise ValueError("Formal reasoning SDK delivery trace differs from the receipt")
    trace = json.loads(sdk_trace)
    methods = {SDK_ARM, ADVANCED_CONTROL} if "advanced_control" in protocol else {SDK_ARM}
    if trace["protocol_sha256"] != fingerprint(protocol) or set(trace["auxiliary_audit"]) != methods:
        raise ValueError("Formal reasoning auxiliary receipts differ from the frozen SDK arms")
    spec = AuxiliaryModels(**json.loads(raw)["configuration"])
    has_history = any(row["jointly_valid"] and row["sessions"] > 1 for row in document["rows"])
    for method in methods:
        roles = spec.verified_roles(trace["auxiliary_audit"][method])
        if has_history and "embedding" not in roles:
            raise ValueError("Formal reasoning candidate lacks verified embedding receipts")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--physics-dataset", type=Path)
    parser.add_argument("--panel", required=True, type=Path)
    parser.add_argument("--paper-reserve", type=Path, help="Sealed paper-disjoint math and physics holdout")
    parser.add_argument("--seed", default="best-memory-arena-v1")
    parser.add_argument("--split", default="dev", choices=("dev", "holdout"))
    parser.add_argument("--freeze-only", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--base-url")
    parser.add_argument("--model")
    parser.add_argument("--embedding-dir", type=Path)
    parser.add_argument("--shared-auxiliary", action="store_true",
                        help="Use the frozen shared embedding and reranking manifest in --embedding-dir")
    parser.add_argument("--budget", type=int, default=48000)
    parser.add_argument("--limit", type=int, default=160)
    parser.add_argument("--memory-profile", choices=(PRODUCT, "hybrid", "hybrid-full-source", "hybrid-body"))
    candidate.arguments(parser)
    parser.add_argument("--compare-advanced", action="store_true", help="Compare a configured candidate to default Advanced")
    parser.add_argument("--memory-token-budget", type=int)
    parser.add_argument("--reasoning-thinking", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--reasoning-max-tokens", type=int, default=32768)
    parser.add_argument("--reasoning-timeout", type=int, default=900)
    parser.add_argument("--generation-gate", type=Path, help="Initialized shared Qwen generation gate")
    args = parser.parse_args()
    if not (args.memory_profile or args.candidate_preset or args.candidate_config or args.candidate_factory):
        args.candidate_preset = candidate.QWEN_PRESET.name
    selection = candidate.request(args)
    if args.shared_auxiliary and (not selection or not args.embedding_dir):
        parser.error("Shared auxiliary models require a configured SDK candidate and its manifest")
    if selection and args.memory_profile:
        parser.error("Configured SDK candidates cannot select a research memory profile")
    if args.candidate_preset == PRODUCT:
        if args.memory_profile not in (None, PRODUCT):
            parser.error("Recommended SDK cannot select a research memory profile")
        args.memory_profile = PRODUCT
    if args.compare_advanced and not selection:
        parser.error("--compare-advanced requires a configured SDK candidate")
    args.memory_profile = candidate.CONFIGURED if selection else args.memory_profile or "hybrid"
    control = ADVANCED_CONTROL if args.compare_advanced else "long_context"
    methods = (control, SDK_ARM)
    if args.paper_reserve and (args.split != "holdout" or not args.physics_dataset or args.smoke):
        parser.error("The sealed paper reserve requires the combined holdout panel")
    if args.reasoning_max_tokens < 1 or args.reasoning_timeout < 1:
        parser.error("Reasoning output budget and timeout must be positive")
    gate = None
    if args.generation_gate:
        gate = GenerationGate(args.generation_gate, max_wait_seconds=max(args.reasoning_timeout, JUDGE_TIMEOUT))
        try:
            if int((gate.directory / "limit").read_text()) <= 0:
                raise ValueError("Nonpositive generation limit")
        except (OSError, ValueError):
            parser.error("The shared generation gate requires a positive initialized limit")
    admission_wait = gate.max_wait_seconds if gate else 0
    environment_timeout = ENVIRONMENT_TIMEOUT + admission_wait
    memory_timeout = MEMORY_TIMEOUT + admission_wait
    papers, panel = freeze_panel(args.dataset, args.panel, args.seed, physics_dataset=args.physics_dataset)
    if args.paper_reserve:
        panel = sealed_paper_panel(args.paper_reserve, args.panel, panel, papers)
    if args.freeze_only:
        print(panel["questions"])
        return
    if not all((args.output, args.base_url, args.model, args.embedding_dir)):
        parser.error("Output, model endpoint, model and embedding directory required")
    selected = select_shard(panel, args.split, args.smoke, args.shard_count, args.shard_index)
    if args.smoke and args.physics_dataset:
        selected.append(next(key for key in panel["dev"] if key.startswith("phys:")))
    upstream = args.upstream.resolve()
    if subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip() != UPSTREAM:
        raise ValueError("Unexpected MemoryArena source version")
    if subprocess.check_output(["git", "-C", str(upstream), "diff", "--name-only"], text=True).strip():
        raise ValueError("Official source is modified")
    sys.path.insert(0, str(upstream))
    import run_math as runner
    import openai
    import formal_reasoning_env.llm_backend as reasoning_backend
    from env.env_server import app as env_app
    from env.env_systems.formal_reasoning_env import eval as official_eval
    from env.env_systems.formal_reasoning_env import llm_backend as judge_backend

    reference_client = native_long_context_client(upstream, logical_timestamps=True)
    # 原生 build_memory_entry 在任务和回答之后追加工具记录。只裁剪交付，写入与索引使用原文。
    section = "## Tool Calls Info: " if args.memory_profile == "hybrid-body" else None
    delivery_filters = (BeforeSectionFilter(SectionBoundary(section)),) if section else ()

    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")
    os.environ["OPENAI_API_KEY"] = key
    os.environ["OPENAI_BASE_URL"] = args.base_url
    logging.basicConfig(level=logging.ERROR)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    native_root = args.output.resolve().parent / f"{args.output.stem}-native-logs"
    native_root.mkdir(parents=True, exist_ok=True)
    auxiliary_manifest = native_root / "auxiliary-manifest.json" if args.shared_auxiliary else None
    if gate:
        gate.metrics = args.output.with_suffix(".generation.jsonl").resolve()
    protocol = {
        "evaluation": (candidate.evaluation(args, selection) if selection else
                       evaluation(args.memory_profile, args.model, args.embedding_dir, args.budget, args.limit,
                                  overrides=(args.memory_token_budget is not None,))),
        "upstream": UPSTREAM, "dataset": DATA_SHA, "panel": digest(args.panel),
        "split": args.split, "smoke": args.smoke, "papers": selected,
        "shard_count": args.shard_count, "shard_index": args.shard_index,
        "model": args.model, "endpoint": args.base_url, "environment": execution_environment(),
        "agent_temperature": 0.0, "judge_temperature": 1.0,
        "agent_max_tokens": 8192, "judge_max_tokens": 4096,
        "provider_runtime": {"tool_selection_thinking": False, "reasoning_thinking": args.reasoning_thinking,
                             "judge_thinking": False, "timeout": 180, "client_retries": 0,
                             "judge_timeout": JUDGE_TIMEOUT, "judge_retries": JUDGE_RETRIES,
                             "environment_timeout": environment_timeout, "environment_post_retries": 0,
                             "reasoning_max_tokens": args.reasoning_max_tokens,
                             "reasoning_timeout": args.reasoning_timeout},
        "budget": args.budget, "limit": args.limit, "reference_tokens": 120000,
        "memory_profile": args.memory_profile, "memory_token_budget": args.memory_token_budget,
        "delivery_before_section": section,
        "raw_logs": str(native_root), "harness_sha": digest(Path(__file__)), "attempt_log_version": 1,
        "action_checkpoint_version": 1,
        "memory_timestamps": {"epoch": TRAJECTORY_EPOCH.isoformat(), "seconds_per_observation": 1},
        "backend_sha": digest(Path(__file__).with_name("memoryarena_backend.py")),
        "embedding": digest(args.embedding_dir / "manifest.json"),
        "engine_sha": sha256("".join(digest(path) for path in sorted(
            (Path(__file__).resolve().parents[1] / "src/best_memory").rglob("*.py")
        )).encode()).hexdigest(),
    }
    if auxiliary_manifest is not None:
        protocol["auxiliary_manifest"] = protocol["embedding"]
    if gate:
        protocol["generation_gate"] = gate.identity
        protocol["provider_runtime"].update(generation_admission_timeout=admission_wait, memory_timeout=memory_timeout)
    if args.physics_dataset:
        protocol["physics_dataset"] = PHYSICS_DATA_SHA
    if args.paper_reserve:
        protocol["paper_reserve_sha256"] = panel["paper_reserve_sha256"]
    control_args = None
    if args.compare_advanced:
        control_args = argparse.Namespace(**{**vars(args), "candidate_preset": "advanced",
                                              "candidate_factory": None, "candidate_config": None})
        protocol["advanced_control"] = candidate.evaluation(control_args, candidate.request(control_args))
    rows = []
    if args.output.exists():
        previous = json.loads(args.output.read_text())
        if previous["protocol"] != protocol:
            raise ValueError("Checkpoint protocol differs")
        rows = previous["rows"]
        if [row["case"] for row in rows] != selected[:len(rows)]:
            raise ValueError("Unexpected paper prefix")
    elif any(native_root.iterdir()):
        raise ValueError("Native mathematical logs exist without a checkpoint")

    if auxiliary_manifest is not None:
        raw = (args.embedding_dir / "manifest.json").read_bytes()
        if sha256(raw).hexdigest() != protocol["auxiliary_manifest"]:
            raise ValueError("Formal reasoning auxiliary manifest changed during initialization")
        if auxiliary_manifest.exists():
            if auxiliary_manifest.read_bytes() != raw:
                raise ValueError("Formal reasoning auxiliary manifest changed during resume")
        else:
            with auxiliary_manifest.open("xb") as stream:
                stream.write(raw)

    def checkpoint():
        save(args.output, {"protocol": protocol, "rows": rows})

    if not args.output.exists():
        checkpoint()
    paired_logs = {name: {} for name in methods}
    timings = []
    product = args.memory_profile == PRODUCT
    embedding = None if auxiliary_manifest else LocalE5(args.embedding_dir, cache_queries=not (product or selection))
    sdk_trace = native_root / "sdk-deliveries.json"
    applications = {}
    trace = None
    prior_auxiliary = {}
    if selection:
        binding = fingerprint(protocol)
        sdk_methods = methods if control_args else (SDK_ARM,)
        trace = {"protocol_sha256": binding, "assemblies": {}, "deliveries": {name: {} for name in sdk_methods}}
        if sdk_trace.exists():
            trace = json.loads(sdk_trace.read_bytes())
            if trace["protocol_sha256"] != binding or set(trace["deliveries"]) != set(sdk_methods):
                raise ValueError("SDK delivery trace differs from the configured evaluation")
        if auxiliary_manifest is not None:
            prior_auxiliary = trace.get("auxiliary_audit", {name: [] for name in sdk_methods})
            if set(prior_auxiliary) != set(sdk_methods):
                raise ValueError("Auxiliary receipt trace differs from the configured evaluation")

    def capture_deliveries():
        for name in trace["deliveries"]:
            if assembly := applications[name].state.candidate_assembly:
                trace["assemblies"][name] = assembly
        if auxiliary_manifest is not None:
            trace["auxiliary_audit"] = {
                name: prior_auxiliary[name] + applications[name].state.auxiliary_audit
                for name in trace["deliveries"]
            }
        save(sdk_trace, trace)

    applications[SDK_ARM] = make_app(
        embedding=embedding, budget=args.budget, limit=args.limit, product=product, timings=timings,
        vector_project_matches=args.memory_profile == "hybrid", token_budget=args.memory_token_budget,
        logical_timestamps=True, delivery_filters=delivery_filters,
        configured=(args, selection, key) if selection else None,
        deliveries=trace["deliveries"][SDK_ARM] if trace else None,
        on_delivery=capture_deliveries if trace else None, generation_gate=gate,
        auxiliary_manifest=auxiliary_manifest,
    )
    if control_args:
        applications[control] = make_app(
            embedding=embedding, budget=args.budget, limit=args.limit, timings=timings,
            token_budget=args.memory_token_budget, logical_timestamps=True, method=control,
            configured=(control_args, candidate.request(control_args), key),
            deliveries=trace["deliveries"][control], on_delivery=capture_deliveries, generation_gate=gate,
            auxiliary_manifest=auxiliary_manifest,
        )
    if trace:
        for name, assembly in trace["assemblies"].items():
            applications[name].state.candidate_assembly = assembly
    native_step = runner.EnvironmentClient.step

    def step(client, *args, **kwargs):
        result = native_step(client, *args, **kwargs)
        if type(result.get("reward")) is not bool or not result["observation"].get("final"):
            raise ValueError("Native mathematical environment did not return a scored answer")
        print("Native session scored", result.get("reward"), flush=True)
        return result

    # 官方实际工具定义只公开 reasoning。拒绝未声明的 coding，避免执行模型生成的 Python。
    with openai.OpenAI(base_url=args.base_url, api_key=key, timeout=180, max_retries=0) as client, \
         patch.object(openai, "OpenAI", return_value=GatewayChatClient(
             client, args.model, 8192, False, generation_gate=gate)), \
         patch.object(reasoning_backend, "OpenAI", return_value=GatewayChatClient(
             client, args.model, args.reasoning_max_tokens, args.reasoning_thinking, args.reasoning_timeout,
             generation_gate=gate)), \
         patch.object(judge_backend, "OpenAI", return_value=GatewayChatClient(
             client.with_options(max_retries=JUDGE_RETRIES), args.model, 4096, False, JUDGE_TIMEOUT,
             generation_gate=gate)), \
         patch.object(runner.EnvironmentClient, "step", step), \
         patch.object(runner.MathAgent, "execute_code", return_value="Unknown tool"), \
         serve(env_app) as env_url, \
         ExitStack() as services:
        memory_urls = {}

        def start_memory(name):
            if name not in memory_urls:
                memory_urls[name] = services.enter_context(serve(applications[name]))
            return memory_urls[name]

        config = {
            "task_name": "math",
            "agent": {"model_name": args.model, "temperature": 0.0, "max_tokens": 8192,
                      "backend": "openai", "base_url": args.base_url},
            "memory": {"session_wise_memory": True, "judge_result_in_memory": False,
                       "timeout": memory_timeout},
            "env": {"env_name": "math", "base_url": env_url, "timeout": environment_timeout,
                    "env_config": {"model_name": args.model, "temperature": 1.0,
                                   "max_tokens": 4096, "backend": "openai", "base_url": args.base_url,
                                   "max_steps": 10}},
            "task_specific": {"max_steps": 10, "auto_eval_after_run": False},
            "output": {"json_output_dir": str(native_root)},
        }
        for index, case_id in enumerate(selected):
            paper = papers[case_id]
            paper_key = sha256(case_id.encode()).hexdigest()[:16]
            tasks = list(zip(paper["questions"], paper["answers"], paper["backgrounds"], strict=True))
            arms = {}
            if index == len(rows):
                rows.append({"case": case_id, "sessions": len(tasks), "jointly_valid": False,
                             "arms": {name: [] for name in methods}, "attempts": {name: [] for name in methods}})
            row = rows[index]
            # 保持每篇论文完整序列，不跨论文复用用户记忆。
            for name in (methods if panel[args.split].index(case_id) % 2 == 0 else methods[::-1]):
                cfg = dict(config, task_name="phys" if case_id.startswith("phys:") else "math",
                           memory=dict(config["memory"], memory_system_name=name, base_url=None))
                make_client = reference_client if name == "long_context" else runner.MemoryClient
                starter = partial(start_memory, name) if name in applications else None
                with patch.object(runner, "MemoryClient", make_client):
                    arms[name] = run_paper_arm(runner, cfg, paper_key, tasks, row["attempts"][name], checkpoint,
                                               start_memory=starter)
                if timings:
                    row.setdefault("recall_ms", []).extend(timings)
                    timings.clear()
                row["arms"][name] = [item["is_correct"] for item in arms[name]]
                checkpoint()
            row["jointly_valid"] = all(arms.values())
            if row["jointly_valid"]:
                for name in methods:
                    paired_logs[name][case_id] = arms[name]
            checkpoint()
            print(index + 1, "/", len(selected), "valid_sessions", sum(row["sessions"] for row in rows if row["jointly_valid"]), flush=True)
    metrics = reasoning_metrics(official_eval, paired_logs, native_root, combined=bool(args.physics_dataset))
    valid_sessions = sum(row["sessions"] for row in rows if row["jointly_valid"])
    result = {"protocol": protocol, "rows": rows, "official_metrics": metrics, "jointly_valid": valid_sessions}
    if trace:
        capture_deliveries()
        result.update(sdk_assemblies=trace["assemblies"], sdk_delivery_sha256=digest(sdk_trace))
    verify_reasoning_auxiliary(result)
    save(args.output, result)
    if not args.smoke and args.shard_count == 1 and valid_sessions < 100:
        raise RuntimeError("Fewer than 100 jointly valid formal reasoning sessions")
    if not args.smoke and args.shard_count == 1 and args.physics_dataset and \
       any(not item["jointly_valid"] for item in metrics["by_task"].values()):
        raise RuntimeError("Combined round requires valid math and physics papers")


if __name__ == "__main__":
    main()
