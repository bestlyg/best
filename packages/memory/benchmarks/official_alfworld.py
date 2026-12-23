"""调用 AgentMemoryBench 的官方 ALFWorld Task，评估在线记忆及场景隔离的冻结留出。"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from contextlib import ExitStack
import getpass
import hashlib
import json
import os
from pathlib import Path

import evaluation_tiers as tiers
import configured_candidate as candidate

from product_baseline import PRODUCT, evaluation, fingerprint
import subprocess
import sys
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import patch

from openai import AsyncOpenAI, OpenAI

from agentmemorybench_adapter import AgentMemoryBenchMemory, NativeSkillNudge, ReplayableFormationModel, TrajectoryModel
from benchmark_env import execution_environment
from benchmark_order import ARM_ORDER
from benchmark_online import messages_digest, read_checkpoint, save_checkpoint, task_feedback, task_orders
from best_memory.openai_model import OpenAIModel
from generation_gate import GenerationGate
from generation_transport import FORMATION_MAX_TOKENS, native_answer_generation, native_skill_generation
from native_stream_icl import NativeStreamICL, shared_stream_icl, stream_icl_protocol
from product_report import timings
from smoke import digest


SCENE_PANEL_SHA256 = "8e79afe118efe8b38dbcc03099d769da3ea5658b25abd23a3754d269b9a6dedf"
SCENE_PANEL_V2_SHA256 = "9722cd4617a9b97b460a8883a2a4e674c9dd399d475aa7151c3323d6b553c3cc"
FEEDBACK_PROTOCOL = "terminal-environment-reward-verified-actions-v2"


class ToolSession:
    """接入官方 Task 所使用的同步 Session 契约，并直接转发原生工具调用。"""

    def __init__(self, client, parameters, tools, memory, task_name, *, executor=None):
        self.client = client
        self.parameters = parameters
        self.tools = tools
        self.memory = memory
        self.task_name = task_name
        self.executor = executor
        self.history = []
        self.model_messages = []
        self.initial_messages_sha = None
        self.initial_memory_chars = None
        self.answer_calls = 0
        self.answer_tokens = Counter(reported_calls=0, prompt_tokens=0, completion_tokens=0)

    def inject(self, items):
        for item in items if isinstance(items, list) else [items]:
            row = getattr(item, "root", item)
            if isinstance(row, dict) and row.get("role") in ("system", "user", "assistant", "tool"):
                self.history.append(dict(row))
                if self.initial_messages_sha is not None:
                    self.model_messages.append(dict(row))

    async def action(self, *injection):
        """在原生异步 Task 中用宿主记忆所在的线程完成同步模型交互。"""
        return await asyncio.get_running_loop().run_in_executor(self.executor, self.sync_action, *injection)

    def sync_action(self, *injection):
        self.inject(list(injection))
        if self.initial_messages_sha is None:
            self.model_messages = [dict(row) for row in self.history]
            if self.memory is not None:
                self.model_messages = self.memory.use_memory(self.task_name, self.model_messages)
            self.initial_messages_sha = messages_digest(self.model_messages)
            self.initial_memory_chars = (
                sum(len(row["content"]) for row in self.model_messages if isinstance(row.get("content"), str))
                - sum(len(row["content"]) for row in self.history if isinstance(row.get("content"), str))
            )
        for attempt in range(3):
            try:
                self.answer_calls += 1
                response = self.client.chat.completions.create(
                    messages=self.model_messages, tools=self.tools, **self.parameters
                )
                usage = response.usage
                if usage is not None and type(usage.prompt_tokens) is int and type(usage.completion_tokens) is int:
                    self.answer_tokens.update(reported_calls=1, prompt_tokens=usage.prompt_tokens,
                                              completion_tokens=usage.completion_tokens)
                if response.model != self.parameters["model"]:
                    raise ValueError("Unexpected response model")
                message = response.choices[0].message.model_dump(exclude_none=True)
                # Chat Completions 响应的服务端附加字段不属于下一轮消息输入协议。
                message = {
                    key: message[key] for key in ("role", "content", "tool_calls") if key in message
                }
                self.inject(message)
                return SimpleNamespace(messages=[message])
            except Exception:
                if attempt == 2:
                    raise
                sleep(2**attempt)


class OfficialWorker:
    """管理隔离的 Python 3.9 官方任务进程。"""

    def __init__(self, command):
        self.process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        try:
            ready = self.receive()
            if ready["type"] != "ready":
                raise ValueError("Official worker failed to initialize")
            self.indices = ready["indices"]
        except BaseException:
            self.close()
            raise

    @staticmethod
    def container_command(image, split):
        """保留原始容器模式与只读宿主 Session 适配器。"""
        worker = Path(__file__).with_name("alfworld_worker.py").resolve()
        return ["docker", "run", "--rm", "-i", "--entrypoint", "python", "-v",
                f"{worker}:/eval/worker.py:ro", image, "/eval/worker.py", "/app", split]

    def send(self, value):
        self.process.stdin.write(json.dumps(value, ensure_ascii=False) + "\n")
        self.process.stdin.flush()

    def receive(self):
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("Official worker closed unexpectedly")
        return json.loads(line)

    def run(self, index, session):
        self.send({"type": "start", "index": index})
        while True:
            message = self.receive()
            session.inject(message["messages"])
            if message["type"] == "result":
                return message
            if message["type"] != "action":
                raise ValueError("Unexpected official worker message")
            try:
                output = session.sync_action()
            except Exception:
                self.send({"type": "abort"})
                response = self.receive()
                if response["type"] != "result":
                    raise ValueError("Official worker did not abort")
                raise
            self.send({"type": "action_result", "message": output.messages[0]})

    def close(self):
        if self.process.poll() is None:
            try:
                self.send({"type": "close"})
                self.process.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                self.process.terminate()
                self.process.wait(timeout=10)


def evaluate(worker, index, client, parameters, tools, memory, task_name):
    """每个配对样本重新创建官方环境；任务失败和基础设施故障分别记录。"""
    start = monotonic()
    previous_calls = 0
    answer_tokens = Counter()
    for attempt in range(3):
        session = ToolSession(client, parameters, tools, memory, task_name)
        try:
            execution = worker.run(index, session)
            result = execution["result"]
            if isinstance(result, dict) and result.get("result") in (0, 1):
                answer_tokens.update(session.answer_tokens)
                return {
                    "answer_calls": previous_calls + session.answer_calls,
                    "answer_tokens": dict(answer_tokens),
                    "correct": bool(result["result"]),
                    "status": execution["status"],
                    "environment_reward": execution["environment_reward"],
                    "steps": len(result.get("log", ())),
                    "seconds": monotonic() - start,
                    "native": result,
                    "initial_messages_sha": session.initial_messages_sha,
                    "initial_memory_chars": session.initial_memory_chars,
                    "history": session.history,
                }
        except Exception:
            if attempt == 2:
                raise
        previous_calls += session.answer_calls
        answer_tokens.update(session.answer_tokens)
        if attempt < 2:
            sleep(2**attempt)
    raise RuntimeError("Official interactive task did not return a valid result")


def answer_generation_report(rows, parameters):
    """核对逐臂动作模型收件，分别统计等待准入、HTTP 传输和用户整局耗时。"""
    expected = {"model": parameters["model"], "maximum_tokens": parameters["max_tokens"],
                "temperature": parameters["temperature"],
                "thinking": parameters["extra_body"]["chat_template_kwargs"]["enable_thinking"]}
    calls_by_arm, duration_by_arm = {}, {}
    for row in rows:
        for name, arm in row["arms"].items():
            calls = arm["answer_generation"]
            verified = sum(call["verified_response"] for call in calls)
            if (len(calls) != arm["answer_calls"] or not calls
                    or calls[0]["messages_sha"] != arm["initial_messages_sha"]
                    or verified < sum(message["role"] == "assistant" for message in arm["history"])
                    or any(any(call[key] != value for key, value in expected.items())
                           or call.get("response_model", expected["model"]) != expected["model"]
                           or (call["verified_response"] and call.get("response_model") != expected["model"])
                           for call in calls)):
                raise ValueError("ALFWorld action receipts differ from the frozen model or native trajectory")
            calls_by_arm.setdefault(name, []).extend(calls)
            duration_by_arm.setdefault(name, []).append(arm["seconds"] * 1000)
    return {
        name: {"requests": len(calls), "verified": sum(call["verified_response"] for call in calls),
               "queue_ms": timings([call["queue_ms"] for call in calls]),
               "http_ms": timings([call["http_ms"] for call in calls]),
               "failed_http_ms": timings([call["http_ms"] for call in calls if not call["verified_response"]]),
               "interaction_ms": timings(duration_by_arm[name])}
        for name, calls in calls_by_arm.items()
    }


def executed_tool_calls(arm):
    """将原生动作和工具返回对齐，仅以环境实际执行的命令作为回执。"""
    messages = arm["history"]
    turns = [message for message in messages if message["role"] == "assistant"]
    observations = [message for message in messages if message["role"] == "tool"]
    by_call = {message["tool_call_id"]: message["content"] for message in observations}
    if len(by_call) != len(observations):
        raise ValueError("Ambiguous ALFWorld tool observations")
    receipts = {}
    for step in arm["native"]["log"]:
        turn = step["round"]
        if type(turn) is not int or not 1 <= turn <= len(turns):
            raise ValueError("ALFWorld execution receipt is outside the recorded turns")
        call, = turns[turn - 1]["tool_calls"]
        call_id = call["id"]
        function = call["function"]
        arguments = json.loads(function["arguments"])
        actual = step["action"]
        if (call_id in receipts or call_id not in by_call or function["name"] != "take_action"
                or not isinstance(arguments, dict) or arguments.keys() != {"action"}
                or arguments["action"] != step["output"]
                or not isinstance(actual, str) or not actual.strip()
                or not by_call[call_id].startswith(step["observation"])):
            raise ValueError("ALFWorld execution receipt differs from the recorded tool exchange")
        receipts[call_id] = {
            "name": function["name"],
            "arguments": (function["arguments"] if actual == arguments["action"]
                          else json.dumps({"action": actual}, ensure_ascii=False, separators=(",", ":"))),
        }
    return receipts


def native_worker(python: Path, root: Path, upstream: Path, split: str):
    """核对原生 worker 的官方任务源码，并记录实际解释器、平台与依赖。"""
    for relative in (
        "src/server/tasks/alfworld/task.py",
        "src/server/tasks/alfworld/environment.py",
        "src/server/tasks/alfworld/utils.py",
        "src/server/tasks/alfworld/configs/base_config.yaml",
        "src/server/tasks/alfworld/prompts/alfworld_multiturn_plan_first.json",
        "configs/tasks/alfworld.yaml",
        f"data/alfworld/{split}.json",
    ):
        if digest(root / relative) != digest(upstream / relative):
            raise ValueError(f"Native worker official file differs: {relative}")
    environment = json.loads(subprocess.check_output([
        str(python), "-I", "-c",
        "import json, platform, importlib.metadata as md; "
        "print(json.dumps({'python': platform.python_version(), 'system': platform.system(), "
        "'architecture': platform.machine(), 'packages': sorted((d.metadata['Name'], d.version) "
        "for d in md.distributions())}))",
    ], text=True))
    if not environment["python"].startswith("3.9.") or environment["system"] != "Linux":
        raise ValueError("Native worker requires Linux Python 3.9")
    worker = Path(__file__).with_name("alfworld_worker.py").resolve()
    return [str(python), "-I", str(worker), str(root), split], {
        "environment": environment,
        "python_sha": digest(python),
    }


def order_tasks(indices, seed, count):
    """按固定种子冻结官方索引的在线任务顺序。"""
    return sorted(indices, key=lambda index: hashlib.sha256(f"{seed}:{index}".encode()).digest())[:count]


def alfworld_scenes(path: Path) -> list[str]:
    """按原生任务索引读取场景 ID，保持官方游戏文件顺序。"""
    return [
        Path(game).parts[2].rsplit("-", 1)[1]
        for group in json.loads(path.read_bytes()).values()
        for game in group
    ]


def load_scene_panel(path: Path, data_root: Path) -> tuple[list[int], str]:
    """将已封存的顺序和完整场景与实际官方索引重新核对。"""
    raw = path.read_bytes()
    manifest_sha = hashlib.sha256(raw).hexdigest()
    if manifest_sha not in (SCENE_PANEL_SHA256, SCENE_PANEL_V2_SHA256):
        raise ValueError("Unexpected ALFWorld scene panel digest")
    panel = json.loads(raw)
    catalogue = data_root / "train_valid.json"
    if panel["official_split"] != "train_valid" or panel["dataset_sha256"] != digest(catalogue):
        raise ValueError("ALFWorld scene panel does not match the official catalogue")
    scene_sizes = panel["scene_sizes"]
    available = {i: scene for i, scene in enumerate(alfworld_scenes(catalogue)) if scene in scene_sizes}
    selected = panel["indices"]
    if len(selected) < 100 or len(selected) != len(available) or set(selected) != available.keys():
        raise ValueError("ALFWorld scene panel must cover every game in the reserved scenes")
    return selected, manifest_sha


def load_alfworld_training(path: Path, protocol: dict, data_root: Path, *, scene_indices: list[int] | None = None):
    """验证训练回执的执行配置、完整样本及场景隔离。"""
    raw = path.read_bytes()
    training = read_checkpoint(raw)
    if training["pending"]:
        raise ValueError("ALFWorld training receipt has an unfinished game")
    train_path = data_root / "train_valid.json"
    scenes = alfworld_scenes(train_path)
    indices = order_tasks(range(len(scenes)), protocol["seed"], len(training["protocol"]["panel"]))
    if scene_indices is None:
        if protocol["split"] != "new_std" or "scene_panel_sha256" in protocol:
            raise ValueError("Frozen ALFWorld holdout requires its official split or sealed scene panel")
        train_scenes = set(scenes)
        test_scenes = set(alfworld_scenes(data_root / "new_std.json"))
    else:
        if (protocol["split"] != "train_valid"
                or protocol.get("scene_panel_sha256") not in (SCENE_PANEL_SHA256, SCENE_PANEL_V2_SHA256)
                or protocol["panel"] != [{"case": "alfworld", "index": index} for index in scene_indices]):
            raise ValueError("ALFWorld receipt differs from the sealed scene panel")
        train_scenes = {scenes[i] for i in indices}
        test_scenes = {scenes[i] for i in scene_indices}
    if train_scenes & test_scenes:
        raise ValueError("Training and holdout scenes overlap")
    official_sha = {name: value for name, value in protocol["official_sha"].items() if name != "new_std.json"}
    official_sha[train_path.name] = digest(train_path)
    expected = dict(protocol, mode="online", split="train_valid", official_sha=official_sha,
                    panel=[{"case": "alfworld", "index": index} for index in indices])
    expected.pop("scene_panel_sha256", None)
    rows = training["rows"]
    actual = dict(training["protocol"])
    assembly = None
    if expected.get("evaluation", {}).get("track") == "configured":
        selected = actual.get("screening", {})
        if scene_indices is None or selected.get("tier") != "dev-pool":
            raise ValueError("Configured ALFWorld holdout requires a sealed scene panel and the complete development pool")
        draw = SimpleNamespace(screen="dev-pool", rotation=selected["rotation"], split="train_valid",
                               session_order=False, reuse_control=None)
        tiers.sample(draw, "alfworld", indices, online=True)
        candidate.assembly_stats(training)
        assembly = actual.pop("candidate_assembly")
        recorded_assembly = expected.pop("candidate_assembly", assembly)
        if fingerprint(assembly) != fingerprint(recorded_assembly):
            raise ValueError("Configured ALFWorld holdout changed the training assembly")
        tiers.bind(draw, expected, protocol["baseline"])
    if actual != expected or [row["index"] for row in rows] != indices:
        raise ValueError("ALFWorld training receipt differs from the frozen protocol")
    if sum(set(row["arms"]) == {"best_memory", protocol["baseline"]}
           and all(type(arm["correct"]) is bool for arm in row["arms"].values()) for row in rows) < 100:
        raise ValueError("At least 100 jointly valid ALFWorld training games required")
    baseline_state = training["baseline_state"]
    if protocol["baseline"] != "no_memory" and baseline_state is None:
        raise ValueError("ALFWorld baseline state is missing from training receipt")
    return rows, baseline_state, hashlib.sha256(raw).hexdigest(), assembly


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--agentbench", required=True, type=Path)
    parser.add_argument("--assets-manifest", required=True, type=Path)
    worker_mode = parser.add_mutually_exclusive_group(required=True)
    worker_mode.add_argument("--worker-image")
    worker_mode.add_argument("--worker-python", type=Path)
    parser.add_argument("--worker-root", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--split", default="new_std")
    parser.add_argument("--seed", default="alfworld-online-v1")
    parser.add_argument("--count", type=int, default=109)
    parser.add_argument("--embedding-dir", type=Path)
    parser.add_argument("--shared-auxiliary", action="store_true")
    parser.add_argument("--generation-gate", type=Path)
    parser.add_argument("--budget", type=int, default=24000)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--baseline", choices=("no_memory", "skill_nudge", "stream_icl", "skill_nudge_stream_icl"),
                        default="no_memory")
    parser.add_argument("--stream-icl-model-dir", type=Path, help="Local encoder for the native streamICL control")
    parser.add_argument("--memory-profile", choices=(PRODUCT, candidate.CONFIGURED, "hybrid", "trajectory-feedback"),
                        default="hybrid")
    parser.add_argument("--formation-max-tokens", type=int)
    parser.add_argument("--training-receipt", type=Path)
    parser.add_argument("--scene-panel", type=Path, help="Evaluate a sealed subset of train_valid scenes")
    parser.add_argument("--allow-revisions", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--max-revision-target-chars", type=int)
    parser.add_argument("--max-support-chars", type=int, help="Body budget for additional formation evidence")
    parser.add_argument("--example-limit", type=int, default=0)
    parser.add_argument("--smoke", action="store_true")
    tiers.arguments(parser, online=True)
    candidate.arguments(parser)
    args = parser.parse_args()
    if args.formation_max_tokens is None:
        args.formation_max_tokens = FORMATION_MAX_TOKENS if args.shared_auxiliary else 4096
    if args.shared_auxiliary and args.formation_max_tokens != FORMATION_MAX_TOKENS:
        parser.error("Shared ALFWorld requires the same memory-model output limit as Advanced")
    uses_stream_icl = args.baseline in ("stream_icl", "skill_nudge_stream_icl")
    if args.shared_auxiliary:
        if args.stream_icl_model_dir is not None:
            parser.error("Shared streamICL uses the same auxiliary manifest as Advanced")
    elif uses_stream_icl != (args.stream_icl_model_dir is not None):
        parser.error("A local streamICL control requires --stream-icl-model-dir")
    selection = candidate.request(args)
    if bool(selection) != (args.memory_profile == candidate.CONFIGURED):
        parser.error("Configured ALFWorld profile requires a candidate assembly")
    if selection and (args.split != "train_valid" or not args.embedding_dir
                      or (not args.screen and not args.scene_panel)):
        parser.error("Configured ALFWorld candidates require host embedding and a development screen or sealed scene panel")
    if args.local_archive and (not args.screen or args.training_receipt or args.output.exists()):
        parser.error("A local ALFWorld archive requires a fresh development trajectory")
    if args.shared_auxiliary and (not selection or not args.local_archive or args.baseline == "no_memory"):
        parser.error("Shared auxiliary ALFWorld requires a persistent SDK candidate and a native memory control")
    if args.generation_gate and (not args.shared_auxiliary or not (args.generation_gate / "limit").is_file()):
        parser.error("An ALFWorld generation gate requires shared auxiliary and an initialized gate")
    gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    shared_manifest = args.embedding_dir / "manifest.json" if args.shared_auxiliary and uses_stream_icl else None
    stream_model = args.embedding_dir if shared_manifest else args.stream_icl_model_dir
    upstream = args.agentbench.resolve()
    scene_indices = None
    scene_panel_sha = None
    if args.scene_panel:
        if not args.training_receipt or args.split != "train_valid" or args.screen or args.smoke:
            parser.error("A sealed scene panel requires frozen training and the train_valid split")
        scene_indices, scene_panel_sha = load_scene_panel(args.scene_panel, upstream / "data/alfworld")
        if len(scene_indices) != args.count:
            parser.error("Run every game in the sealed scene panel")
    elif args.training_receipt and args.split != "new_std":
        parser.error("Frozen ALFWorld holdout requires the official new_std split or a sealed scene panel")
    live_feedback = args.memory_profile == "trajectory-feedback"
    if args.max_support_chars is not None and (not live_feedback or args.max_support_chars < 1):
        parser.error("Support budget requires trajectory feedback and a positive limit")
    if args.example_limit < 0 or (args.example_limit and not live_feedback):
        parser.error("Action examples require trajectory feedback and a nonnegative limit")
    if args.smoke:
        if args.count != 6 or args.split != "train_valid":
            parser.error("ALFWorld preflight requires six training games")
    elif args.count < 100:
        parser.error("A formal ALFWorld run requires at least 100 games")
    if args.max_revision_target_chars is not None and (
        not live_feedback or not args.allow_revisions or args.max_revision_target_chars < 1
    ):
        parser.error("Revision target size requires enabled feedback revisions and a positive limit")
    if not args.allow_revisions and not live_feedback:
        parser.error("Revision policy requires trajectory feedback")
    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")
    args.output = args.output.resolve()
    assets_sha = digest(args.assets_manifest)
    if args.worker_python:
        if not args.worker_root:
            parser.error("--worker-python requires --worker-root")
        command, native = native_worker(
            args.worker_python.absolute(), args.worker_root.resolve(), upstream, args.split
        )
        worker_environment = {"worker_native": native}
    else:
        if args.worker_root:
            parser.error("--worker-root requires --worker-python")
        command = OfficialWorker.container_command(args.worker_image, args.split)
        worker_environment = {"worker_image_id": subprocess.check_output(
            ["docker", "image", "inspect", args.worker_image, "--format", "{{.Id}}"], text=True
        ).strip()}
    import yaml

    task_root = upstream / "src/server/tasks/alfworld"
    config_path = upstream / "configs/tasks/alfworld.yaml"
    task_options = yaml.safe_load(config_path.read_text())["default"]["parameters"]
    task_name = "alfworld"
    tools = task_options["tools"]
    config = task_root / "configs/base_config.yaml"
    prompts = task_root / "prompts/alfworld_multiturn_plan_first.json"
    worker = OfficialWorker(command)
    try:
        indices = scene_indices if scene_indices is not None else order_tasks(worker.indices, args.seed, args.count)
        if scene_indices is not None and not set(scene_indices).issubset(worker.indices):
            raise ValueError("Native ALFWorld worker does not recognize the sealed indices")
        if len(indices) != args.count:
            raise ValueError("Not enough samples in selected official split")
        if args.screen:
            indices = tiers.sample(args, "alfworld", indices, online=True)
        parameters = {
            "model": args.model,
            "temperature": 0,
            "max_tokens": 256,
            "extra_body": {"chat_template_kwargs": {"enable_thinking": False}},
        }
        protocol = {
            "evaluation": (candidate.evaluation(args, selection) if selection
                           else evaluation(args.memory_profile, args.model, args.embedding_dir, args.budget, args.limit)),
            "execution_environment": execution_environment(),
            "environment_helper_sha": digest(Path(__file__).with_name("benchmark_env.py")),
            "model_endpoint": args.base_url,
            "bench": task_name,
            "mode": "frozen-holdout" if args.training_receipt else "online",
            "baseline": args.baseline,
            "max_support_chars": args.max_support_chars,
            "memory_profile": args.memory_profile, "smoke": args.smoke,
            "embedding": digest(args.embedding_dir / "manifest.json") if args.embedding_dir else None,
            "example_limit": args.example_limit, "include_related_support": True,
            "formation_max_tokens": args.formation_max_tokens if live_feedback else None,
            "allow_revisions": args.allow_revisions if live_feedback else None,
            "max_revision_target_chars": args.max_revision_target_chars,
            "model": args.model,
            "seed": args.seed,
            "arm_order": ARM_ORDER,
            "checkpoint_sha": digest(Path(__file__).with_name("benchmark_online.py")),
            "order_helper_sha": digest(Path(__file__).with_name("benchmark_order.py")),
            "split": args.split,
            "budget": args.budget,
            "limit": args.limit,
            "parameters": parameters,
            "panel": [{"case": task_name, "index": index} for index in indices],
            "assets_sha": assets_sha,
            **worker_environment,
            "worker_sha": digest(Path(__file__).with_name("alfworld_worker.py")),
            "engine_sha": hashlib.sha256(
                "".join(
                    digest(path)
                    for path in sorted(
                        (Path(__file__).resolve().parents[1] / "src/best_memory").rglob("*.py")
                    )
                ).encode()
            ).hexdigest(),
            "official_sha": {
                path.name: digest(path)
                for path in (
                    task_root / "task.py",
                    task_root / "environment.py",
                    task_root / "utils.py",
                    config,
                    prompts,
                    config_path,
                    upstream / f"data/alfworld/{args.split}.json",
                )
            },
            "harness_sha": digest(Path(__file__)),
            "answer_transport_sha": digest(Path(__file__).with_name("generation_transport.py")),
            "adapter_sha": digest(Path(__file__).with_name("agentmemorybench_adapter.py")),
        }
        if scene_indices is not None:
            protocol["scene_panel_sha256"] = scene_panel_sha
        if args.shared_auxiliary:
            protocol["auxiliary_manifest"] = protocol["embedding"]
            protocol["baseline_auxiliary_roles"] = ["embedding"] if uses_stream_icl else []
        if gate:
            protocol["generation_gate"] = gate.identity
        if selection:
            protocol["feedback_protocol"] = FEEDBACK_PROTOCOL
        if args.baseline != "no_memory":
            sys.path.insert(0, str(upstream))
        if uses_stream_icl:
            protocol["baseline_stream_icl"] = stream_icl_protocol(upstream, stream_model, shared_manifest=shared_manifest)
            protocol["baseline_feedback"] = "terminal-environment-reward-v1"
        if args.baseline in ("skill_nudge", "skill_nudge_stream_icl"):
            baseline_root = upstream / "memory/skill_nudge"
            protocol["baseline_assets"] = {name: digest(baseline_root / name) for name in (
                "skill_nudge.py", "skill_nudge.yaml", "prompts/selector.txt", "prompts/manager.txt",
            )}
            protocol["baseline_model_max_tokens"] = args.formation_max_tokens
            if args.baseline == "skill_nudge_stream_icl":
                protocol["baseline_skill_limits"] = {"skills": 3, "examples": 2}
        control = tiers.bind(args, protocol, args.baseline)
        baseline_state = None
        training_rows = None
        frozen_assembly = None
        if args.training_receipt:
            training_rows, baseline_state, protocol["training_sha"], frozen_assembly = load_alfworld_training(
                args.training_receipt, protocol, upstream / "data/alfworld", scene_indices=scene_indices,
            )
        rows = []
        pending = None
        prior_assembly = None
        if args.output.exists():
            previous = read_checkpoint(args.output.read_bytes())
            if selection:
                prior_assembly = previous["protocol"].pop("candidate_assembly")
            pending = previous["pending"]
            if previous["protocol"] != protocol:
                raise ValueError("Checkpoint protocol differs")
            rows = previous["rows"]
            if training_rows is None:
                baseline_state = previous["baseline_state"]
            elif previous["baseline_state"] != baseline_state:
                raise ValueError("Holdout baseline state differs from training")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        if gate:
            gate.metrics = args.output.with_suffix(".generation.jsonl")
        with ExitStack() as stack:
            replay_rows = rows if training_rows is None else training_rows
            formation = None
            measured = None
            trajectory_model = None
            if selection:
                formation_client = AsyncOpenAI(base_url=args.base_url, api_key=key, timeout=180, max_retries=0)
                if gate:
                    create_formation = formation_client.chat.completions.create

                    async def gated_formation(**kwargs):
                        async with gate.request_async():
                            return await create_formation(**kwargs)

                    stack.enter_context(patch.object(formation_client.chat.completions, "create", gated_formation))
                measured = candidate.MeasuredModel(formation_client, args.model)
                trajectory_model = TrajectoryModel(measured, [
                    item for row in replay_rows for item in row["formation_outputs"]
                ])
                formation = trajectory_model.formation
            elif live_feedback:
                formation_client = AsyncOpenAI(base_url=args.base_url, api_key=key, timeout=180, max_retries=2)
                formation = ReplayableFormationModel(OpenAIModel(
                    formation_client, args.model, max_tokens=args.formation_max_tokens,
                    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                ), [item for row in replay_rows for item in row["formation_outputs"]])
            memory = AgentMemoryBenchMemory({
                "session_order": args.session_order, "pairs": args.pair_events,
                "evidence_plugin": args.evidence_plugin,
                "budget": args.budget, "limit": args.limit,
                "max_support_chars": protocol["max_support_chars"],
                "embedding_dir": args.embedding_dir, "profile": args.memory_profile,
                "curator_model": trajectory_model if selection else formation,
                "candidate": (args, selection) if selection else None,
                "archive_task": task_name,
                "example_limit": args.example_limit, "include_related_support": protocol["include_related_support"],
                "allow_revisions": args.allow_revisions,
                "max_revision_target_chars": args.max_revision_target_chars,
            })
            stack.callback(memory.close)
            if formation is not None:
                stack.callback(lambda: memory.runner.run(formation_client.close()))
            if selection:
                assembly = json.loads(json.dumps(memory.candidate_assembly))
                if prior_assembly is not None and prior_assembly != assembly:
                    raise ValueError("Configured ALFWorld assembly changed on resume")
                if frozen_assembly is not None and frozen_assembly != assembly:
                    raise ValueError("Configured ALFWorld holdout changed the training assembly")
                protocol["candidate_assembly"] = assembly
            baseline = None
            skill_generation = []
            baseline_embeddings = stack.enter_context(shared_stream_icl(shared_manifest)) if shared_manifest else []
            if not control:
                if args.baseline == "stream_icl":
                    baseline = NativeStreamICL(upstream, stream_model, baseline_state)
                elif args.baseline != "no_memory":
                    baseline = NativeSkillNudge(upstream, args.model, args.base_url, key, args.formation_max_tokens,
                                                few_shot_model=stream_model)
                    if baseline_state is not None:
                        baseline.restore(baseline_state)
                if baseline is not None:
                    stack.callback(baseline.close)
            if args.shared_auxiliary and args.baseline != "stream_icl":
                skill_generation = stack.enter_context(native_skill_generation(args.base_url, args.model, gate))
            def remember_game(game):
                reward = game["environment_reward"] if selection else None
                executed = (executed_tool_calls(game)
                            if selection and memory.execution is not None and reward is not None else {})
                runs = memory.update_memory(task_name, game["history"], {} if selection else task_feedback(game),
                                            observed_reward=reward, executed_calls=executed)
                return runs, len(executed)

            for row in replay_rows:
                best = row["arms"]["best_memory"]
                if selection or args.memory_profile == PRODUCT or live_feedback or best["correct"]:
                    runs, counted = remember_game(best)
                    if selection and (runs != row["processor_runs"] or counted != row["execution_receipts"]):
                        raise ValueError("Configured ALFWorld replay changed processor output")
            if formation is not None:
                formation.finish_replay()
            client = stack.enter_context(OpenAI(base_url=args.base_url, api_key=key, timeout=60, max_retries=0))
            stores = {"best_memory": memory, args.baseline: baseline.memory if baseline else None}
            orders = task_orders(protocol)
            for index in indices[len(rows):]:
                if args.local_archive:
                    memory.set_archive_episode(index)
                # 两臂使用上一题完成后的记忆。中途恢复时只执行尚未取得原生结果的一臂。
                pending = pending or {"index": index, "arms": {}}
                arms = pending["arms"]
                for name in orders[index]:
                    if name == args.baseline and control:
                        arms[name] = control[index]["arms"][name]
                    elif name not in arms:
                        auxiliary_start = len(memory.auxiliary.audit) if memory.auxiliary else 0
                        skill_start = len(skill_generation)
                        baseline_start = len(baseline_embeddings)
                        with native_answer_generation(client, args.model, gate) as answer_generation:
                            arms[name] = evaluate(worker, index, client, parameters, tools, stores[name], task_name)
                        arms[name]["answer_generation"] = answer_generation
                        if name == "best_memory":
                            arms[name]["recall_ms"] = memory.take_timings()
                            if selection:
                                arms[name].update(memory.take_recall_usage())
                            if memory.auxiliary:
                                arms[name]["auxiliary_audit"] = memory.auxiliary.audit[auxiliary_start:]
                        elif args.shared_auxiliary:
                            arms[name]["memory_generation"] = skill_generation[skill_start:]
                            if shared_manifest:
                                events = baseline_embeddings[baseline_start:]
                                if any(not event["verified_response"] for event in events):
                                    raise ValueError("streamICL continued after a failed shared embedding request")
                                arms[name]["auxiliary_audit"] = events
                        save_checkpoint(args.output, protocol, rows, baseline_state, pending)
                best, reference = arms["best_memory"], arms[args.baseline]
                formation_start = len(formation.records) if formation is not None else 0
                before_formation = measured.calls if measured else 0
                processor_runs = []
                execution_receipts = 0
                preparation = {}
                auxiliary_start = len(memory.auxiliary.audit) if memory.auxiliary else 0
                skill_start = len(skill_generation)
                baseline_start = len(baseline_embeddings)
                # 在线轮次在两臂评分后发布记忆，留出从固定训练状态召回。
                if training_rows is None:
                    if selection or args.memory_profile == PRODUCT or live_feedback or best["correct"]:
                        updating = monotonic()
                        processor_runs, execution_receipts = remember_game(best)
                        preparation["update_ms"] = (monotonic() - updating) * 1000
                    if isinstance(baseline, NativeStreamICL):
                        baseline.update(task_name, reference)
                        baseline_state = baseline.snapshot()
                    elif baseline is not None and (
                        not (selection or uses_stream_icl) or reference["environment_reward"] is not None
                    ):
                        feedback = ({"status": reference["status"].rsplit(".", 1)[-1].lower().replace("_", " "),
                                     "reward": reference["environment_reward"]}
                                    if selection or uses_stream_icl else task_feedback(reference))
                        baseline.memory.update_memory(task_name, reference["history"], feedback)
                        baseline_state = baseline.snapshot()
                if memory.auxiliary:
                    preparation["formation_auxiliary_audit"] = memory.auxiliary.audit[auxiliary_start:]
                    preparation["baseline_formation_generation"] = skill_generation[skill_start:]
                if shared_manifest:
                    events = baseline_embeddings[baseline_start:]
                    if any(not event["verified_response"] or event.get("indexed") != 1 for event in events):
                        raise ValueError("streamICL continued after failed shared embedding formation")
                    preparation["baseline_formation_auxiliary_audit"] = events
                usage = ({"formation_calls": measured.calls - before_formation,
                          "processor_runs": processor_runs,
                          "execution_receipts": execution_receipts,
                          "recall_calls": best["recall_calls"]} if selection else {})
                rows.append({"index": index, "arms": arms, **usage, **preparation,
                             "formation_outputs": formation.records[formation_start:] if formation else []})
                pending = None
                save_checkpoint(args.output, protocol, rows, baseline_state)
                print(len(rows), "/", len(indices), index,
                      {name: arm["correct"] for name, arm in arms.items()}, flush=True)
    finally:
        worker.close()


if __name__ == "__main__":
    main()
