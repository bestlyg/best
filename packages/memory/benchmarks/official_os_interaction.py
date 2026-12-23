"""在独占离线容器中调用 AgentMemoryBench 原生 Shell 任务和评分器。"""

from __future__ import annotations

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import getpass
from hashlib import sha256
from importlib.metadata import version
import json
import logging
import os
from pathlib import Path

import evaluation_tiers as tiers
import configured_candidate as candidate

from product_baseline import BUDGET, LIMIT, PRODUCT, evaluation
from shlex import quote
import subprocess
import sys
from time import monotonic
from unittest.mock import patch
from uuid import uuid4

from agentmemorybench_adapter import AgentMemoryBenchMemory, NativeSkillNudge, ReplayableFormationModel, TrajectoryModel
from benchmark_env import execution_environment
from best_memory.openai_model import OpenAIModel
from generation_gate import GenerationGate
from generation_transport import FORMATION_MAX_TOKENS, Gateway, native_answer_generation, native_skill_generation
from native_stream_icl import shared_stream_icl, stream_icl_protocol
from official_alfworld import ToolSession
from paired_round_report import paired
from prepare_agentbench_os_panel import ROOT, TRAINING, freeze_panel
from smoke import digest


IMAGES = {
    "default": "sha256:020df0d0dcad4a2ca8e99b90dd18d9cdb93197f595949c8c0b3a0de3e8a59865",
    "packages": "sha256:074d30031daa5cfef2d23138f7300b77cc67cb6b54039d545d75aa83ab9ef0cd",
    "ubuntu": "sha256:8921e4b11ce708cf5824206a014c6ca7fceb5b7d1bfdb73cdc06cf783ee31fbf",
}
TASK_NAME = "os-std"
ARMS = ("skill_nudge", "best_memory")


def offline_controller(delegation_type):
    """沿用官方持久 Shell，把容器限定在本机 Docker 的独占离线环境。"""
    from agentrl.worker.environment.docker import DockerEnvironmentController
    from aiohttp import ClientTimeout

    class OfflineDelegation(delegation_type):
        """只运行已核验的本地镜像，保留官方工作目录与资源约束。"""

        async def create_docker_container(self, attrs, subtype):
            attrs = await super().create_docker_container(attrs, subtype)
            attrs["Image"] = IMAGES[subtype]
            attrs["HostConfig"].update(NetworkMode="none", Privileged=False, PidsLimit=128,
                                       CapDrop=["NET_RAW", "MKNOD"], SecurityOpt=["no-new-privileges"])
            return attrs

    delegation = OfflineDelegation("unused")
    delegation.name = f"best-memory-os-{uuid4().hex}"

    class OfflineController(DockerEnvironmentController):
        """容器没有服务地址，操作与评分均经原生 Docker exec。"""

        async def get_container_url(self, containers, subtype):
            return ""

        async def execute_command(self, environment_id, command, timeout=30):
            # 新版 aiodocker 的 exec stream 接收 aiohttp 的超时对象。
            return await super().execute_command(environment_id, command, timeout=ClientTimeout(total=timeout))

        async def execute_shell(self, environment_id, command, timeout=30):
            # Docker exec 帧可以同时承载回显和结果，按完整的随机结束标记读取同一个 Bash。
            stream = self._shells.get(environment_id)
            async with asyncio.timeout(timeout):
                if stream is None:
                    shell = await self._docker_call(
                        lambda client: client.containers.container(environment_id).exec(
                            ["/bin/bash", "--login"], stdin=True, tty=False
                        ), "start isolated shell", retry=False,
                    )
                    stream = shell.start(detach=False)
                    self._shells[environment_id] = stream
                    await stream._init()
                nonce = uuid4().hex
                marker = f"\n{nonce}\n".encode()
                await stream.write_in(f"eval -- {quote(command)}\nprintf '\\n%s\\n' {nonce}\n".encode())
                output = bytearray()
                tail = b""
                while (message := await stream.read_out()) is not None:
                    data = tail + message.data
                    end = data.find(marker)
                    if end >= 0:
                        output.extend(data[:end][:65536 - len(output)])
                        return bytes(output)
                    boundary = max(0, len(data) - len(marker) + 1)
                    output.extend(data[:boundary][:65536 - len(output)])
                    tail = data[boundary:]
            raise RuntimeError("Native shell exited without a complete turn response")

        async def background_task(self):
            # 本运行器串行分配，官方 Task 在每臂 finally 释放独占环境。
            return

    return OfflineController(delegation, {"url": "unix:///var/run/docker.sock"}, "none", "local")


