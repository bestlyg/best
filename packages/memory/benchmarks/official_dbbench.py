"""在隔离的合成 MySQL 库中运行 AgentMemoryBench 官方 DBBench 在线任务。"""

from __future__ import annotations

import argparse
import asyncio
from ast import literal_eval
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from contextvars import ContextVar
from hashlib import sha256
import getpass
import json
import logging
import os
from pathlib import Path
import re
import subprocess

import evaluation_tiers as tiers

from product_baseline import PRODUCT, evaluation
import secrets
import sys
from time import monotonic
from types import SimpleNamespace
from unittest.mock import patch

from agentmemorybench_adapter import (
    AgentMemoryBenchMemory, NativeSkillNudge, ReplayableFormationModel, SKILL_PROFILES, TrajectoryModel,
)
import configured_candidate as candidate
from best_memory.openai_model import OpenAIModel
from benchmark_env import execution_environment
from benchmark_online import read_checkpoint, save_checkpoint, task_feedback, task_orders
from benchmark_order import ARM_ORDER
from dbbench_fixture import mysql_fixture
from generation_gate import GenerationGate
from generation_transport import FORMATION_MAX_TOKENS, Gateway, native_answer_generation, native_skill_generation
from native_stream_icl import NativeStreamICL, shared_stream_icl, stream_icl_protocol
from official_alfworld import ToolSession
from smoke import digest


DATA_SHA256 = "cf8dec6fb8051f46e6171136824aaa8b8707c3affbb3185c0bad2b39bc6b71e2"
STREAM_ICL_BASELINES = ("stream_icl", "skill_nudge_stream_icl")
DB_EXECUTION_RECEIPTS = "dbbench-committed-query-observations-v1"
_ACTIVE_DB_SESSION: ContextVar[DBToolSession | None] = ContextVar("dbbench_session", default=None)


def freeze_panel(dataset: Path, path: Path, seed: str):
    """只按已冻结数据的表身份分组，隔离同一张表的开发与留出任务。"""
    if digest(dataset) != DATA_SHA256:
        raise ValueError("Unexpected official DBBench fixture")
    entries = [json.loads(line) for line in dataset.read_text().splitlines()]
    groups = {}
    for index, entry in enumerate(entries):
        if entry.get("user_sqlite"):
            raise ValueError("Only the official synthetic MySQL split is supported")
        table = entry["table"]["table_name"]
        groups.setdefault(table, []).append(index)
    order = sorted(groups, key=lambda table: sha256(f"{seed}:{table}".encode()).digest())
    dev, holdout = [], []
    for table in order:
        target = dev if len(dev) < 150 else holdout
        target.extend(groups[table])
    if min(len(dev), len(holdout)) < 120:
        raise ValueError("Insufficient independent tasks")
    panel = {"dataset": DATA_SHA256, "seed": seed, "dev": dev, "holdout": holdout}
    if path.exists():
        if json.loads(path.read_text()) != panel:
            raise ValueError("Frozen DBBench panel differs")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(panel, indent=2) + "\n")
    # 执行顺序保持冻结题序，只用表身份分组分配先行方。分组信息不传入模型。
    return panel, {i: sha256(table.encode()).hexdigest() for table, indices in groups.items() for i in indices}


def load_dbbench_transfer(args):
    """核对封存迁移题单与实际原生数据，返回本次请求使用的表身份。"""
    if args.transfer_panel is None and args.transfer_dataset is None:
        return None, None
    if args.transfer_panel is None or args.transfer_dataset is None:
        raise ValueError("DBBench transfer requires both its sealed panel and original dataset")
    from prepare_dbbench_transfer import ASSETS, freeze

    dataset_sha = digest(args.transfer_dataset)
    sealed = json.loads(args.transfer_panel.read_bytes())
    if dataset_sha != ASSETS["db_out_new.jsonl"] or sealed != freeze(args.agentbench):
        raise ValueError("DBBench transfer data or sealed panel differs")
    targets = [{"case": row["table_sha256"], "index": row["index"]} for row in sealed["selected"]]
    transfer = {"scope": sealed["scope"], "dataset_sha256": dataset_sha, "panel_sha256": digest(args.transfer_panel),
                "training_panel_sha256": digest(args.panel)}
    return targets, transfer


