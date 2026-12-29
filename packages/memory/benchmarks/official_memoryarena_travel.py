"""运行 MemoryArena 官方旅行规划 Agent、环境、工具数据库及原生 PS/SPS/SR 评分。"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, nullcontext
from multiprocessing import get_context
from hashlib import sha256
import getpass
import json
import os
from pathlib import Path
import re

from requests import RequestException

import evaluation_tiers as tiers
import configured_candidate as candidate
from auxiliary_models import AUXILIARY_RETRY_POLICY

from product_baseline import PRODUCT, TRAVEL_EVIDENCE, evaluation, fingerprint
import subprocess
import sys
from unittest.mock import patch

from benchmark_env import execution_environment
from generation_gate import GenerationGate
from hy_memory_travel import METHOD as HY_MEMORY, worker_url
from local_evaluation import history_directory, write_json
from memoryarena_backend import make_app
from official_memoryarena_math import (
    EMPTY_LENGTH_RESPONSE, EMPTY_STOP_RESPONSE, GatewayChatClient, UPSTREAM, native_long_context_client,
    select_shard, serve, save,
)
from onnx_embedding import LocalE5
from smoke import digest
from travel_panels import (
    DATA_SHA, ITINERARY_SEED, LEGACY_SEED, freeze_panel, register_validation_probe, reuse_groups, usage_record,
)
from travel_final_step import FinalStepTravelGateway, final_step_contract


FLIGHTS_SHA = "8dafdb0e3f8b79ce599a1e612a772865295bc226b46e5fb278368f7255b11cee"
CANDIDATE = "best-memory-hybrid"
DELIVERY_CHECKPOINT = "development-deliveries.json"
EXTERNAL_CONTEXTS = "external-contexts"
CANDIDATE_CHECKPOINT = "candidate-arm.json"


class ArchivedExternalTravelMemory:
    """沿用原生客户端，逐轮保存外部对照实际返回的完整记忆请求。"""

    def __init__(self, memory, directory, user_id):
        self.memory = memory
        self.path = directory / f"{fingerprint(user_id)}.json"
        self.replies = []
        self.user_id = user_id

    def add(self, chunk):
        return self.memory.add(chunk)

    def wrap_user_prompt(self, question):
        prompt = self.memory.wrap_user_prompt(question)
        self.replies.append({"question_sha256": fingerprint(question), "memory_prompt": prompt})
        write_json(self.path, {"user_id": self.user_id, "rounds": self.replies})
        return prompt


def travel_memory_client(native_factory, memory_system_name, user_id, server_url, timeout):
    """Pass the explicit deadline to the native client's initial and subsequent requests."""
    if timeout is None:
        return native_factory(memory_system_name, user_id, server_url)
    from memory.client import MemoryClient

    return MemoryClient(user_id=user_id, memory_system_name=memory_system_name, base_url=server_url, timeout=timeout)


def complete_group(directory, group, model):
    """只有两臂都产生原生完整人员结果的组才进入正式配对评分。"""
    path = directory / f"generated_plan_{group['id']}.json"
    if not path.is_file():
        return False
    result = json.loads(path.read_text())
    people = result[f"{model}_sole-planning_results"]
    return [row["person_idx"] for row in people] == list(range(1, len(group["questions"]) + 1))


def resume_groups(previous, protocol, data, cases, destination, deliveries):
    """只从同一开发协议下的未完成回执恢复核验通过的候选整组。"""
    from replay_travel_screen import verify_delivery

    raw = previous.read_bytes()
    doc = json.loads(raw)
    prior = doc["protocol"]
    old_root = previous.parent / f"{previous.stem}-native-logs"
    if (doc["rows"] or Path(prior["raw_logs"]).resolve() != old_root.resolve()
            or fingerprint({**prior, "raw_logs": protocol["raw_logs"]}) != fingerprint(protocol)):
        raise ValueError("Expected an unfinished travel development run with the same protocol")
    checkpoint = json.loads((old_root / DELIVERY_CHECKPOINT).read_bytes())
    if checkpoint["protocol_sha256"] != fingerprint(prior):
        raise ValueError("Travel delivery checkpoint differs from the interrupted protocol")

    restored = {}
    for group in data:
        key = str(group["id"])
        origin = old_root / CANDIDATE / f"generated_plan_{key}.json"
        if not origin.is_file():
            continue
        try:
            original = origin.read_bytes()
            plan = json.loads(original)
        except json.JSONDecodeError:
            # 原生写入计划时若被中断，从起始行程重新执行这一整组。
            continue
        order = list(range(1, len(group["questions"]) + 1))
        if [row["person_idx"] for row in plan[f"{protocol['model']}_sole-planning_results"]] != order:
            continue
        rounds = plan["scratchpads"]
        if (plan["metadata"]["model_name"] != protocol["model"]
                or plan["metadata"]["memory_system"] != CANDIDATE
                or plan["metadata"]["max_steps"] != protocol["max_steps"]
                or plan["metadata"]["judgement_mode"] != protocol["judgement_mode"]
                or [round_["round"] for round_ in rounds] != order):
            raise ValueError("Travel checkpoint contains a different native trajectory")
        user_id = f"data_{key}_{protocol['model']}_{CANDIDATE}"
        requests = checkpoint["deliveries"][user_id]
        rows = [dict(index=index, delivery=record) for index, record in zip(order, requests, strict=True)]
        if protocol.get("evaluation", {}).get("config", {}).get("candidate"):
            for row in rows:
                row.update({name: row["delivery"][name] for name in ("formation_calls", "recall_calls")})
        verify_delivery(protocol, key, cases[key], rounds, rows)
        destination.mkdir(parents=True, exist_ok=True)
        (destination / origin.name).write_bytes(original)
        deliveries[user_id] = requests
        restored[key] = sha256(original).hexdigest()
    return {"receipt_sha256": sha256(raw).hexdigest(), "candidate_plans": restored}


