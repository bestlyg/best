"""以同一官方购物环境、Agent 和评分器完成逐组双臂评估。"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from contextlib import contextmanager, ExitStack
import getpass
import json
import os
from pathlib import Path

import configured_candidate as configured
from auxiliary_models import open_shared_auxiliary
from local_evaluation import write_json
from product_baseline import BUDGET, LIMIT, PRODUCT, evaluation
from product_baseline import development as development_config
import socket
from statistics import fmean
import subprocess
import sys
from tempfile import mkdtemp
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import urlopen

from benchmark_env import execution_environment
from generation_gate import GenerationGate
from generation_transport import Gateway
from official_memoryarena_math import GatewayChatClient, native_long_context_client, save, serve
from official_memoryarena_search import ARMS, memory_backend
from onnx_embedding import LocalE5
from prepare_memoryarena_shopping_panel import (
    DATA_REVISION, DATASET_SHA, UPSTREAM, minimum_paired_steps, select_groups,
)
from shopping_assets import verify_asset_receipt
from shopping_opening import fingerprint, matching_opening, opening_seed, run_opening
from shopping_receipts import RECEIPT_ARM, RECEIPT_BUDGET, receipt_backend
from smoke import digest


TRANSITION_FIELDS = {"input_heading": "User Instruction: ", "action_heading": "Agent Action: ",
                     "output_heading": "Env Observation: ", "status_heading": "Done: "}
NATIVE_CONFIG = "configs/web_shopping_configs/long_context-gpt-5-mini.json"
START_LITE_WORKER = """
from importlib import import_module
import sys
import uvicorn