def load_dbbench_training(path: Path, protocol: dict, panel: dict, tables: dict, *, transfer_targets=None):
    """用完整开发回执恢复双方状态，核对隔离表、装配与实际运行协议。"""
    raw = path.read_bytes()
    training = read_checkpoint(raw)
    actual = dict(training["protocol"])
    rows = training["rows"]
    if training["pending"] is not None or [(r["index"], r["case"]) for r in rows] != [
        (i, tables[i]) for i in panel["dev"]
    ]:
        raise ValueError("DBBench requires a complete development receipt")
    if {tables[i] for i in panel["dev"]} & {tables[i] for i in panel["holdout"]}:
        raise ValueError("DBBench training and holdout tables overlap")
    targets = transfer_targets if transfer_targets is not None else [
        {"case": tables[i], "index": i} for i in panel["holdout"]
    ]
    if protocol["panel"] != targets:
        raise ValueError("DBBench holdout differs from the frozen table panel")
    if sum(all(type(a["correct"]) is bool for a in row["arms"].values()) for row in rows) < 100:
        raise ValueError("At least 100 jointly valid development tasks required")
    expected = dict(protocol, mode="online", split="dev",
                    panel=[{"case": tables[i], "index": i} for i in panel["dev"]])
    expected.pop("training_sha", None)
    if transfer_targets is not None:
        transfer = expected.pop("transfer")
        expected.update(dataset=DATA_SHA256, panel_sha=transfer["training_panel_sha256"])
    assembly = None
    if protocol["evaluation"]["track"] == "configured":
        screen = actual.get("screening", {})
        if screen.get("tier") != "dev-pool":
            raise ValueError("Configured DBBench holdout requires the entire development pool")
        assembly = candidate.assembly_stats(training)["candidate_assembly"]
        if expected.pop("candidate_assembly", assembly) != assembly:
            raise ValueError("Configured DBBench holdout changed the training assembly")
        del actual["candidate_assembly"]
        commit = actual["evaluation"]["commit"]
        if commit != expected["evaluation"]["commit"]:
            # 来源运行器可以升级，训练回执必须绑定可回读的实际 Git 源码。其余共享协议字段仍逐项匹配。
            if re.fullmatch(r"[0-9a-f]{40}", commit) is None:
                raise ValueError("Invalid DBBench training commit")
            root = Path(__file__).resolve().parents[1]
            source = subprocess.run(
                ["git", "-C", str(root), "show", f"{commit}:benchmarks/official_dbbench.py"],
                capture_output=True, check=False,
            )
            if source.returncode or sha256(source.stdout).hexdigest() != actual["harness_sha"]:
                raise ValueError("DBBench training runner is unavailable or does not match its commit")
            shared = subprocess.run(
                ["git", "-C", str(root), "diff", "--exit-code", commit, "HEAD", "--",
                 "benchmarks/configured_candidate.py", "benchmarks/native_stream_icl.py"],
                capture_output=True, check=False,
            )
            if shared.returncode:
                raise ValueError("DBBench training and holdout use different candidate or StreamICL adapters")
            expected["harness_sha"] = actual["harness_sha"]
            expected["evaluation"] = dict(expected["evaluation"], commit=commit)
        draw = SimpleNamespace(screen="dev-pool", rotation=screen["rotation"], split="dev",
                               session_order=False, reuse_control=None)
        tiers.sample(draw, "db", panel["dev"], online=True)
        tiers.bind(draw, expected, protocol["baseline"])
    if actual != expected:
        raise ValueError("DBBench development receipt differs from the frozen protocol")
    baseline_state = training["baseline_state"]
    if protocol["baseline"] != "no_memory" and baseline_state is None:
        raise ValueError("Missing frozen DBBench control state")
    return rows, baseline_state, sha256(raw).hexdigest(), assembly