def candidate_checkpoint_files(root, group):
    return {
        "plan": root / CANDIDATE / f"generated_plan_{group}.json",
        "delivery": root / DELIVERY_CHECKPOINT,
        "gateway": root / f"{CANDIDATE}-gateway.jsonl",
        "usage": root / CANDIDATE / "stats_results/usage_stats.json",
    }


def preserve_candidate_arm(root, protocol, group, state, calls, timings):
    """Bind a completed candidate arm before waiting for the separate control."""
    files = candidate_checkpoint_files(root, group["id"])
    if (not calls or not state.candidate_assembly or not all(path.is_file() for path in files.values())
            or not complete_group(root / CANDIDATE, group, protocol["model"])):
        return
    write_json(root / CANDIDATE_CHECKPOINT, {
        "protocol_sha256": fingerprint(protocol), "group": str(group["id"]),
        "files": {name: digest(path) for name, path in files.items()},
        "candidate_assembly": state.candidate_assembly, "auxiliary_audit": state.auxiliary_audit,
        "generation_audit": calls, "recall_ms": timings,
    })


def restore_candidate_arm(previous, protocol, group, cases, root, deliveries):
    """Restore one frozen candidate group and its original receipts, then rerun the control."""
    old_root = previous.parent / f"{previous.stem}-native-logs"
    checkpoint = old_root / CANDIDATE_CHECKPOINT
    saved = json.loads(checkpoint.read_bytes())
    original = json.loads(previous.read_bytes())
    prior = original["protocol"]
    files = candidate_checkpoint_files(old_root, group["id"])
    if (original["rows"] or saved["protocol_sha256"] != fingerprint(prior)
            or saved["group"] != str(group["id"]) or not all(path.is_file() for path in files.values())):
        raise ValueError("Travel candidate arm checkpoint differs from the interrupted run")
    usage = files["usage"].read_bytes()
    legacy_hashes = {name: digest(path) for name, path in files.items() if name != "usage"}
    receipt_hashes = {**legacy_hashes, "usage": sha256(usage).hexdigest()}
    if saved["files"] not in (receipt_hashes, legacy_hashes):
        raise ValueError("Travel candidate arm checkpoint differs from the interrupted run")
    calls = [json.loads(line) for line in files["gateway"].read_bytes().splitlines()]
    if calls != saved["generation_audit"] or not calls or not saved["candidate_assembly"]:
        raise ValueError("Travel candidate gateway receipts or assembly differ from the checkpoint")
    generation = audit_agent_generation(calls, protocol["generation"]["agent"], protocol["model"])
    plan = json.loads(files["plan"].read_bytes())
    if generation["verified"] != sum(round_["total_steps"] for round_ in plan["scratchpads"]):
        raise ValueError("Travel candidate gateway responses do not cover the restored trajectory")
    candidate.verify_frozen_assembly(saved["candidate_assembly"])
    restored = resume_groups(previous, protocol, [group], cases, root / CANDIDATE, deliveries)
    if restored["candidate_plans"] != {str(group["id"]): saved["files"]["plan"]}:
        raise ValueError("Travel candidate checkpoint does not contain a complete group")
    gateway = root / files["gateway"].name
    gateway.write_bytes(files["gateway"].read_bytes())
    current_usage = candidate_checkpoint_files(root, group["id"])["usage"]
    current_usage.parent.mkdir(parents=True, exist_ok=True)
    current_usage.write_bytes(usage)
    restored["candidate_arm_checkpoint_sha256"] = digest(checkpoint)
    restored["candidate_arm_source"] = str(previous.resolve())
    restored["candidate_usage_sha256"] = receipt_hashes["usage"]
    return saved, restored


def agent_generation_settings(*, thinking, development, timeout=None, retry_empty_length=False):
    """以相同设置驱动并复核两条原生 Agent 路径。"""
    settings = {"temperature": 0, "top_p": 1, "thinking": thinking, "max_tokens": 32768,
                "timeout_seconds": (60 if development and not thinking else 300) if timeout is None else timeout,
                "retry_empty_stop": True}
    if retry_empty_length:
        settings["retry_empty_length"] = True
    return settings