async def close_controller(controller):
    """回收本次运行的 Docker 客户端和独有标签内的容器。"""
    try:
        for session_id in tuple(controller.state.sessions):
            await controller.end_session(session_id)
    finally:
        try:
            await controller._clean_containers()
        finally:
            await controller._reset_client()


def load_tasks(official, controller, upstream, options, files):
    """使用原生配置解析器建立稳定的文件内任务身份。"""
    file_opts = []
    for filename, fingerprint in files.items():
        path = upstream / filename
        if digest(path) != fingerprint:
            raise ValueError("Shell fixture file differs from the frozen panel")
        group = "7" if filename == TRAINING else path.parent.name
        file_opts.append({"problem_file": str(path), "script_dir": str(upstream / ROOT / "scripts" / group),
                          "index_prefix": f"{group}-"})
    with patch.object(official, "create_controller", return_value=controller):
        task = official.OSInteraction(name=TASK_NAME, concurrency=1, env_options={},
                                      data_config={"files": file_opts}, docker_config=options["docker_config"],
                                      round_limit=options["round_limit"], tools=options["tools"])
    offsets = {filename: 0 for filename in files}
    indices = {}
    for index, item in task.problem_configs.items():
        filename = str(Path(item["file"]).relative_to(upstream))
        indices[f"{filename}:{offsets[filename]}"] = index
        offsets[filename] += 1
    if any(item["config"].image not in IMAGES for item in task.problem_configs.values()):
        raise ValueError("Unknown native shell image")
    return task, indices


class ShellToolSession(ToolSession):
    """Shell 官方任务逐轮报告执行反馈，最后一条对应任务结束。"""

    environment_reward = None

    def inject(self, items):
        from agentrl.worker.typings import RewardHistoryItem

        for item in items if isinstance(items, list) else [items]:
            if isinstance(item, RewardHistoryItem):
                self.environment_reward = item.reward
        super().inject(items)


def evaluate(runtime, task, index, client, parameters, memory, executor):
    """直接调用官方判题。容器和模型故障保留为无效配对。"""
    from agentrl.worker.typings import SampleStatus

    session = ShellToolSession(client, parameters, task.tools, memory, TASK_NAME, executor=executor)
    start = monotonic()
    result = runtime.run(task.start_sample(index, session))
    correct = None
    if result.status == SampleStatus.TASK_LIMIT_REACHED:
        correct = False
    elif result.status == SampleStatus.COMPLETED and type(result.result.get("result")) is bool:
        correct = result.result["result"]
    if correct is not None and session.environment_reward != int(correct):
        raise ValueError("Shell terminal reward differs from the official score")
    return {"answer_calls": session.answer_calls, "correct": correct, "status": result.status.value, "seconds": monotonic() - start,
            "initial_messages_sha": session.initial_messages_sha,
            "initial_memory_chars": session.initial_memory_chars, "answer_tokens": dict(session.answer_tokens),
            "environment_reward": session.environment_reward,
            "steps": sum(row.get("role") == "assistant" for row in session.history)}, session.history