module, limit_goals, fd = sys.argv[1:]
launcher = import_module(module)
launcher.webshop_env_server_lite.limit_goals = int(limit_goals)
uvicorn.run(launcher.app, fd=int(fd))
"""


@contextmanager
def native_store(upstream, worker, assets, work, module, limit_goals):
    """在回环接口启动官方文本商店，由两臂共享同一商品库和索引。"""
    env = dict(os.environ, PYTHONUNBUFFERED="1", MEMORYARENA_WEBSHOP_DATA_ROOT=str(assets),
               MEMORYARENA_WEBSHOP_ITEMS_FILE=str(assets / "items_shuffle.json"),
               MEMORYARENA_WEBSHOP_SEARCH_ROOT=str(assets / "search_engine"))
    for key in ("PYTHONPATH", "OPENAI_API_KEY", "BEST_MEMORY_API_KEY"):
        env.pop(key, None)
    with socket.socket() as listener, (work / "webshop.log").open("wb") as log:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        address = f"http://127.0.0.1:{listener.getsockname()[1]}"
        fd = listener.fileno()
        process = subprocess.Popen([str(worker), "-c", START_LITE_WORKER, module, str(limit_goals), str(fd)],
                                   cwd=upstream, env=env, pass_fds=(fd,), stdout=log, stderr=log)
        listener.close()
        try:
            deadline = monotonic() + 60
            while monotonic() < deadline and process.poll() is None:
                try:
                    with urlopen(address + "/", timeout=2) as reply:
                        if json.load(reply) == "ok":
                            break
                except (URLError, TimeoutError):
                    sleep(0.2)
            else:
                raise RuntimeError(f"Official WebShop did not start. See {work / 'webshop.log'}")
            def require_running():
                if (exit_code := process.poll()) is not None:
                    raise RuntimeError(f"Official WebShop exited with status {exit_code}. See {work / 'webshop.log'}")

            yield address, require_running
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def evaluate_arm(runner, memory, args, task_file, directory, scorer, catalog, judge, seed, *, batch_episode=False):
    """保留原生轨迹并调用官方组内购买步骤评分。"""
    args.output_dir = str(directory)
    episodes = []
    episode = runner.run_episode
    environment = runner.EnvironmentClient

    def track_episode(**kwargs):
        pending = []
        environment_ms = {"reset": [], "action": []}

        def timed(method, samples):
            def call(*args, **kwargs):
                started = monotonic()
                try:
                    return method(*args, **kwargs)
                finally:
                    samples.append((monotonic() - started) * 1000)
            return call

        if batch_episode:
            kwargs["memory"] = SimpleNamespace(add=pending.append, wrap_user_prompt=memory.wrap_user_prompt)
        started = monotonic()
        with (patch.object(environment, "reset", timed(environment.reset, environment_ms["reset"])),
              patch.object(environment, "step", timed(environment.step, environment_ms["action"]))):
            if kwargs["step_num"] == 1:
                result, opening = run_opening(runner, episode, kwargs, seed)
            else:
                result, opening = episode(**kwargs), {}
        interaction_ms = (monotonic() - started) * 1000
        if batch_episode:
            if pending != result["memory_entries"]:
                raise ValueError("Shopping episode memory differs from original client writes")
            memory.add_many(pending)
        episodes.append({"error": bool(result["error"]), "turns": len(result["turns"]),
                         "memory_sha": fingerprint(result["memory_entries"]), "done": result["done"],
                         "environment_ms": environment_ms, "interaction_ms": interaction_ms, **opening})
        return result

    dirs = runner.ensure_output_dirs(args, task_scope=task_file.stem)
    with (patch.object(runner, "get_memory_system", return_value=memory),
          patch.object(runner, "run_episode", side_effect=track_episode)):
        result = runner.process_task_file(args, task_file, dirs)
    task_steps = json.loads(task_file.read_bytes())["steps"]
    if len(episodes) != 6 or [step["step"] for step in result["steps"]] != list(range(1, 7)):
        raise ValueError("Official runner did not return all six shopping steps")
    scores = []
    for step, truth, observed in zip(result["steps"], task_steps, episodes, strict=True):
        score = scorer.compute_reward_for_step(step, truth, catalog, attribute_judge=judge,
                                               judge_context={"task_id": result["task_id"], "step": step["step"]})
        observed["judge_error"] = bool(score["components"]["attribute_judge"]["error"])
        scores.append(score)
    logs = [Path(result["result_file"]), *(Path(step["log_file"]) for step in result["steps"])]
    return {"episodes": episodes, "scores": scores,
            "valid": all(not row["error"] and not row["judge_error"] and row["turns"] > 0 for row in episodes),
            "native_logs": {str(log): digest(log) for log in logs}}


def summarize(rows, arms=ARMS):
    """同时报告组级 SR 和购买步骤 PS，基础设施故障按组排除。"""
    complete = [row for row in rows if set(row["arms"]) == set(arms)]
    paired = [row for row in complete if all(arm["valid"] for arm in row["arms"].values())]
    return {"attempted_groups": len(complete), "valid_groups": len(paired), "valid_steps": len(paired) * 6,
            "steps_after_opening": len(paired) * 5,
            "arms": {name: {"sr": fmean(all(score["success"] for score in row["arms"][name]["scores"])
                                       for row in paired),
                            "ps": fmean(score["reward"] for row in paired for score in row["arms"][name]["scores"])}
                     for name in arms} if paired else {}}


def generation_counts(arm, name, protocol):
    """按角色核对实际模型收件，保留失败和被复用首步的调用差异。"""
    audit = arm["generation_audit"]
    budgets = {"agent": protocol["agent_budget"], "judge": protocol["judge_budget"],
               "memory": protocol["evaluation"]["config"]["host_model"]["max_tokens"]}
    if set(audit) != set(budgets) or (name == ARMS[0] and audit["memory"]):
        raise ValueError("Unexpected Shopping generation roles")
    counts = {}
    for role, calls in audit.items():
        temperature = protocol["temperature"] if role == "agent" else 0
        for call in calls:
            limit = call["max_tokens"]
            if (call["model"] != protocol["model"] or call["temperature"] != temperature or call["top_p"] != 1
                    or call["thinking"] is not False or type(limit) is not int or not 0 < limit <= budgets[role]
                    or (role != "memory" and limit != budgets[role])
                    or (call["verified_response"] and call.get("response_model") != protocol["model"])):
                raise ValueError("Shopping generation differs from its frozen role contract")
        counts[role] = {"requests": len(calls), "verified": sum(call["verified_response"] for call in calls)}
    return counts


def evaluate_group(row, task_file, work, run_arm, checkpoint, arms=ARMS):
    """只续跑缺失和无效的一臂，每次原生执行独立保留。"""
    for arm in (arms if row["id"] % 2 == 0 else arms[::-1]):
        previous = row["arms"].get(arm)
        if previous and previous["valid"]:
            continue
        attempt = Path(mkdtemp(prefix=f"{row['id']}-{arm}-", dir=work))
        result = run_arm(row["id"], task_file, arm, attempt, opening_seed(row))
        if previous:
            row.setdefault("previous_attempts", {}).setdefault(arm, []).append(previous)
        row["arms"][arm] = result
        checkpoint()
        matching_opening(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("upstream", "panel", "assets", "worker-python", "embedding-dir", "output"):
        parser.add_argument(f"--{argument}", required=True, type=Path)
    parser.add_argument("--shared-auxiliary", action="store_true")
    parser.add_argument("--generation-gate", type=Path)
    parser.add_argument("--assets-sha", required=True)
    parser.add_argument("--asset-verification-receipt", type=Path,
                        help="Reuse a verified local asset snapshot while the files remain unchanged")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--split", choices=("dev", "holdout"), default="dev")
    parser.add_argument("--development-receipt", type=Path)
    parser.add_argument("--memory-profile", choices=("full-source", PRODUCT, configured.CONFIGURED), default="full-source")
    parser.add_argument("--compact-transitions", action="store_true")
    parser.add_argument("--compare-receipts", action="store_true", help="Pair the same SDK assembly with and without receipt injection")
    parser.add_argument("--batch-episode-memory", action="store_true", help="Submit one observed batch per completed episode")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--screen-groups", type=int, help="Select a category-balanced development subset")
    parser.add_argument("--preflight", action="store_true", help="Save a frozen development dispatch without inference")
    configured.arguments(parser)
    args = parser.parse_args()
    selection = configured.request(args)
    if args.shared_auxiliary and not selection:
        parser.error("Shared auxiliary models require a configured MemoryArena candidate")
    if args.generation_gate and (not args.shared_auxiliary or not (args.generation_gate / "limit").is_file()):
        parser.error("Shopping generation admission requires shared auxiliary models and an initialized gate")
    generation_gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    if bool(selection) != (args.memory_profile == configured.CONFIGURED):
        parser.error("Configured Shopping profile requires a candidate assembly")
    screened = args.smoke or args.screen_groups is not None
    if selection and args.compact_transitions:
        parser.error("Configured Shopping preserves the native observations")
    if selection and not screened and (configured.active_freeze() is None or generation_gate is None
                                       or args.compare_receipts or args.batch_episode_memory):
        parser.error("Full configured Shopping requires frozen Advanced and audited native generation")
    if args.split == "holdout" and (args.smoke or args.development_receipt is None):
        parser.error("Holdout requires a full development receipt")
    if args.preflight and (args.split != "dev" or not selection or configured.active_freeze() is None
                           or generation_gate is None or args.compare_receipts or args.batch_episode_memory):
        parser.error("Shopping preflight requires frozen Advanced development with audited native generation")
    if args.compare_receipts and (args.memory_profile not in (PRODUCT, configured.CONFIGURED)
                                  or args.compact_transitions):
        parser.error("Receipt comparison requires the recommended or configured retrieval pipeline")
    if args.batch_episode_memory and (not selection or args.compare_receipts):
        parser.error("Episode batching requires a configured Shopping candidate against the native control")
    arms = (ARMS[1], RECEIPT_ARM) if args.compare_receipts else ARMS
    upstream = args.upstream.resolve()
    git = ["git", "-C", str(upstream)]
    if subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != UPSTREAM or \
       subprocess.check_output([*git, "diff", "HEAD", "--name-only"], text=True).strip():
        raise ValueError("Official MemoryArena checkout differs from the frozen source")
    panel = json.loads(args.panel.read_bytes())
    if (panel["upstream"], panel["dataset_revision"], panel["dataset_sha256"]) != (UPSTREAM, DATA_REVISION, DATASET_SHA):
        raise ValueError("Unexpected MemoryArena shopping panel")
    dev, holdout = (panel["panels"][key] for key in ("dev", "holdout"))
    if ({item["family"] for item in dev} & {item["family"] for item in holdout}
        or len({item["id"] for item in dev + holdout}) != 150
        or sorted(Counter(item["family"] for item in dev + holdout).values()) != [30] * 5):
        raise ValueError("Shopping groups or held-out categories differ")
    selected = select_groups(panel, args.split, smoke=args.smoke, screen_groups=args.screen_groups)
    assets = args.assets.resolve()
    worker = args.worker_python.absolute()
    worker_freeze = subprocess.check_output([str(worker), "-I", "-c", "import importlib.metadata as m; "
        "print(sorted((d.metadata['Name'], d.version) for d in m.distributions()))"], text=True)
    os.environ["MEMORYARENA_WEBSHOP_DATA_ROOT"] = str(assets)
    sys.path.insert(0, str(upstream))
    import run_shopping as runner

    native = runner.load_config(upstream / NATIVE_CONFIG)
    if not native.split_steps or native.use_step_memory or native.include_history:
        raise ValueError("Paired shopping requires episode-level memory updates without target feedback")
    budget = BUDGET if selection or args.memory_profile == PRODUCT else 2000000
    args.budget, args.limit = budget, LIMIT
    configuration = (configured.evaluation(args, selection) if selection else
                     evaluation(args.memory_profile, args.model, args.embedding_dir, budget, LIMIT,
                                overrides=(args.compact_transitions,)))
    protocol = {"evaluation": configuration,
                "memory_profile": args.memory_profile, "opening": "shared-exact-episode-v1", "temperature": native.temperature,
                "transition_fields": TRANSITION_FIELDS if args.compact_transitions else None,
                "logical_timestamps": True, "upstream": UPSTREAM, "panel_sha256": digest(args.panel), "assets_sha256": args.assets_sha,
                "model": args.model, "endpoint": args.base_url, "environment": execution_environment(),
                "worker_sha256": digest(worker), "worker_packages": worker_freeze.strip(),
                "worker_module": native.upstream_launch_module, "worker_limit_goals": native.upstream_limit_goals,
                "native_config_sha256": digest(upstream / NATIVE_CONFIG), "harness_sha256": digest(Path(__file__)),
                "adapters": {name: digest(Path(__file__).with_name(name)) for name in (
                    "official_memoryarena_math.py", "official_memoryarena_search.py", "memoryarena_backend.py",
                    "shopping_opening.py", "onnx_embedding.py")},
                "memory_engine": {str(path.relative_to(Path(__file__).parent.parent)): digest(path)
                                  for path in sorted((Path(__file__).parent.parent / "src").rglob("*.py"))},
                "embedding_sha256": digest(args.embedding_dir / "manifest.json"),
                "agent_budget": 4096, "judge_budget": 4096, "memory_budget": budget,
                "memory_tokens": 120000, "memory_limit": LIMIT}
    if args.shared_auxiliary:
        protocol["auxiliary_manifest"] = protocol["embedding_sha256"]
        protocol["auxiliary_transport"] = {"request_attempt_limit": 2,
                                           "adapter_sha256": digest(Path(__file__).with_name("auxiliary_models.py"))}
    if generation_gate:
        protocol["generation_gate"] = generation_gate.identity
    if selection and (args.screen_groups is not None or args.compare_receipts):
        protocol["evaluation"]["track"] = "development"
    if (args.compare_receipts or args.screen_groups is not None) and args.memory_profile == PRODUCT:
        protocol["evaluation"] = development_config(protocol["evaluation"], session_order=False)
    if args.screen_groups is not None:
        protocol["screen_selection_sha256"] = digest(Path(__file__).with_name("prepare_memoryarena_shopping_panel.py"))
    if args.compare_receipts:
        protocol["receipt_comparison"] = {"arms": list(arms), "receipt_budget": RECEIPT_BUDGET,
                                          "adapter_sha256": digest(Path(__file__).with_name("shopping_receipts.py"))}
    if args.batch_episode_memory:
        protocol["episode_memory_writes"] = "batch"
    if args.development_receipt:
        development = json.loads(args.development_receipt.read_bytes())
        if (args.split != "holdout" or development["protocol"] != protocol or development["split"] != "dev"
            or development["smoke"] or development.get("screen_groups") is not None
            or [row["id"] for row in development["rows"]] != [row["id"] for row in dev]
            or any(set(row["arms"]) != set(arms) for row in development["rows"])
            or summarize(development["rows"], arms)["steps_after_opening"] < 100):
            raise ValueError("Shopping holdout requires the same completed development protocol")
    for item in selected:
        task = args.panel.resolve().parent / f"tasks/{item['id']:03d}.json"
        if digest(task) != item["sha256"] or len(json.loads(task.read_bytes())["steps"]) != 6:
            raise ValueError("Official shopping task file changed")
    out = args.output.resolve()
    asset_receipt = args.asset_verification_receipt
    if asset_receipt is not None and asset_receipt.resolve() == out:
        parser.error("Choose distinct Shopping output and asset verification paths")
    receipt = {"protocol": protocol, "split": args.split, "smoke": args.smoke, "rows": [],
               "development_sha256": digest(args.development_receipt) if args.development_receipt else None}
    if args.screen_groups is not None:
        receipt["screen_groups"] = args.screen_groups
    if args.preflight:
        if out.exists():
            parser.error("Choose a new Shopping dispatch path")
        asset_check = verify_asset_receipt(assets, args.assets_sha, asset_receipt)
        write_json(out, {**receipt, "stage": "shopping-dispatch", "selected_groups": [row["id"] for row in selected],
                         "asset_verification": asset_check})
        return
    if out.exists():
        existing = json.loads(out.read_bytes())
        if (existing.get("screen_groups") != args.screen_groups
                or any(existing[key] != value for key, value in receipt.items() if key != "rows")):
            raise ValueError("Existing shopping receipt uses a different protocol")
        receipt["rows"] = existing["rows"]
        if selection:
            receipt["candidate_assembly"] = existing.get("candidate_assembly")
    rows = receipt["rows"]
    if [row["id"] for row in rows] != [item["id"] for item in selected[:len(rows)]]:
        raise ValueError("Shopping receipt task order differs from the panel")
    if any(set(row["arms"]) - set(arms) for row in rows) or \
       any(set(row["arms"]) != set(arms) for row in rows[:-1]):
        raise ValueError("Shopping receipt contains incomplete rows outside the final task")
    for row in rows:
        matching_opening(row)
        for name, arm in row["arms"].items():
            if arm["valid"] and any(digest(Path(path)) != checksum for path, checksum in arm["native_logs"].items()):
                raise ValueError(f"Committed shopping arm differs from native logs: {row['id']} {name}")
    asset_check = verify_asset_receipt(assets, args.assets_sha, asset_receipt)
    if asset_check is not None:
        receipt["asset_verification"] = asset_check
        print(f"Shopping asset verification {asset_check['mode']}", flush=True)
    receipt["summary"] = summarize(rows, arms)
    if receipt["summary"]["valid_groups"] == len(selected):
        print(receipt["summary"], flush=True)
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    if selection and not (config_path := out.parent / "configuration.json").exists():
        write_json(config_path, {"evaluation": configuration})
    work = Path(mkdtemp(prefix=f"{out.stem}-native-", dir=out.parent))
    print(f"Verified shopping inputs for {len(selected)} native groups", flush=True)
    os.environ["WEBSHOP_CATALOG_CACHE_DIR"] = str(work / "catalog-cache")
    from agent import webshop
    from env.env_server import app as env_app
    from env.env_systems.web_shopping_env import compute_reward as scorer
    from env.env_systems.web_shopping_env.runtime.runner import summary_build
    from openai import AsyncOpenAI, OpenAI

    token = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model API key: ")
    native.model_name, native.model_base_url = args.model, args.base_url
    native.bootstrap_upstream_env = native.resume = False
    native.upstream_webshop_data_root = str(assets)
    native.product_catalog_dir = str(assets / "product_catalog")
    native.domain_data_path = str(assets / "domain_data.json")
    native.env_id_cache_file = str(work / "webshop-env.json")
    client = OpenAI(api_key=token, base_url=args.base_url, max_retries=0)
    gateway = GatewayChatClient(client, args.model, protocol["agent_budget"], False,
                                audit=[] if generation_gate else None, generation_gate=generation_gate,
                                temperature=native.temperature, retry_empty_stop=generation_gate is not None)
    judge_gateway = GatewayChatClient(client, args.model, protocol["judge_budget"], False,
                                      audit=[] if generation_gate else None, generation_gate=generation_gate)
    judge = scorer.AttributeJudge(judge_gateway, args.model)
    catalog = scorer.load_catalog(assets / "product_catalog")
    long_context = native_long_context_client(upstream, logical_timestamps=True)

    def checkpoint():
        receipt["summary"] = summarize(rows, arms)
        save(out, receipt)

    # 原生摘要和评分器共用冻结商品目录，避免摘要从上游默认路径读取另一套数据。
    with (patch.object(webshop, "OpenAI", return_value=gateway),
          patch.object(summary_build, "get_product_name_from_catalog",
                       lambda asin: catalog.name_by_asin.get(asin.upper()) if asin else None),
          asyncio.Runner() as runtime, ExitStack() as cleanup,
          native_store(upstream, worker, assets, work, native.upstream_launch_module,
                       native.upstream_limit_goals) as (store_url, require_store),
          serve(env_app) as env_url):
        native.env_server_url, native.upstream_env_server_base = env_url, store_url
        if args.shared_auxiliary:
            remote = open_shared_auxiliary(args.embedding_dir / "manifest.json", retry_transport=True)
            embedding = runtime.run(remote.__aenter__())
            cleanup.callback(lambda: runtime.run(remote.__aexit__(None, None, None)))
        else:
            embedding = LocalE5(args.embedding_dir, cache_queries=False)
        host = None
        memory_gateway = None
        if selection:
            model_client = AsyncOpenAI(base_url=args.base_url, api_key=token, timeout=180, max_retries=0)
            cleanup.callback(lambda: runtime.run(model_client.close()))
            if generation_gate:
                memory_gateway = Gateway(model_client, args.model, generation_gate, measure=True)
            host = (args, selection, memory_gateway or model_client)

        def run_arm(item_id, task_file, arm, attempt, seed):
            require_store()
            if generation_gate:
                roles = {"agent": gateway.audit, "judge": judge_gateway.audit, "memory": memory_gateway.audit}
                offsets = {role: len(rows) for role, rows in roles.items()}
            if args.shared_auxiliary:
                auxiliary_start = len(embedding.audit)
            else:
                embedding.cache.clear()
            native.memory_system = arm
            session = f"shopping-{item_id}"
            deliveries = [] if host and arm != ARMS[0] else None
            if arm == RECEIPT_ARM:
                backend = receipt_backend(runtime, session, embedding, budget, LIMIT, assembly=host,
                                          deliveries=deliveries, archive_attempt=attempt.name)
            else:
                backend = memory_backend(arm, session, runtime, embedding, long_context, budget, LIMIT,
                                         transition_fields=protocol["transition_fields"], logical_timestamps=True,
                                         profile=args.memory_profile, deliveries=deliveries,
                                         assembly=host if arm != ARMS[0] else None, archive_attempt=attempt.name)
            with backend as memory:
                result = evaluate_arm(runner, memory, native, task_file, attempt, scorer, catalog, judge, seed,
                                      batch_episode=args.batch_episode_memory and arm != ARMS[0])
                if args.shared_auxiliary and arm != ARMS[0]:
                    result["auxiliary_audit"] = embedding.audit[auxiliary_start:]
                if arm != ARMS[0]:
                    result["recall_ms"] = memory.recall_ms
                if arm == RECEIPT_ARM:
                    result["receipt_deliveries"] = memory.receipt_deliveries
                if deliveries is not None:
                    assembly = memory.assembly
                    previous = receipt.get("candidate_assembly")
                    if previous is not None and fingerprint(previous) != fingerprint(assembly):
                        raise ValueError("Shopping candidate assembly changed across groups")
                    receipt["candidate_assembly"] = assembly
                    result.update(deliveries=deliveries,
                                  formation_calls=sum(d["formation_calls"] for d in deliveries) + memory.pending_formation(),
                                  recall_calls=sum(d["recall_calls"] for d in deliveries))
                    if archive := memory.archive_directory:
                        write_json(archive / "trajectory.json", {
                            "case": str(item_id), "receipt": os.path.relpath(out, archive),
                            "native_logs": {name: {"path": os.path.relpath(path, archive), "sha256": checksum}
                                            for name, (path, checksum) in enumerate(result["native_logs"].items())},
                        })
            if generation_gate:
                result["generation_audit"] = {role: rows[offsets[role]:] for role, rows in roles.items()}
                result["generation_counts"] = generation_counts(result, arm, protocol)
            return result

        for index, item in enumerate(selected):
            task_file = args.panel.resolve().parent / f"tasks/{item['id']:03d}.json"
            if index == len(rows):
                rows.append({"id": item["id"], "family": item["family"], "arms": {}})
            evaluate_group(rows[index], task_file, work, run_arm, checkpoint, arms)
            require_store()
            if selection:
                print(index + 1, "/", len(selected), item["id"], receipt["summary"], flush=True)
            else:
                print(item["id"], receipt["summary"], flush=True)
    summary = summarize(rows, arms)
    if selection:
        candidate_name = selection["factory"] or f"BestMemory {selection['preset']}"
        names = ((candidate_name, f"{candidate_name} + 成交回执") if args.compare_receipts
                 else ("长上下文", candidate_name))
        lines = ["# MemoryArena Shopping 原生配对", "",
                 f"共同有效 {summary['valid_groups']}/{len(selected)} 组，{summary['valid_steps']} 步。", ""]
        if summary["valid_groups"]:
            left, right = (summary["arms"][arm] for arm in arms)
            for metric in ("ps", "sr"):
                lines.append(f"- {metric.upper()} {names[0]} {left[metric]:.2%} · {names[1]} {right[metric]:.2%}"
                             f" · 候选相对基础线 {(right[metric]-left[metric])*100:+.2f} 个百分点")
        scope = "开发筛选" if screened else ("完整开发分区" if args.split == "dev" else "类别留出")
        lines += ["", f"{scope}使用官方整组任务和原生评分。最强对照待验证，原生评分仍需独立复核。", "",
                  f"[原生回执]({out.name}) · [实际配置](configuration.json)"]
        (out.parent / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if summary["steps_after_opening"] < minimum_paired_steps(args.smoke, args.screen_groups):
        raise RuntimeError("Fewer than the required number of jointly valid post-opening shopping steps")


if __name__ == "__main__":
    main()