def audit_agent_generation(calls, settings, model):
    """复核输出为空后的同请求补发，并把作答收件与失败尝试分开计数。"""
    retry_modes = {
        EMPTY_STOP_RESPONSE: ("stop", "retry_empty_stop", "empty_stop_retries"),
        EMPTY_LENGTH_RESPONSE: ("length", "retry_empty_length", "empty_length_retries"),
    }
    request = {key: value for key, value in settings.items() if key not in ("retry_empty_stop", "retry_empty_length")}
    retries = {"empty_stop_retries": 0}
    if settings.get("retry_empty_length"):
        retries["empty_length_retries"] = 0
    for index, call in enumerate(calls):
        if (call["model"] != model or any(call[key] != val for key, val in request.items())
                or not re.fullmatch(r"[0-9a-f]{64}", call["request_sha256"])):
            raise ValueError("Travel generation differs from the frozen client contract")
        mode = retry_modes.get(call.get("error"))
        if mode is None:
            continue
        finish_reason, flag, counter = mode
        recovered = calls[index + 1] if index + 1 < len(calls) else {}
        if (settings.get(flag) is not True or call["verified_response"]
                or call["attempt"] != 1 or call.get("final_response")
                or (call["response_model"], call["finish_reason"], call["visible_chars"], call["tool_calls"])
                != (model, finish_reason, 0, 0)
                or recovered.get("attempt") != 2 or recovered.get("request_sha256") != call["request_sha256"]
                or recovered.get("response_model") != model or recovered.get("verified_response") is not True
                or not (recovered["visible_chars"] or recovered["tool_calls"])):
            raise ValueError("Unverified retry of an empty Travel response")
        retries[counter] += 1
    return {"requests": len(calls), "verified": sum(
        call["verified_response"] and call.get("response_model") == model for call in calls
    ), **retries}


def run_agent(runner, config, native_root, client, settings, final_step, gate, allow_failure):
    """在当前进程独占官方入口和模型适配器，保持旅客顺序与工具调用顺序。"""
    name = config["memory"]["memory_system_name"]
    config_path = native_root / f"{name}-config.json"
    write_json(config_path, config)
    audit = []
    with ExitStack() as trial:
        trial.enter_context(patch.object(sys, "argv", ["run_travel.py", "--config", str(config_path)]))
        if settings:
            from env.env_systems.travel_planner_env.clients import openai_client

            factory = FinalStepTravelGateway if final_step else GatewayChatClient
            options = {"final_step": config["task_specific"]["max_steps"]} if final_step else {}
            gateway = factory(client, config["agent"]["model_name"], settings["max_tokens"], settings["thinking"],
                              timeout=settings["timeout_seconds"], audit=audit,
                              receipt=native_root / f"{name}-gateway.jsonl", generation_gate=gate,
                              retry_empty_stop=settings["retry_empty_stop"],
                              retry_empty_length=settings.get("retry_empty_length", False), **options)
            trial.enter_context(patch.object(openai_client, "OpenAI", return_value=gateway))
        try:
            runner.main()
        except RequestException as error:
            if not allow_failure:
                raise
            return audit, {"error": type(error).__name__,
                           "status": error.response.status_code if error.response is not None else None}
    return audit, None


def run_external_arm(upstream, groups, config, native_root, settings, final_step, gate_path,
                     allow_failure, memory_timeout=None):
    """子进程独立启动官方环境，外部记忆服务、共享生成配额与题单由宿主绑定。"""
    sys.path.insert(0, str(upstream))
    import run_travel as runner
    from env.env_server import app as env_app
    from env.env_systems import travel_env
    from env.env_systems.travel_planner_env import data_loader, eval as official_eval
    from openai import OpenAI

    data = [data_loader._convert_row(group) for group in groups]
    original = runner.get_memory_system
    contexts = {}

    def external(memory_system_name, user_id, server_url):
        if memory_system_name != HY_MEMORY:
            raise ValueError("Unexpected external Travel arm")
        client = travel_memory_client(original, memory_system_name, user_id, server_url, memory_timeout)
        contexts[user_id] = ArchivedExternalTravelMemory(client, native_root / EXTERNAL_CONTEXTS, user_id)
        return contexts[user_id]

    with (patch.object(runner, "load_travel_data", return_value=data),
          patch.object(travel_env, "load_travel_data", return_value=data),
          patch.object(official_eval, "load_travel_data", return_value=data),
          patch.object(runner, "get_memory_system", side_effect=external),
          serve(env_app) as url,
          OpenAI(base_url=config["agent"]["base_url"], timeout=180, max_retries=0) as client):
        config["env"]["env_server_url"] = url
        audit, failure = run_agent(runner, config, native_root, client, settings, final_step,
                                   GenerationGate(gate_path), allow_failure)
    return audit, failure, {user: len(m.replies) for user, m in contexts.items()}