def save_receipt(path: Path, protocol, rows, baseline_state):
    """原子保存每道题的两臂结果，轨迹可用于恢复在线状态。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"protocol": protocol, "rows": rows,
                                     "baseline_state": baseline_state}, ensure_ascii=False))
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agentbench", type=Path, required=True)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--split", choices=("dev", "holdout"), default="dev")
    parser.add_argument("--training-receipt", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--memory-profile", choices=(PRODUCT, candidate.CONFIGURED, "trajectory-feedback"),
                        default="trajectory-feedback")
    parser.add_argument("--embedding-dir", type=Path)
    parser.add_argument("--shared-auxiliary", action="store_true")
    parser.add_argument("--generation-gate", type=Path)
    tiers.arguments(parser, online=True)
    candidate.arguments(parser)
    args = parser.parse_args()
    selection = candidate.request(args)
    if bool(selection) != (args.memory_profile == candidate.CONFIGURED):
        parser.error("Configured shell profile requires a candidate assembly")
    if selection and (not args.screen or args.split != "dev" or not args.embedding_dir):
        parser.error("Configured shell candidates require an online development screen and host embedding")
    if args.local_archive and (not selection or args.output.exists()):
        parser.error("A local Shell archive requires a fresh SDK development trajectory")
    if args.shared_auxiliary and not args.local_archive:
        parser.error("Shared Shell evaluation requires a persistent SDK candidate")
    if args.generation_gate and (not args.shared_auxiliary or not (args.generation_gate / "limit").is_file()):
        parser.error("A Shell generation gate requires shared auxiliary and an initialized gate")
    gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    shared_manifest = args.embedding_dir / "manifest.json" if args.shared_auxiliary else None
    arm_names = ("skill_nudge_stream_icl", ARMS[1]) if shared_manifest else ARMS
    product = args.memory_profile == PRODUCT
    if args.embedding_dir and not (product or selection):
        parser.error("Embedding assets require the product profile")
    budget, limit = (BUDGET, LIMIT) if product or selection else (24000, 30)
    args.budget, args.limit = budget, limit
    if args.split == "holdout" and (args.smoke or args.training_receipt is None):
        parser.error("Holdout requires a completed development receipt")
    upstream = args.agentbench.resolve()
    panel = freeze_panel(upstream, args.panel, json.loads(args.panel.read_bytes())["seed"])
    for image in IMAGES.values():
        metadata = json.loads(subprocess.check_output(["docker", "image", "inspect", image], text=True))[0]
        if metadata["Id"] != image or metadata["Config"].get("Volumes"):
            raise ValueError("Shell fixture image must be pinned locally without volumes")
    sys.path.insert(0, str(upstream))
    import yaml
    from agentrl.worker.environment import docker as docker_runtime
    from openai import AsyncOpenAI, OpenAI
    from src.server.tasks.os_interaction import task as official

    config = upstream / "configs/tasks/os.yaml"
    options = yaml.safe_load(config.read_bytes())["default"]["parameters"]
    parameters = {"model": args.model, "temperature": 0, "max_tokens": 8192,
                  "extra_body": {"chat_template_kwargs": {"enable_thinking": True}}}
    task_ids = panel[args.split][:6] if args.smoke else panel[args.split]
    if args.screen:
        task_ids = tiers.sample(args, "os", task_ids, online=True)
    protocol = {
        "evaluation": (candidate.evaluation(args, selection) if selection
                       else evaluation(args.memory_profile, args.model, args.embedding_dir, budget, limit)),
        "bench": TASK_NAME, "upstream": panel["upstream"], "environment": execution_environment(),
        "agentrl_docker_sha": digest(Path(docker_runtime.__file__)),
        "docker_dependencies": {name: version(name) for name in ("aiodocker", "aiohttp")},
        "split": args.split, "smoke": args.smoke, "panel": task_ids,
        "panel_sha": digest(args.panel), "model": parameters, "base_url": args.base_url,
        "images": IMAGES, "memory_profile": args.memory_profile, "baseline": arm_names[0],
        "budget": budget, "limit": limit, "formation_max_tokens": None if product or selection else 4096,
        "baseline_model_max_tokens": FORMATION_MAX_TOKENS if shared_manifest else 4096,
        "official_sha": {path.name: digest(path) for path in (config, Path(official.__file__),
                                                           Path(official.__file__).with_name("environment.py"))},
        "harness_sha": digest(Path(__file__)),
        "adapters": {name: digest(Path(__file__).with_name(name)) for name in (
            "agentmemorybench_adapter.py", "official_dbbench.py", "official_alfworld.py")},
        "baseline_assets": {name: digest(upstream / "memory/skill_nudge" / name) for name in (
            "skill_nudge.py", "skill_nudge.yaml", "prompts/selector.txt", "prompts/manager.txt")},
        "engine_sha": sha256("".join(digest(path) for path in sorted(
            (Path(__file__).resolve().parents[1] / "src/best_memory").rglob("*.py")
        )).encode()).hexdigest(),
    }
    if shared_manifest:
        protocol.update(auxiliary_manifest=digest(shared_manifest), baseline_auxiliary_roles=["embedding"],
                        baseline_skill_limits={"skills": 3, "examples": 2},
                        feedback_protocol="terminal-environment-reward-v1",
                        baseline_stream_icl=stream_icl_protocol(upstream, shared_manifest.parent,
                                                               shared_manifest=shared_manifest))
    if gate:
        protocol["generation_gate"] = gate.identity
    control = tiers.bind(args, protocol, arm_names[0])
    training_rows = []
    baseline_state = None
    if args.split == "holdout":
        training = json.loads(args.training_receipt.read_bytes())
        training_rows = training["rows"]
        if training["protocol"] != dict(protocol, split="dev", panel=panel["dev"]) or \
           [row["index"] for row in training_rows] != panel["dev"]:
            raise ValueError("Shell training receipt differs from the complete development protocol")
        if sum(set(row["arms"]) == set(arm_names) and all(type(a["correct"]) is bool for a in row["arms"].values())
               for row in training_rows) < 100:
            raise ValueError("At least 100 jointly valid shell development pairs required")
        baseline_state = training["baseline_state"]
        protocol["training_sha"] = digest(args.training_receipt)
    rows = []
    prior_assembly = None
    if args.output.exists():
        saved = json.loads(args.output.read_bytes())
        if selection:
            prior_assembly = saved["protocol"].pop("candidate_assembly")
        rows = saved["rows"]
        if saved["protocol"] != protocol or [row["index"] for row in rows] != task_ids[:len(rows)]:
            raise ValueError("Shell checkpoint differs from the frozen protocol")
        baseline_state = saved["baseline_state"]
    if len(rows) == len(task_ids) and not selection:
        print(json.dumps(paired(rows, *arm_names)))
        return
    controller = offline_controller(official.OSEnvironmentDelegation)
    task, indices = load_tasks(official, controller, upstream, options, panel["files"])
    replay_rows = rows if args.split == "dev" else training_rows
    secret = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")
    logging.basicConfig(level=logging.ERROR)
    with (asyncio.Runner() as runtime, ThreadPoolExecutor(max_workers=1) as executor,
          OpenAI(base_url=args.base_url, api_key=secret, timeout=90, max_retries=0) as client,
          ExitStack() as cleanup):
        cleanup.callback(lambda: runtime.run(close_controller(controller)))
        answer_generation, skill_generation, baseline_embeddings = [], [], []
        formation_gateway = None
        if shared_manifest:
            embedding_context = shared_stream_icl(shared_manifest)
            baseline_embeddings = executor.submit(embedding_context.__enter__).result()
            cleanup.callback(lambda: executor.submit(embedding_context.__exit__, None, None, None).result())
            skill_generation = cleanup.enter_context(native_skill_generation(args.base_url, args.model, gate))
            answer_generation = cleanup.enter_context(native_answer_generation(client, args.model, gate))
        if not control:
            baseline = executor.submit(NativeSkillNudge, upstream, args.model, args.base_url,
                                       secret, protocol["baseline_model_max_tokens"],
                                       few_shot_model=shared_manifest.parent if shared_manifest else None).result()
            cleanup.callback(lambda: executor.submit(baseline.close).result())
            if baseline_state is not None:
                executor.submit(baseline.restore, baseline_state).result()
        formation = None
        measured = None
        trajectory_model = None
        if selection:
            formation_client = AsyncOpenAI(base_url=args.base_url, api_key=secret, timeout=180, max_retries=0)
            formation_gateway = Gateway(formation_client, args.model, gate) if shared_manifest else None
            measured = candidate.MeasuredModel(formation_gateway or formation_client, args.model)
            trajectory_model = TrajectoryModel(measured, [
                item for row in replay_rows for item in row["formation_outputs"]
            ])
            formation = trajectory_model.formation
        elif not product:
            formation_client = AsyncOpenAI(base_url=args.base_url, api_key=secret, timeout=180, max_retries=2)
            formation = ReplayableFormationModel(OpenAIModel(
                formation_client, args.model, max_tokens=protocol["formation_max_tokens"],
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
            ), [item for row in replay_rows for item in row["formation_outputs"]])
        memory = executor.submit(AgentMemoryBenchMemory, {
            "session_order": args.session_order, "pairs": args.pair_events,
            "evidence_plugin": args.evidence_plugin,
            "budget": protocol["budget"], "limit": protocol["limit"],
            "embedding_dir": args.embedding_dir, "profile": protocol["memory_profile"],
            "curator_model": trajectory_model if selection else formation,
            "candidate": (args, selection) if selection else None,
            "archive_task": TASK_NAME,
        }).result()
        cleanup.callback(lambda: executor.submit(memory.close).result())
        if formation is not None:
            cleanup.callback(lambda: executor.submit(memory.runner.run, formation_client.close()).result())
        if selection:
            assembly = json.loads(json.dumps(memory.candidate_assembly))
            if prior_assembly is not None and prior_assembly != assembly:
                raise ValueError("Configured shell assembly changed on resume")
            protocol["candidate_assembly"] = assembly
        for row in replay_rows:
            feedback = row["arms"]["best_memory"]
            if type(feedback["correct"]) is bool:
                executor.submit(memory.update_memory, TASK_NAME, row["traces"]["best_memory"],
                                {} if selection else {"status": feedback["status"],
                                                      "reward": int(feedback["correct"])}).result()
        if formation is not None:
            formation.finish_replay()
        methods = ((arm_names[1], memory),) if control else ((arm_names[0], baseline.memory), (arm_names[1], memory))
        save_receipt(args.output, protocol, rows, None if control else executor.submit(baseline.snapshot).result())
        for position, identity in enumerate(task_ids[len(rows):], len(rows)):
            if args.local_archive:
                executor.submit(memory.set_archive_episode, identity).result()
            arms, traces = {}, {}
            if control:
                arms[arm_names[0]] = control[identity]["arms"][arm_names[0]]
                traces[arm_names[0]] = control[identity]["traces"][arm_names[0]]
            for name, mechanism in (methods if position % 2 == 0 else methods[::-1]):
                answer_start = len(answer_generation)
                own_start = len(memory.auxiliary.audit) if shared_manifest else 0
                generation_start = len(formation_gateway.audit) if formation_gateway else 0
                skill_start = len(skill_generation)
                other_start = len(baseline_embeddings)
                arms[name], traces[name] = evaluate(runtime, task, indices[identity], client,
                                                    parameters, mechanism, executor)
                if shared_manifest:
                    result = arms[name]
                    result["answer_generation"] = answer_generation[answer_start:]
                    if name == arm_names[1]:
                        result["auxiliary_audit"] = memory.auxiliary.audit[own_start:]
                        result["recall_generation"] = formation_gateway.audit[generation_start:]
                    else:
                        result["memory_generation"] = skill_generation[skill_start:]
                        events = baseline_embeddings[other_start:]
                        if any(not event["verified_response"] for event in events):
                            raise ValueError("streamICL continued after failed Shell retrieval")
                        result["auxiliary_audit"] = events
            arms["best_memory"]["recall_ms"] = memory.take_timings()
            if selection:
                arms["best_memory"].update(memory.take_recall_usage())
            start = len(formation.records) if formation else 0
            before_formation = measured.calls if measured else 0
            processor_runs = []
            preparation = {}
            own_start = len(memory.auxiliary.audit) if shared_manifest else 0
            generation_start = len(formation_gateway.audit) if formation_gateway else 0
            skill_start = len(skill_generation)
            other_start = len(baseline_embeddings)
            if args.split == "dev":
                for name, mechanism in methods:
                    outcome = arms[name]["correct"]
                    if type(outcome) is bool:
                        feedback = ({} if selection and name == "best_memory"
                                    else {"status": arms[name]["status"], "reward": int(outcome)})
                        if name == arm_names[1]:
                            updating = monotonic()
                            runs = executor.submit(memory.update_memory, TASK_NAME, traces[name], feedback,
                                                   observed_reward=arms[name]["environment_reward"]
                                                   if shared_manifest else None).result()
                            preparation["update_ms"] = (monotonic() - updating) * 1000
                            processor_runs = runs if selection else []
                        else:
                            executor.submit(mechanism.update_memory, TASK_NAME, traces[name], feedback).result()
            if shared_manifest:
                events = baseline_embeddings[other_start:]
                if any(not event["verified_response"] or event.get("indexed") != 1 for event in events):
                    raise ValueError("streamICL continued after failed Shell indexing")
                preparation.update(formation_auxiliary_audit=memory.auxiliary.audit[own_start:],
                                   formation_generation=formation_gateway.audit[generation_start:],
                                   baseline_formation_generation=skill_generation[skill_start:],
                                   baseline_formation_auxiliary_audit=events)
            usage = ({"formation_calls": measured.calls - before_formation,
                      "processor_runs": processor_runs,
                      "recall_calls": arms["best_memory"]["recall_calls"]} if selection else {})
            rows.append({"case": TASK_NAME, "index": identity, "arms": arms, "traces": traces, **usage, **preparation,
                         "formation_outputs": formation.records[start:] if formation else []})
            save_receipt(args.output, protocol, rows, None if control else executor.submit(baseline.snapshot).result())
            print(len(rows), "/", len(task_ids), identity, {n: a["correct"] for n, a in arms.items()}, flush=True)
    summary = paired(rows, *arm_names)
    print(json.dumps(summary), flush=True)
    if not args.smoke and not args.screen and summary["valid"] < 100:
        raise RuntimeError("Fewer than 100 jointly valid shell tasks")


if __name__ == "__main__":
    main()