class FixtureDatabase:
    """实现官方 Database 契约；每臂独立库，模型连接仅有本库读取和行级写入权限。"""

    type = "mysql"

    def __init__(self, fixture):
        self.fixture = fixture
        self.database = "fixture_" + secrets.token_hex(8)
        self.user = "eval_" + secrets.token_hex(8)
        self.password = secrets.token_hex(24)
        self.connection = None
        self.admin = None

    async def initialize(self):
        from mysql.connector.aio import connect

        self.admin = await connect(user="root", password=self.fixture.password, **self.fixture.settings)
        async with await self.admin.cursor() as cursor:
            # 标识符由程序随机生成，凭据使用参数绑定。
            await cursor.execute(f"CREATE DATABASE `{self.database}`")
            await cursor.execute(f"CREATE USER '{self.user}'@'localhost' IDENTIFIED BY %s", (self.password,))
            await cursor.execute(
                f"GRANT SELECT, INSERT, UPDATE ON `{self.database}`.* TO '{self.user}'@'localhost'"
            )
            await cursor.execute(f"USE `{self.database}`")
        self.connection = await connect(
            user=self.user, password=self.password, database=self.database, **self.fixture.settings,
        )

    async def batch_execute(self, statements):
        """初始化仅使用官方固定 fixture 的建表和参数化插入逻辑。"""
        async with await self.admin.cursor() as cursor:
            for item in statements:
                statement, params = (item, ()) if isinstance(item, str) else item
                await cursor.execute(statement, params)
        await self.admin.commit()

    async def execute(self, sql, data=()):
        """模型仅能执行单条普通数据操作，服务器端预处理拒绝多语句。"""
        if not isinstance(sql, str):
            return "Error: Unsupported fixture query."
        first = sql.lstrip().split(maxsplit=1)
        if not first or first[0].upper() not in {
            "SELECT", "SHOW", "DESCRIBE", "DESC", "INSERT", "UPDATE", "WITH",
        }:
            return "Error: Unsupported fixture query."
        import mysql.connector

        try:
            async with await self.connection.cursor(prepared=True) as cursor:
                await cursor.execute(sql, data)
                result = str(await cursor.fetchall()) if cursor.with_rows else "[]"
            await self.connection.commit()
        except mysql.connector.Error as error:
            await self.connection.rollback()
            return f"Error: {error.msg}"
        result = result[:800] + "[TRUNCATED]" if len(result) > 800 else result
        session = _ACTIVE_DB_SESSION.get()
        if session is not None:
            session.completed_query = (sql, result)
        return result

    async def delete(self):
        if self.connection is not None:
            await self.connection.close()
        if self.admin is not None:
            try:
                async with await self.admin.cursor() as cursor:
                    await cursor.execute(f"DROP USER IF EXISTS '{self.user}'@'localhost'")
                    await cursor.execute(f"DROP DATABASE IF EXISTS `{self.database}`")
            finally:
                await self.admin.close()