def require_full_travel_denominator(valid, *, screen, smoke, shard_count):
    """Require the full denominator after a complete panel, with shards checked by the merger."""
    if (shard_count == 1 and (screen == "dev-pool" or (not screen and not smoke))
            and valid < tiers.TIERS["full"]["minimum_valid"]):
        raise RuntimeError("Fewer than 100 jointly valid travel tasks")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--seed", choices=(LEGACY_SEED, ITINERARY_SEED), default=LEGACY_SEED)
    parser.add_argument("--split", choices=("dev", "holdout", "validation", "test"), default="dev")
    parser.add_argument("--validation-probe", action="store_true")
    parser.add_argument("--freeze-only", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--resume-travel-from", type=Path, help="Unfinished development receipt")
    parser.add_argument("--embedding-dir", type=Path)
    parser.add_argument("--shared-auxiliary", action="store_true")
    parser.add_argument("--generation-gate", type=Path)
    parser.add_argument("--hy-memory-url", type=worker_url)
    parser.add_argument("--serial-arms", action="store_true")
    parser.add_argument("--no-agent-thinking", action="store_true")
    parser.add_argument("--retry-empty-length", action="store_true",
                        help="Retry a shared-auxiliary Agent request once when the output limit leaves it empty")
    parser.add_argument("--agent-timeout-seconds", type=int, help="Shared per-request Agent timeout for a development pair")
    parser.add_argument("--memory-timeout-seconds", type=int,
                        help="Shared per-request native memory HTTP timeout for a development pair")
    parser.add_argument("--final-response-step", action="store_true")
    parser.add_argument("--arena-background", action="store_true")
    parser.add_argument("--base-url")
    parser.add_argument("--model")
    parser.add_argument("--budget", type=int, default=48000)
    parser.add_argument("--limit", type=int, default=160)
    parser.add_argument("--memory-profile", choices=(PRODUCT, candidate.CONFIGURED, "hybrid", "hybrid-full-source"),
                        default="hybrid")
    parser.add_argument("--memory-token-budget", type=int)
    parser.add_argument("--evidence-plugin", choices=TRAVEL_EVIDENCE)
    tiers.arguments(parser)
    candidate.arguments(parser)
    args = parser.parse_args()
    selection = candidate.request(args)
    baseline = HY_MEMORY if args.hy_memory_url else "long_context"
    if args.validation_probe and (
        args.seed != ITINERARY_SEED or args.split != "validation" or args.screen != "quick"
        or not args.final_response_step or not selection or not args.local_archive
        or args.resume_travel_from or args.reuse_control or args.freeze_only or args.smoke or args.shard_count != 1
    ):
        parser.error("Travel validation probe requires one fresh archived configured pair on the reserved split")
    if args.hy_memory_url and (not args.shared_auxiliary or args.freeze_only or not args.screen):
        parser.error("Hy-Memory pairing requires a fresh local worker and shared auxiliary models")
    if args.retry_empty_length and not args.shared_auxiliary:
        parser.error("Retrying empty length responses requires the shared Travel gateway")
    if args.shared_auxiliary and not selection:
        parser.error("Shared auxiliary models require a configured MemoryArena candidate")
    if args.generation_gate and (not args.shared_auxiliary or not (args.generation_gate / "limit").is_file()):
        parser.error("Travel generation admission requires shared auxiliary models and an initialized gate")
    generation_gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    if args.no_agent_thinking and (
        not args.shared_auxiliary or not args.screen or (args.split != "dev" and not args.validation_probe)
    ):
        parser.error("Disabling agent thinking requires a fresh shared-auxiliary development run")
    if args.agent_timeout_seconds is not None and (
        args.agent_timeout_seconds <= 0 or not args.shared_auxiliary or not args.screen or args.split != "dev"
    ):
        parser.error("Agent timeout requires a positive value and a shared-auxiliary Travel development run")
    if args.memory_timeout_seconds is not None and (
        args.memory_timeout_seconds <= 0 or not args.shared_auxiliary or not args.hy_memory_url or args.split != "dev"
    ):
        parser.error("Memory timeout requires a positive value and a native Hy-Memory development pair")
    if args.final_response_step and (
        not args.hy_memory_url or not args.local_archive or (args.split != "dev" and not args.validation_probe)
        or args.reuse_control
        or args.resume_travel_from or not args.generation_gate
    ):
        parser.error("Final-response ablation requires fresh archived Travel arms and a shared generation gate")
    if args.arena_background and (not selection or not selection.get("storage") or args.reuse_control):
        parser.error("Background processing requires an archived candidate and a fresh run")
    if bool(selection) != (args.memory_profile == candidate.CONFIGURED):
        parser.error("Configured Travel profile requires a candidate assembly")
    configured_checkpoint = bool(selection and args.hy_memory_url and args.local_archive and args.generation_gate
                                 and args.screen == "dev-pool" and args.split == "dev"
                                 and not args.arena_background and not args.final_response_step
                                 and not args.smoke and not args.freeze_only and not args.reuse_control)
    if selection and (not args.screen or (args.split != "dev" and not args.validation_probe)
                      or (args.resume_travel_from and not configured_checkpoint)
                      or (args.shard_count != 1 and args.screen != "dev-pool")):
        parser.error("Configured Travel candidates require a development screen with a compatible checkpoint")
    if (args.session_order or args.evidence_plugin) and (
            not args.screen or args.split != "dev" or args.memory_profile != PRODUCT
            or args.smoke or args.shard_count != 1 or args.freeze_only or (args.session_order and args.evidence_plugin)):
        parser.error("Travel SDK experiments require a single unsharded development screen")
    if args.resume_travel_from and not configured_checkpoint and (
        not args.screen or args.split != "dev" or args.memory_profile != PRODUCT or args.shard_count != 1
        or args.smoke or args.freeze_only
    ):
        parser.error("Travel resume requires an unsharded native development screen")
    groups, panel = freeze_panel(args.dataset, args.panel, args.seed)
    if args.freeze_only:
        print(panel["questions"])
        return
    if args.split not in panel["questions"] or (args.screen and args.seed != LEGACY_SEED and not args.validation_probe):
        parser.error("Travel split and sampling tier do not match the frozen panel")
    if args.seed == ITINERARY_SEED and not args.validation_probe and (
        args.smoke or args.memory_profile != PRODUCT or args.shard_count != 1
    ):
        parser.error("Itinerary evaluation requires a full unsharded product run")
    if not all((args.output, args.embedding_dir, args.base_url, args.model)):
        parser.error("Model, endpoint, embedding directory and output required")
    if args.screen:
        full_dev = select_shard(panel, args.split, args.smoke, 1, 0)
        saved_shard_count = args.shard_count
        args.shard_count = 1
        try:
            selected = tiers.sample(args, "travel", [
                (key, "travel", len(groups[key]["questions"]), len(json.dumps(groups[key]["questions"])))
                for key in full_dev
            ])
        finally:
            args.shard_count = saved_shard_count
        if args.shard_count > 1:
            selected = [key for i, key in enumerate(selected) if i % args.shard_count == args.shard_index]
    else:
        selected = select_shard(panel, args.split, args.smoke, args.shard_count, args.shard_index)
    upstream = args.upstream.resolve()
    if subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip() != UPSTREAM:
        raise ValueError("Unexpected MemoryArena source version")
    if subprocess.check_output(["git", "-C", str(upstream), "diff", "--name-only"], text=True).strip():
        raise ValueError("Official source is modified")
    database = upstream / "env/env_systems/travel_planner_env/database"
    if digest(database / "flights/clean_Flights_2022.csv") != FLIGHTS_SHA:
        raise ValueError("Unexpected official flight database")
    sys.path.insert(0, str(upstream))
    import run_travel as runner
    from env.env_server import app as env_app
    from env.env_systems import travel_env
    from env.env_systems.travel_planner_env import data_loader, eval as official_eval

    args.output.parent.mkdir(parents=True, exist_ok=True)
    native_root = args.output.parent / f"{args.output.stem}-native-logs"
    protocol = {
        "evaluation": (candidate.evaluation(args, selection) if selection else
                       evaluation(args.memory_profile, args.model, args.embedding_dir, args.budget, args.limit,
                                  overrides=(args.memory_token_budget is not None,))),
        "upstream": UPSTREAM, "dataset": DATA_SHA, "panel": digest(args.panel),
        "split": args.split, "smoke": args.smoke, "groups": selected,
        "shard_count": args.shard_count, "shard_index": args.shard_index,
        "model": args.model, "endpoint": args.base_url, "environment": execution_environment(),
        "max_steps": 30, "temperature": 0.0, "judgement_mode": "none", "use_step_memory": False,
        "budget": args.budget, "limit": args.limit, "reference_tokens": 120000,
        "memory_profile": args.memory_profile, "memory_token_budget": args.memory_token_budget,
        "raw_logs": str(native_root), "harness_sha": digest(Path(__file__)),
        "backend_sha": digest(Path(__file__).with_name("memoryarena_backend.py")),
        "shared_adapter_sha": digest(Path(__file__).with_name("official_memoryarena_math.py")),
        "embedding": digest(args.embedding_dir / "manifest.json"),
        "database": {str(path.relative_to(database)): digest(path)
                     for path in sorted(database.rglob("*")) if path.is_file()},
        "engine_sha": sha256("".join(digest(path) for path in sorted(
            (Path(__file__).resolve().parents[1] / "src/best_memory").rglob("*.py")
        )).encode()).hexdigest(),
    }
    if args.arena_background:
        protocol["memory_write"] = "accepted_with_sdk_scheduler"
    parallel = bool(args.split == "dev" and args.hy_memory_url and args.generation_gate
                    and args.local_archive and not args.serial_arms)
    if parallel:
        protocol["arm_execution"] = "isolated-processes"
    if args.shared_auxiliary:
        protocol["auxiliary_manifest"] = protocol["embedding"]
        protocol["auxiliary_transport"] = AUXILIARY_RETRY_POLICY
        protocol["generation"] = {
            "agent": agent_generation_settings(
                thinking=not args.no_agent_thinking, development=args.split == "dev", timeout=args.agent_timeout_seconds,
                retry_empty_length=args.retry_empty_length,
            ),
            "judge": "deterministic",
        }
    if generation_gate:
        protocol["generation_gate"] = generation_gate.identity
    if args.memory_timeout_seconds is not None:
        protocol["memory_timeout_seconds"] = args.memory_timeout_seconds
    if args.final_response_step:
        protocol["agent_final_response"] = final_step_contract(protocol["max_steps"])
    if args.hy_memory_url:
        import httpx

        contract = httpx.get(args.hy_memory_url + "/benchmark-contract", timeout=15, trust_env=False).raise_for_status().json()
        if (contract["method"], contract["model"], contract["endpoint_sha256"], contract["auxiliary_manifest"],
            contract["memory_chars"], contract["limit"], contract["histories"], contract.get("auxiliary_transport"),
            contract.get("generation_gate")) != (
            HY_MEMORY, args.model, sha256(args.base_url.encode()).hexdigest(), protocol["embedding"],
            args.budget, args.limit, 0, AUXILIARY_RETRY_POLICY, protocol.get("generation_gate"),
        ):
            raise ValueError("Hy-Memory does not share the frozen Travel contract or is already in use")
        protocol["external_memory"] = contract
    if args.validation_probe:
        if args.output.exists() or native_root.exists():
            raise ValueError("Expected an empty Travel validation probe directory")
        protocol["validation_probe"] = register_validation_probe(
            args.panel.parent, groups, panel, selected, args.output.parent,
        )
    elif args.split in ("validation", "test"):
        # 只有已核验前序并登记本次派发的 Full 才能打开隔离组。
        from evaluate import verify_runtime

        run = json.loads((args.output.parent / "summary.json").read_bytes())
        verify_runtime("travel", protocol, run["runtime"])
        exposure = run["preceding"]["exposure"]["travel"]
        marker = usage_record(args.panel.parent, args.split)
        if (run["tier"] != "full" or run["phase"] != args.split
                or exposure["split"] != args.split or exposure["manifest_sha256"] != protocol["panel"]
                or not marker.is_file() or args.output.name != "travel.json" or args.output.exists()):
            raise ValueError("Missing or inconsistent Full travel dispatch")
        # 首次正式派发以目录登记为准。先前只接触过部分行程仍需独占登记。
        if marker.read_text() == fingerprint(str(args.output.parent.resolve())):
            marker.with_suffix(".started").touch(mode=0o600, exist_ok=False)
        elif args.split == "test" or exposure["overlapping_groups"] != exposure["reserved_groups"]:
            raise ValueError("Travel dispatch belongs to a different output directory")
        protocol["preceding_receipt_sha256"] = run["preceding"]["receipts"]["travel"]
        protocol["prior_exposure_sha256"] = fingerprint(exposure)
    # 上游按文件名跳过已有计划。开发和隔离阶段只能从空目录启动，按协议显式恢复对照。
    native_root.mkdir(parents=True, exist_ok=not args.screen and args.split not in ("validation", "test"))
    data = [data_loader._convert_row(groups[key]) for key in selected]
    if args.screen:
        args.selection["travelers"] = sum(len(group["questions"]) for group in data)
        protocol["trajectory_clock"] = "ordinal"
    control = tiers.bind(args, protocol, baseline)
    if not control and args.reuse_control and args.reuse_control.is_dir():
        control = reuse_groups(args.reuse_control, protocol, groups)
    deliveries = {} if args.screen else None
    checkpoint_path = native_root / DELIVERY_CHECKPOINT
    resumed = candidate_arm = None
    if args.resume_travel_from:
        if configured_checkpoint:
            if len(data) != 1:
                raise ValueError("Configured Travel checkpoint reuse requires one complete group per shard")
            candidate_arm, resumed = restore_candidate_arm(
                args.resume_travel_from, protocol, data[0], groups, native_root, deliveries,
            )
        else:
            resumed = resume_groups(args.resume_travel_from, protocol, data, groups, native_root / CANDIDATE, deliveries)

    def capture_delivery():
        save(checkpoint_path, {"protocol_sha256": fingerprint(protocol), "deliveries": deliveries})

    if args.output.exists():
        if json.loads(args.output.read_text())["protocol"] != protocol:
            raise ValueError("Checkpoint protocol differs")
    else:
        save(args.output, {"protocol": protocol, "rows": []})
    if args.screen:
        capture_delivery()
    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")
    os.environ["OPENAI_API_KEY"] = key
    os.environ["OPENAI_API_BASE"] = args.base_url
    os.environ["OPENAI_BASE_URL"] = args.base_url
    reference = native_long_context_client(upstream)
    native_memory_factory = runner.get_memory_system
    external_contexts = {}
    external_directory = native_root / EXTERNAL_CONTEXTS
    if args.hy_memory_url and args.local_archive:
        external_directory.mkdir()

    def memory_factory(memory_system_name, user_id, server_url):
        if memory_system_name == "long_context":
            return reference(user_id)
        memory = travel_memory_client(native_memory_factory, memory_system_name, user_id, server_url,
                                      args.memory_timeout_seconds)
        if memory_system_name == HY_MEMORY and args.local_archive:
            memory = ArchivedExternalTravelMemory(memory, external_directory, user_id)
            external_contexts[user_id] = memory
        return memory

    methods = (baseline, CANDIDATE)
    directories = {name: native_root / name for name in methods}
    submissions = {}
    failures = {}
    timings = []
    product = args.memory_profile == PRODUCT
    auxiliary_manifest = args.embedding_dir / "manifest.json" if args.shared_auxiliary else None
    embedding = None if auxiliary_manifest else LocalE5(args.embedding_dir, cache_queries=not (product or selection))
    generation_audit = {name: [] for name in methods}
    memory_app = make_app(embedding=embedding, budget=args.budget, limit=args.limit, product=product, timings=timings,
                          session_order=args.session_order, deliveries=deliveries, logical_timestamps=bool(args.screen),
                          on_delivery=capture_delivery if args.screen else None, evidence_plugin=args.evidence_plugin,
                          vector_project_matches=args.memory_profile == "hybrid", token_budget=args.memory_token_budget,
                          configured=(args, selection, key) if selection else None, auxiliary_manifest=auxiliary_manifest,
                          auxiliary_retry_transport=args.shared_auxiliary, generation_gate=generation_gate,
                          background=args.arena_background)
    if candidate_arm is not None:
        generation_audit[CANDIDATE] = candidate_arm["generation_audit"]
        memory_app.state.candidate_assembly = candidate_arm["candidate_assembly"]
        memory_app.state.auxiliary_audit = candidate_arm["auxiliary_audit"]
        timings.extend(candidate_arm["recall_ms"])
    memory_service = serve(memory_app) if candidate_arm is None else nullcontext(None)
    with patch.object(runner, "load_travel_data", return_value=data), \
         patch.object(travel_env, "load_travel_data", return_value=data), \
         patch.object(official_eval, "load_travel_data", return_value=data), \
         patch.object(runner, "get_memory_system", side_effect=memory_factory), \
         serve(env_app) as env_url, \
         memory_service as memory_url, ExitStack() as cleanup:
        client = None
        if args.shared_auxiliary:
            from openai import OpenAI

            client = cleanup.enter_context(OpenAI(base_url=args.base_url, api_key=key, timeout=180, max_retries=0))
        settings = protocol.get("generation", {}).get("agent")
        for name in methods:
            config = {
                "task_name": "travel_planner",
                "agent": {"model_name": args.model, "backend": "openai", "base_url": args.base_url},
                "memory": {"memory_system_name": name, "use_step_memory": False,
                           "server_url": args.hy_memory_url if name == HY_MEMORY else memory_url},
                "env": {"env_name": "travel_planner", "env_server_url": env_url,
                        "env_config": {"judgement_mode": "none"}},
                "task_specific": {"max_steps": protocol["max_steps"]},
                "output": {"output_dir": str(directories[name])},
            }
            if parallel and name == HY_MEMORY:
                pool = cleanup.enter_context(ProcessPoolExecutor(1, mp_context=get_context("spawn")))
                external_job = pool.submit(run_external_arm, upstream, [groups[k] for k in selected],
                                           config, native_root, settings, args.final_response_step,
                                           args.generation_gate, args.arena_background, args.memory_timeout_seconds)
                continue
            if control and name == "long_context":
                # 原生循环跳过已有完整组，其余组从起始计划执行。之后统一合并和重评。
                directories[name].mkdir(parents=True, exist_ok=True)
                for filename, data_bytes in control.items():
                    (directories[name] / filename).write_bytes(data_bytes)
            if name == CANDIDATE and candidate_arm is not None:
                preserve_candidate_arm(native_root, protocol, data[0], memory_app.state, generation_audit[name], timings)
                continue
            if name != "long_context" or len(control) < len(selected):
                generation_audit[name], error = run_agent(
                    runner, config, native_root, client, settings, args.final_response_step,
                    generation_gate, args.arena_background,
                )
                if error:
                    failures[name] = error
                elif name == CANDIDATE and configured_checkpoint and len(data) == 1:
                    preserve_candidate_arm(native_root, protocol, data[0], memory_app.state, generation_audit[name], timings)
        if parallel:
            generation_audit[HY_MEMORY], error, external_counts = external_job.result()
            if error:
                failures[HY_MEMORY] = error
        if failures:
            write_json(native_root / "arm-failures.json", failures)
        for name in methods:
            if name in failures:
                continue
            submissions[name] = runner.combine(
                model_name=args.model, output_dir=str(directories[name]),
                submission_file_dir=str(directories[name] / "submission"), mode="sole_planning",
            )
    if args.hy_memory_url:
        response = httpx.get(args.hy_memory_url + "/benchmark-receipt", timeout=30, trust_env=False)
        if response.status_code != 404 or HY_MEMORY not in failures:
            archive = response.raise_for_status().json()
            path = native_root / "hy-memory-receipt.json"
            write_json(path, archive)
        if failures:
            raise RuntimeError("A native Travel arm failed; saved independent raw artifacts")
        expected = {f"data_{group['id']}_{args.model}_{HY_MEMORY}": len(group["questions"]) for group in data}
        if archive["histories"].keys() != expected.keys():
            raise ValueError("Hy-Memory receipt does not cover the selected Travel groups")
        for user, count in expected.items():
            events = archive["histories"][user]
            recalls = [event for event in events if event["stage"] == "recall"]
            writes = [event for event in events if event["stage"] == "formation"]
            if ([event["history_size"] for event in recalls] != list(range(1, count + 1))
                    or len(writes) != count + 1 or not all(event["success"] for event in writes)):
                raise ValueError("Hy-Memory receipt differs from the complete native group chronology")
    if failures:
        raise RuntimeError("A native Travel arm failed; saved independent raw artifacts")
    plans = {name: official_eval.load_submissions(submissions[name]) for name in methods}
    common = [group for group in data if all(
        complete_group(directories[name], group, args.model) and all(
            (group["id"], index) in plans[name] for index in range(1, len(group["questions"]) + 1)
        ) for name in methods
    )]
    with patch.object(official_eval, "load_travel_data", return_value=common):
        gt, _, _ = official_eval.load_ground_truth()
        metrics = {name: official_eval.evaluate(submissions[name], model_name=args.model, memory_system=name)
                   for name in methods}
    rows = []
    common_ids = {group["id"] for group in common}
    for group in data:
        group_start = len(rows)
        if args.screen:
            user_id = f"data_{group['id']}_{args.model}_{methods[1]}"
            requests = deliveries[user_id]
            if len(requests) != len(group["questions"]):
                raise ValueError("Incomplete travel memory requests")
        for index, question in enumerate(group["questions"], 1):
            pair = group["id"], index
            arms = {name: {"correct": official_eval.check_person_full_pass(gt[pair], plans[name].get(pair))
                           if group["id"] in common_ids else None} for name in methods}
            rows.append({"case": str(group["id"]), "index": index, "category": "person", "arms": arms})
            if args.screen:
                record = requests[index - 1]
                # 首位旅客也能读取起始行程，此后每人恰好追加一份可见的原生轨迹。
                if record["question_sha256"] != fingerprint(question["query"]) or record["history_size"] != index:
                    raise ValueError("Travel memory input differs from the native round")
                rows[-1]["delivery"] = record
                if selection:
                    rows[-1].update(formation_calls=record["formation_calls"], recall_calls=record["recall_calls"])
        if args.local_archive:
            archive = history_directory(args, user_id)
            logs = {name: path / f"generated_plan_{group['id']}.json" for name, path in directories.items()}
            write_json(archive / "trajectory.json", {
                "case": str(group["id"]), "receipt": os.path.relpath(args.output, archive),
                "native_logs": {name: {"path": os.path.relpath(path, archive), "sha256": digest(path)}
                                for name, path in logs.items() if path.is_file()},
                "judgments": [{"index": row["index"], "arms": row["arms"]} for row in rows[group_start:]],
            })
    valid = sum(len(group["questions"]) for group in common)
    result = {"protocol": protocol, "rows": rows, "official_metrics": metrics, "jointly_valid": valid,
              "recall_ms": timings}
    if args.hy_memory_url:
        result["external_memory_receipt"] = {"path": str(path), "sha256": digest(path)}
        if args.local_archive:
            if not parallel:
                external_counts = {user: len(m.replies) for user, m in external_contexts.items()}
            if external_counts != expected:
                raise ValueError("External memory archive does not cover every native request")
            result["external_context_archives"] = {
                user: digest(external_directory / f"{fingerprint(user)}.json") for user in expected
            }
    if auxiliary_manifest:
        result["auxiliary_audit"] = memory_app.state.auxiliary_audit
        result["generation_audit"] = generation_audit
    if selection:
        result["candidate_assembly"] = memory_app.state.candidate_assembly
    if args.screen:
        result["delivery_checkpoint_sha256"] = digest(checkpoint_path)
    if resumed is not None:
        result["resumed"] = resumed
    save(args.output, result)
    require_full_travel_denominator(valid, screen=args.screen, smoke=args.smoke, shard_count=args.shard_count)


if __name__ == "__main__":
    main()