class DBToolSession(ToolSession):
    """从官方会话接收环境奖励，原始记忆与模型输入保留聊天消息。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.environment_reward: int | float | None = None
        self.executed_calls: dict[str, dict[str, str]] = {}
        self.completed_query: tuple[str, str] | None = None

    async def run_sample(self, task, index):
        """把数据库执行回执限定在单个原生任务的生命周期。"""
        token = _ACTIVE_DB_SESSION.set(self)
        try:
            return await task.start_sample(index, self)
        finally:
            _ACTIVE_DB_SESSION.reset(token)

    def inject(self, items):
        from agentrl.worker.typings import RewardHistoryItem

        for item in items if isinstance(items, list) else [items]:
            if isinstance(item, RewardHistoryItem):
                if self.environment_reward is not None or item.reward not in (0, 1):
                    raise ValueError("Expected one binary DBBench terminal reward")
                self.environment_reward = item.reward
            row = getattr(item, "root", item)
            if isinstance(row, dict) and row.get("role") == "tool":
                self._confirm_query(row)
            super().inject(item)

    def _confirm_query(self, observation):
        """仅在实际提交、有对应模型调用且已返给该调用的情况下形成执行回执。"""
        executed, self.completed_query = self.completed_query, None
        if executed is None or observation["content"] != executed[1]:
            return
        call_id = observation["tool_call_id"]
        turn = next(message for message in reversed(self.history) if message["role"] == "assistant")
        matched = [call["function"] for call in turn.get("tool_calls", ()) if call.get("id") == call_id]
        if len(matched) != 1 or call_id in self.executed_calls:
            raise ValueError("Ambiguous DBBench execution receipt")
        call = matched[0]
        if call["name"] == "execute_sql" and json.loads(call["arguments"]) == {"query": executed[0]}:
            self.executed_calls[call_id] = {"name": call["name"], "arguments": call["arguments"]}


async def no_background_work():
    """私有 MySQL 实例由调用方管理，官方任务无需启动共享容器控制器。"""


def evaluate(task, index, client, parameters, tools, memory, executor):
    """直接使用官方任务的交互与评分，区分任务失败和运行错误。"""
    session = DBToolSession(client, parameters, tools, memory, "dbbench-std", executor=executor)
    start = monotonic()
    result = asyncio.run(session.run_sample(task, index))
    status = result.status.value
    payload = result.result
    from agentrl.worker.typings import SampleStatus

    if result.status == SampleStatus.COMPLETED and type(payload.get("is_correct")) is bool:
        scored = payload["is_correct"]
    elif result.status == SampleStatus.TASK_LIMIT_REACHED:
        scored = False
    else:
        scored = None
    if scored is not None and session.environment_reward != int(scored):
        raise ValueError("DBBench terminal reward differs from the official score")
    steps = sum(row.get("role") == "assistant" for row in session.history)
    return {"answer_calls": session.answer_calls, "correct": scored, "status": status, "steps": steps,
            "seconds": monotonic() - start, "initial_messages_sha": session.initial_messages_sha,
            "environment_reward": session.environment_reward, "answer_tokens": dict(session.answer_tokens),
            "initial_memory_chars": session.initial_memory_chars,
            "executed_calls": session.executed_calls}, session.history


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--agentbench", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--seed", default="best-memory-dbbench-v1")
    parser.add_argument("--freeze-only", action="store_true")
    parser.add_argument("--split", choices=("dev", "holdout"), default="dev")
    parser.add_argument("--training-receipt", type=Path)
    parser.add_argument("--transfer-panel", type=Path)
    parser.add_argument("--transfer-dataset", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--image")
    parser.add_argument("--base-url")
    parser.add_argument("--model")
    parser.add_argument("--budget", type=int, default=24000)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--embedding-dir", type=Path)
    parser.add_argument("--memory-profile", choices=(PRODUCT, candidate.CONFIGURED, "hybrid", *SKILL_PROFILES),
                        default="hybrid")
    parser.add_argument("--baseline", choices=("no_memory", "skill_nudge", *STREAM_ICL_BASELINES), default="no_memory")
    parser.add_argument("--stream-icl-model-dir", type=Path)
    parser.add_argument("--shared-auxiliary", action="store_true")
    parser.add_argument("--generation-gate", type=Path)
    parser.add_argument("--formation-max-tokens", type=int)
    parser.add_argument("--max-support-chars", type=int, help="Body budget for additional formation evidence")
    parser.add_argument("--example-limit", type=int, default=0,
                        help="Maximum successful prior tool examples delivered with skills")
    parser.add_argument("--no-related-support", action="store_false", dest="include_related_support",
                        help="Only use the current episode as support. Existing revision targets remain available.")
    parser.add_argument("--smoke", action="store_true")
    tiers.arguments(parser, online=True)
    candidate.arguments(parser)
    args = parser.parse_args()
    if args.formation_max_tokens is None:
        args.formation_max_tokens = FORMATION_MAX_TOKENS if args.shared_auxiliary else 4096
    if args.shared_auxiliary and args.formation_max_tokens != FORMATION_MAX_TOKENS:
        parser.error("Shared DBBench requires the same memory-model output limit as Advanced")
    uses_stream_icl = args.baseline in STREAM_ICL_BASELINES
    if args.shared_auxiliary:
        if not uses_stream_icl or args.stream_icl_model_dir is not None or not args.local_archive:
            parser.error("Shared DBBench requires a persistent SDK candidate and native streamICL control")
    elif uses_stream_icl != (args.stream_icl_model_dir is not None):
        parser.error("StreamICL controls require a local model directory")
    if args.generation_gate and (not args.shared_auxiliary or not (args.generation_gate / "limit").is_file()):
        parser.error("A DBBench generation gate requires shared auxiliary and an initialized gate")
    gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    selection = candidate.request(args)
    if bool(selection) != (args.memory_profile == candidate.CONFIGURED):
        parser.error("Configured memory profile requires a candidate assembly")
    if selection and (not args.embedding_dir or (args.split == "dev" and not args.screen)):
        parser.error("Configured DBBench candidates require host embedding and a development screen or frozen holdout")
    if args.local_archive and (not args.screen or args.split != "dev" or args.output.exists()):
        parser.error("A local DBBench archive requires a fresh development trajectory")
    shared_manifest = args.embedding_dir / "manifest.json" if args.shared_auxiliary else None
    stream_model = args.embedding_dir if shared_manifest else args.stream_icl_model_dir
    panel, tables = freeze_panel(args.dataset, args.panel, args.seed)
    if args.freeze_only:
        print({key: len(panel[key]) for key in ("dev", "holdout")})
        return
    if args.max_support_chars is not None and (
        args.memory_profile not in SKILL_PROFILES or not args.include_related_support or args.max_support_chars < 1
    ):
        parser.error("Support budget requires enabled related evidence and a positive limit")
    if args.example_limit < 0 or (args.example_limit and args.memory_profile != "trajectory-feedback"):
        parser.error("Examples require a nonnegative limit and trajectory feedback")
    if not args.include_related_support and args.memory_profile not in SKILL_PROFILES:
        parser.error("Related evidence selection requires a trajectory skill profile")
    if not all((args.output, args.image, args.base_url, args.model)):
        parser.error("Model, fixture image, and output are required")
    if args.split == "holdout" and (args.training_receipt is None or args.smoke):
        parser.error("Holdout requires a completed development receipt")
    if (args.transfer_panel or args.transfer_dataset) and args.split != "holdout":
        parser.error("DBBench transfer evaluates frozen memory only")
    transfer_targets, transfer = load_dbbench_transfer(args)
    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model API key: ")
    upstream = args.agentbench.resolve()
    sys.path.insert(0, str(upstream))
    import yaml
    from openai import AsyncOpenAI, OpenAI
    from src.server.tasks.dbbench import task as official
    from src.server.tasks.dbbench import result_processor

    config = upstream / "configs/tasks/dbbench.yaml"
    options = yaml.safe_load(config.read_text())["default"]["parameters"]
    parameters = {"model": args.model, "temperature": 0, "max_tokens": 8192,
                  "extra_body": {"chat_template_kwargs": {"enable_thinking": True}}}
    smoke_count = 6 if args.baseline != "no_memory" else 3
    case_by_index = tables if transfer_targets is None else {item["index"]: item["case"] for item in transfer_targets}
    indices = panel[args.split] if transfer is None else list(case_by_index)
    if args.smoke:
        indices = indices[:smoke_count]
    if args.screen:
        indices = tiers.sample(args, "db", indices, online=True)
    logging.basicConfig(level=logging.ERROR)
    with mysql_fixture(args.image) as fixture:
        protocol = {
            "evaluation": (candidate.evaluation(args, selection) if selection
                           else evaluation(args.memory_profile, args.model, args.embedding_dir, args.budget, args.limit)),
            "bench": "dbbench-std", "mode": "online" if args.split == "dev" else "frozen-holdout",
            "split": args.split, "smoke": args.smoke,
            "environment": execution_environment(), "dataset": DATA_SHA256,
            "panel_sha": digest(args.panel), "seed": args.seed,
            "panel": [{"case": case_by_index[i], "index": i} for i in indices],
            "arm_order": ARM_ORDER,
            "order_helper_sha": digest(Path(__file__).with_name("benchmark_order.py")),
            "checkpoint_sha": digest(Path(__file__).with_name("benchmark_online.py")),
            "session_sha": digest(Path(__file__).with_name("official_alfworld.py")),
            "model": parameters, "base_url": args.base_url, "budget": args.budget,
            "limit": args.limit, "image_id": fixture.image_id, "mysql_version": fixture.version,
            "max_support_chars": args.max_support_chars,
            "memory_profile": args.memory_profile, "example_limit": args.example_limit,
            "include_related_support": args.include_related_support if args.memory_profile in SKILL_PROFILES else None,
            "allow_revisions": True, "max_revision_target_chars": None,
            "baseline": args.baseline,
            "formation_max_tokens": args.formation_max_tokens if args.memory_profile in SKILL_PROFILES else None,
            "official_sha": {path.name: digest(path) for path in (
                config, Path(official.__file__), Path(result_processor.__file__),
            )},
            "harness_sha": digest(Path(__file__)),
            "fixture_sha": digest(Path(__file__).with_name("dbbench_fixture.py")),
            "adapter_sha": digest(Path(__file__).with_name("agentmemorybench_adapter.py")),
            "engine_sha": sha256("".join(
                digest(path) for path in sorted(
                    (Path(__file__).resolve().parents[1] / "src/best_memory").rglob("*.py")
                )
            ).encode()).hexdigest(),
            "embedding": digest(args.embedding_dir / "manifest.json") if args.embedding_dir else None,
        }
        if transfer is not None:
            protocol.update(dataset=transfer["dataset_sha256"], panel_sha=transfer["panel_sha256"], transfer=transfer)
        if selection or uses_stream_icl:
            protocol["feedback_protocol"] = "terminal-environment-reward-v1"
        protocol["execution_receipt_protocol"] = DB_EXECUTION_RECEIPTS
        if uses_stream_icl:
            protocol["baseline_stream_icl"] = stream_icl_protocol(upstream, stream_model,
                                                                  shared_manifest=shared_manifest)
        if shared_manifest:
            protocol["auxiliary_manifest"] = protocol["embedding"]
            protocol["baseline_auxiliary_roles"] = ["embedding"]
        if gate:
            protocol["generation_gate"] = gate.identity
        if args.baseline in ("skill_nudge", "skill_nudge_stream_icl"):
            root = upstream / "memory/skill_nudge"
            protocol["baseline_assets"] = {str(path.relative_to(root)): digest(path) for path in (
                root / "skill_nudge.py", root / "skill_nudge.yaml",
                root / "prompts/selector.txt", root / "prompts/manager.txt",
            )}
            protocol["baseline_model_max_tokens"] = args.formation_max_tokens
            if uses_stream_icl:
                protocol["baseline_skill_limits"] = {"skills": 3, "examples": 2}
        control = tiers.bind(args, protocol, args.baseline)
        training_rows = []
        baseline_state = None
        frozen_assembly = None
        if args.split == "holdout":
            training_rows, baseline_state, protocol["training_sha"], frozen_assembly = load_dbbench_training(
                args.training_receipt, protocol, panel, tables, transfer_targets=transfer_targets,
            )
        rows = []
        pending = None
        prior_assembly = None
        if args.output.exists():
            previous = read_checkpoint(args.output.read_bytes())
            if selection:
                prior_assembly = previous["protocol"].pop("candidate_assembly")
            if previous["protocol"] != protocol:
                raise ValueError("Checkpoint protocol differs")
            rows = previous["rows"]
            pending = previous["pending"]
            if args.split == "dev":
                baseline_state = previous["baseline_state"]
            elif baseline_state != previous["baseline_state"] or any(
                row["formation_outputs"] or row.get("formation_calls") or row.get("processor_runs") for row in rows
            ):
                raise ValueError("Holdout memory differs from frozen training")
        orders = task_orders(protocol)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        controller = SimpleNamespace(background_task=no_background_work)
        # 官方评分只需要字面量解析；保持其正常输入语义并禁用表达式执行。
        with patch.object(official, "create_controller", return_value=controller), \
             patch.object(official, "MySQLDatabase", side_effect=lambda _: FixtureDatabase(fixture)), \
             patch.object(result_processor, "eval", literal_eval, create=True), \
             OpenAI(base_url=args.base_url, api_key=key, timeout=90, max_retries=0) as client, \
             ThreadPoolExecutor(max_workers=1) as executor, ExitStack() as stack:
            task = official.DBBenchTask(
                name="dbbench-std", data_file=str(args.transfer_dataset or args.dataset), concurrency=1,
                max_round=options["max_round"], env_options={}, tools=options["tools"],
            )
            replay_rows = rows if args.split == "dev" else training_rows
            baseline = None
            skill_generation = []
            baseline_embeddings = []
            answer_generation = []
            formation_gateway = None
            if shared_manifest:
                # streamICL 的编码 Runner 与原生记忆对象都归同一执行线程。
                embeddings_context = shared_stream_icl(shared_manifest)
                baseline_embeddings = executor.submit(embeddings_context.__enter__).result()
                stack.callback(lambda: executor.submit(embeddings_context.__exit__, None, None, None).result())
                if args.baseline != "stream_icl":
                    skill_generation = stack.enter_context(native_skill_generation(args.base_url, args.model, gate))
                answer_generation = stack.enter_context(native_answer_generation(client, args.model, gate))
            if args.baseline == "stream_icl" and not control:
                baseline = executor.submit(
                    NativeStreamICL, upstream, stream_model, baseline_state,
                ).result()
            elif args.baseline != "no_memory" and not control:
                baseline = executor.submit(
                    NativeSkillNudge, upstream, args.model, args.base_url, key, args.formation_max_tokens,
                    few_shot_model=stream_model,
                ).result()
                if baseline_state is not None:
                    executor.submit(baseline.restore, baseline_state).result()
            formation_client = None
            formation = None
            measured = None
            trajectory_model = None
            if selection:
                formation_client = AsyncOpenAI(base_url=args.base_url, api_key=key, timeout=180, max_retries=0)
                if shared_manifest:
                    formation_gateway = Gateway(formation_client, args.model, gate)
                measured = candidate.MeasuredModel(formation_gateway or formation_client, args.model)
                trajectory_model = TrajectoryModel(measured, [
                    item for row in replay_rows for item in row["formation_outputs"]
                ])
                formation = trajectory_model.formation
            elif args.memory_profile in SKILL_PROFILES:
                formation_client = AsyncOpenAI(base_url=args.base_url, api_key=key, timeout=180, max_retries=2)
                model = OpenAIModel(
                    formation_client, args.model, max_tokens=args.formation_max_tokens,
                    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                )
                formation = ReplayableFormationModel(model, [
                    item for row in replay_rows for item in row["formation_outputs"]
                ])
            # SQLite 与同步 runner 的所有操作须在创建连接的同一线程完成。
            memory = executor.submit(AgentMemoryBenchMemory, {
                "session_order": args.session_order, "pairs": args.pair_events,
                "evidence_plugin": args.evidence_plugin,
                "budget": args.budget, "limit": args.limit, "embedding_dir": args.embedding_dir,
                "max_support_chars": protocol["max_support_chars"],
                "profile": args.memory_profile, "curator_model": trajectory_model if selection else formation,
                "candidate": (args, selection) if selection else None,
                "archive_task": "dbbench-std",
                "include_related_support": args.include_related_support, "example_limit": args.example_limit,
                "allow_revisions": protocol["allow_revisions"],
                "max_revision_target_chars": protocol["max_revision_target_chars"],
            }).result()
            try:
                if selection:
                    assembly = json.loads(json.dumps(memory.candidate_assembly))
                    if prior_assembly is not None and prior_assembly != assembly:
                        raise ValueError("Configured DBBench assembly changed on resume")
                    if frozen_assembly is not None and frozen_assembly != assembly:
                        raise ValueError("Configured DBBench holdout changed the training assembly")
                    protocol["candidate_assembly"] = assembly
                def remember(result):
                    reward = result["environment_reward"] if selection else None
                    executed = result["executed_calls"] if selection and memory.execution is not None else None
                    return executor.submit(
                        memory.update_memory, "dbbench-std", result["history"],
                        {} if selection else task_feedback(result), observed_reward=reward, executed_calls=executed,
                    ).result()

                for row in replay_rows:
                    feedback = row["arms"]["best_memory"]
                    if type(feedback["correct"]) is bool:
                        runs = remember(feedback)
                        if selection and runs != row["processor_runs"]:
                            raise ValueError("Configured DBBench replay changed processor output")
                if formation is not None:
                    formation.finish_replay()
                stores = {"best_memory": memory, args.baseline: baseline.memory if baseline else None}
                for index in indices[len(rows):]:
                    if args.local_archive:
                        executor.submit(memory.set_archive_episode, index).result()
                    pending = pending or {"case": case_by_index[index], "index": index,
                                          "category": task.dataset[index][0]["type"][0], "arms": {}}
                    arms = pending["arms"]
                    for name in orders[index]:
                        if name in arms:
                            continue
                        if name == args.baseline and control:
                            arms[name] = control[index]["arms"][name]
                            continue
                        own_start = len(memory.auxiliary.audit) if shared_manifest else 0
                        other_start = len(baseline_embeddings)
                        skill_start = len(skill_generation)
                        answer_start = len(answer_generation)
                        generation_start = len(formation_gateway.audit) if formation_gateway else 0
                        result, history = evaluate(task, index, client, parameters, options["tools"], stores[name], executor)
                        if name == "best_memory":
                            result["recall_ms"] = memory.take_timings()
                            if selection:
                                result.update(memory.take_recall_usage())
                        if shared_manifest:
                            result["answer_generation"] = answer_generation[answer_start:]
                            if name == "best_memory":
                                result["auxiliary_audit"] = memory.auxiliary.audit[own_start:]
                                result["recall_generation"] = formation_gateway.audit[generation_start:]
                            else:
                                result["memory_generation"] = skill_generation[skill_start:]
                                events = baseline_embeddings[other_start:]
                                if any(not event["verified_response"] for event in events):
                                    raise ValueError("streamICL continued after failed DBBench retrieval")
                                result["auxiliary_audit"] = events
                        arms[name] = {**result, "history": history}
                        save_checkpoint(args.output, protocol, rows, baseline_state, pending)
                    # 任一臂中途失败时从上一题的记忆快照恢复。已完成的动作无需再次请求模型。
                    start = len(formation.records) if formation else 0
                    before_formation = measured.calls if measured else 0
                    processor_runs = []
                    preparation = {}
                    own_start = len(memory.auxiliary.audit) if shared_manifest else 0
                    other_start = len(baseline_embeddings)
                    skill_start = len(skill_generation)
                    generation_start = len(formation_gateway.audit) if formation_gateway else 0
                    if args.split == "dev":
                        for name, mechanism in stores.items():
                            arm = arms[name]
                            if mechanism is not None and type(arm["correct"]) is bool:
                                if name == "best_memory":
                                    updating = monotonic()
                                    runs = remember(arm)
                                    preparation["update_ms"] = (monotonic() - updating) * 1000
                                    processor_runs = runs
                                elif isinstance(baseline, NativeStreamICL):
                                    executor.submit(baseline.update, "dbbench-std", arm).result()
                                else:
                                    feedback = task_feedback(arm)
                                    if uses_stream_icl:
                                        feedback["reward"] = arm["environment_reward"]
                                    executor.submit(mechanism.update_memory, "dbbench-std", arm["history"], feedback).result()
                        if baseline is not None:
                            baseline_state = executor.submit(baseline.snapshot).result()
                    if shared_manifest:
                        events = baseline_embeddings[other_start:]
                        if any(not event["verified_response"] or event.get("indexed") != 1 for event in events):
                            raise ValueError("streamICL continued after failed DBBench indexing")
                        preparation.update(formation_auxiliary_audit=memory.auxiliary.audit[own_start:],
                                           formation_generation=formation_gateway.audit[generation_start:],
                                           baseline_formation_generation=skill_generation[skill_start:],
                                           baseline_formation_auxiliary_audit=events)
                    usage = ({"formation_calls": measured.calls - before_formation,
                              "processor_runs": processor_runs,
                              "recall_calls": arms["best_memory"]["recall_calls"]} if selection else {})
                    rows.append({**pending, **usage, **preparation,
                                 "formation_outputs": formation.records[start:] if formation else []})
                    pending = None
                    save_checkpoint(args.output, protocol, rows, baseline_state)
                    print(len(rows), "/", len(indices), index,
                          {name: arm["correct"] for name, arm in arms.items()}, flush=True)
            finally:
                try:
                    if formation_client is not None:
                        executor.submit(memory.runner.run, formation_client.close()).result()
                finally:
                    executor.submit(memory.close).result()
                    if baseline is not None:
                        executor.submit(baseline.close).result()
        if not args.smoke and not args.screen:
            from paired_round_report import paired

            summary = paired(rows, args.baseline, "best_memory")
            print(json.dumps(summary))
            if summary["valid"] < 100:
                raise RuntimeError("Fewer than 100 jointly valid database tasks")


if __name__ == "__main__":
    main()
