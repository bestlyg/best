"""AgentMemoryBench 同步 MemoryMechanism 协议的 best-memory 适配器。"""

from __future__ import annotations

import asyncio
import atexit
from collections import Counter
from collections.abc import Mapping, Sequence
from contextlib import AsyncExitStack, contextmanager, nullcontext
from contextvars import copy_context
from datetime import UTC, datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
from unittest.mock import patch

from configured_candidate import CONFIGURED, open_candidate, reference
from local_evaluation import RecallArchive, history_directory, save_history, save_question, write_json
from product_baseline import BUDGET, LIMIT, PRODUCT, product_memory

from best_memory import (
    AccessContext,
    Claim,
    Layer,
    MemoryRecord,
    MemoryRef,
    Revision,
    Source,
    SourceRef,
    SpaceRef,
    create_memory,
)
from best_memory.models import identity
from best_memory.plugins.experience.completion import ExecutionMemory
from best_memory.plugins.experience.feedback import ExecutionFeedback
from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig
from best_memory.plugins.retrieval.expansion import AdjacentSourceExpander, SourceLineageExpander
from best_memory.plugins.retrieval.chunking import ContextualChunker, SlidingTextChunker
from best_memory.plugins.retrieval.ranking import CrossEncoderRanker, SourceProjectionRanker
from best_memory.plugins.retrieval.retrievers import IndexedSourceRetriever, LexicalRetriever
from best_memory.plugins.retrieval.transitions import request_ids
from best_memory.ports import Model, ModelOutputLimitError

SKILL_PROFILES = ("trajectory-skill", "trajectory-feedback")
OUTCOME_PREDICATE = "trajectory.outcome"
SCORED_TRAJECTORY_STATES = frozenset({
    "completed", "task limit reached", "agent invalid action", "agent validation failed",
})


class ReplayableFormationModel(Model):
    """记录形成响应、可重试的输出触顶和请求指纹，恢复时逐条核验。"""

    def __init__(self, delegate: Model, records):
        self.delegate = delegate
        self.records = list(records)
        self.cursor = 0
        self.replaying = True

    async def _record(self, request, call):
        request_sha = sha256(json.dumps(request, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        if self.cursor < len(self.records):
            record = self.records[self.cursor]
            if record["request_sha"] != request_sha:
                raise ValueError("Formation replay request differs")
            self.cursor += 1
            if record.get("error") == "ModelOutputLimitError":
                raise ModelOutputLimitError("Recorded formation output limit")
            return record["response"]
        if self.replaying:
            raise ValueError("Formation replay has no matching response")
        try:
            response = await call()
        except ModelOutputLimitError:
            # Reviewer 会在此后拆分原请求。恢复时先重放同一个异常，才能到达相同子请求。
            self.records.append({"request_sha": request_sha, "error": "ModelOutputLimitError"})
            self.cursor += 1
            raise
        self.records.append({"request_sha": request_sha, "response": response})
        self.cursor += 1
        return response

    async def complete(self, system: str, prompt: str) -> str:
        return await self._record(["text", system, prompt], lambda: self.delegate.complete(system, prompt))

    async def complete_json(self, system: str, prompt: str, *, schema: dict[str, object]):
        return await self._record(
            ["json", system, prompt, schema], lambda: self.delegate.complete_json(system, prompt, schema=schema),
        )

    def finish_replay(self):
        """只有完整消费冻结的响应序列之后才允许生成新的形成结果。"""
        if self.cursor != len(self.records):
            raise ValueError("Formation replay was incomplete")
        self.replaying = False


class TrajectoryModel:
    """只在消费可见轨迹时记录形成响应，查询模型请求不能进入形成回放。"""

    def __init__(self, model, records):
        self.model = model
        self.delegate = SimpleNamespace(complete=model.complete, complete_json=model.complete_json)
        self.formation = ReplayableFormationModel(self.delegate, records)
        self.observing = False

    @contextmanager
    def instrument(self):
        """在评估侧记录形成，SDK 仍接收与其他面板相同的模型插件实例。"""
        with (
            patch.object(self.model, "complete", self.complete),
            patch.object(self.model, "complete_json", self.complete_json),
        ):
            yield self.model

    async def complete(self, system, prompt):
        method = self.formation if self.observing else self.delegate
        return await method.complete(system, prompt)

    async def complete_json(self, system, prompt, *, schema):
        method = self.formation if self.observing else self.delegate
        return await method.complete_json(system, prompt, schema=schema)


class NativeSkillNudge:
    """加载官方 SkillNudge 实现，隔离本轮技能文件并保存冻结的原生运行状态。"""

    def __init__(
        self, upstream: Path, model: str, base_url: str, key: str, max_tokens: int, *,
        few_shot_model: Path | None = None,
    ):
        import yaml
        from memory.skill_nudge.skill_nudge import SkillNudgeMemory, load_skill_nudge_from_yaml

        self.directory = TemporaryDirectory(prefix="native-skill-nudge-")
        root = Path(self.directory.name)
        config = yaml.safe_load((upstream / "memory/skill_nudge/skill_nudge.yaml").read_text())
        options = config["skill_nudge"]
        if options["few_shot"]["enabled"]:
            raise ValueError("Expected the pinned SkillNudge configuration")
        options["selector_model_name"] = options["manager_model_name"] = model
        options["skill_storage_path"] = str(root / "skills.jsonl")
        options["few_shot"]["storage_path"] = str(root / "fewshots.jsonl")
        if few_shot_model is not None:
            # 论文组合复用官方 few_shot 的轨迹检索，表 4 使用 2 条轨迹和 3 条技能。
            options["max_selected_skills"] = 3
            options["few_shot"].update(enabled=True, top_k=2, embedding_model=str(few_shot_model.resolve()))
        path = root / "config.yaml"
        path.write_text(yaml.safe_dump(config))
        llm = {"base_url": base_url, "api_key": key, "body": {
            "model": model, "temperature": 0, "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
        }}
        with patch.object(SkillNudgeMemory, "_load_llm_config", return_value=llm):
            self.memory = load_skill_nudge_from_yaml(str(path))
        if few_shot_model is not None and self.memory._few_shot_rag is None:
            raise ValueError("Native SkillNudge few-shot retriever failed to initialize")

    def snapshot(self):
        """原生库文件与尚未整理的反馈窗口共同构成可恢复的在线状态。"""
        state = {"skills": self.memory.config.skill_storage_path.read_text(),
                 "counter": self.memory._samples_since_last_nudge,
                 "review_window": self.memory._review_window}
        if self.memory.config.few_shot_enabled:
            state["fewshots"] = self.memory.config.few_shot_storage_path.read_text()
        return state

    def restore(self, state):
        """恢复已实际形成的库，避免对独立留出重新调用经理模型。"""
        self.memory.config.skill_storage_path.write_text(state["skills"])
        self.memory._samples_since_last_nudge = state["counter"]
        self.memory._review_window = list(state["review_window"])
        if self.memory.config.few_shot_enabled:
            self.memory.config.few_shot_storage_path.write_text(state["fewshots"])
            self.memory._init_fewshot_rag_if_needed()
            if self.memory._few_shot_rag is None:
                raise ValueError("Native SkillNudge few-shot state could not be restored")

    def close(self):
        self.directory.cleanup()


class DialogueComposer(BudgetComposer):
    """在已按相关性选中的对话中恢复时间与同会话消息顺序。"""

    async def compose(self, request, ranked):
        selected = await super().compose(request, ranked)
        return sorted(selected, key=lambda item: (
            item.occurred_at.timestamp() if item.occurred_at else 0.0,
            min((ref.source_id for ref in item.sources), default=""),
        ))


def trajectory_locator(session, index, row):
    """仅从当前可见消息映射全部调用标识。单条请求对应多个结果时仍保留一份原文。"""
    locator = {"session": session, "ordinal": index, "role": row["role"]}
    if row["role"] == "assistant" and (calls := row.get("tool_calls")):
        locator["pair_role"] = "request"
        if len(calls) == 1:
            locator["pair_id"] = calls[0]["id"]
        else:
            locator["pair_ids"] = [call["id"] for call in calls]
    elif row["role"] == "tool":
        locator.update(pair_id=row["tool_call_id"], pair_role="response")
    return locator


class AgentMemoryBenchMemory:
    """用于官方同步 runner 的独立进程内记忆实例。"""

    def __init__(self, config: Mapping, *, replay_cache=None):
        self.budget = config.get("budget", 90000)
        self.limit = config.get("limit", 400)
        self.embedding_dir = config.get("embedding_dir")
        self.reranker_dir = config.get("reranker_dir")
        self.profile = config.get("profile", "hybrid")
        self.curator_model = config.get("curator_model")
        self.candidate = config.get("candidate")
        self.archive_task = config.get("archive_task")
        self.archive_directory = None
        self.archive = None
        self.archive_step = 0
        self.archive_episode = None
        self.example_limit = config.get("example_limit", 0)
        if type(self.example_limit) is not int or self.example_limit < 0:
            raise ValueError("Example limit must be a nonnegative integer")
        if self.example_limit and self.profile != "trajectory-feedback":
            raise ValueError("Action examples require trajectory feedback")
        self.max_support_chars = config.get("max_support_chars")
        if self.max_support_chars is not None and self.profile not in SKILL_PROFILES:
            raise ValueError("Support selection requires a trajectory skill profile")
        self.allow_revisions = config.get("allow_revisions", True)
        self.include_related_support = config.get("include_related_support", True)
        self.max_revision_target_chars = config.get("max_revision_target_chars")
        self.resources = AsyncExitStack()
        self.auxiliary = None
        self.execution = None
        self.candidate_assembly = None
        self.recall_ms = []
        self.recall_calls = 0
        self.processor_runs = []
        self.recall_deliveries = []
        if self.profile == PRODUCT and (
            not self.embedding_dir or self.reranker_dir or self.curator_model is not None
            or (self.budget, self.limit) != (BUDGET, LIMIT)
        ):
            raise ValueError("Product adapter requires frozen SDK inputs")
        if self.profile not in (PRODUCT, CONFIGURED, "hybrid", "hybrid-window", "hybrid-rerank", *SKILL_PROFILES):
            raise ValueError("Unknown memory profile")
        if self.profile == "hybrid-window" and not self.embedding_dir:
            raise ValueError("Window profile requires embedding")
        if self.profile == "hybrid-rerank" and not (self.embedding_dir and self.reranker_dir):
            raise ValueError("Rerank profile requires embedding and reranker assets")
        if self.profile in SKILL_PROFILES and self.curator_model is None:
            raise ValueError("Trajectory skill profile requires a curator model")
        if self.profile == "trajectory-feedback" and self.embedding_dir:
            raise ValueError("Trajectory feedback profile uses lexical skill retrieval")
        if (
            type(self.budget) is not int
            or self.budget < 1
            or type(self.limit) is not int
            or self.limit < 1
        ):
            raise ValueError("Invalid retrieval limits")
        self.augmented: dict[str, tuple[str, str]] = {}
        self.runner = asyncio.Runner()
        try:
            self.memory = self.runner.run(self._start(session_order=config.get("session_order", False),
                                                      pairs=config.get("pairs", False), replay_cache=replay_cache,
                                                      evidence_plugin=config.get("evidence_plugin")))
        except BaseException:
            try:
                self.runner.run(self.resources.aclose())
            finally:
                self.runner.close()
            raise
        atexit.register(self.close)

    async def _start(self, *, session_order, pairs, replay_cache, evidence_plugin):
        embedding = None
        args, selection = self.candidate or (None, None)
        if getattr(args, "shared_auxiliary", False):
            from auxiliary_models import open_shared_auxiliary

            self.auxiliary = embedding = await self.resources.enter_async_context(
                open_shared_auxiliary(self.embedding_dir / "manifest.json", retry_transport=True)
            )
        elif self.embedding_dir:
            from onnx_embedding import LocalE5

            embedding = LocalE5(Path(self.embedding_dir), cache_queries=self.profile not in (PRODUCT, CONFIGURED))
            if self.profile == PRODUCT:
                # 仅由离线回放显式传入。原生答题和正式评估不使用跨运行缓存。
                embedding.passage_cache = replay_cache
                return await self.resources.enter_async_context(product_memory(
                    embedding, session_order=session_order, pairs=pairs, evidence_plugin=evidence_plugin,
                ))
        if self.profile == CONFIGURED:
            if getattr(args, "local_archive", False):
                if not self.archive_task:
                    raise ValueError("A local AgentMemoryBench archive requires a trajectory scope")
                self.archive_directory = history_directory(args, self.archive_task)
            model = self.resources.enter_context(self.curator_model.instrument())
            app, _, self.candidate_assembly = await self.resources.enter_async_context(open_candidate(
                args, selection, embedding, model=model, checkpointed=True,
                storage_root=self.archive_directory,
            ))
            memory = app.engine
            if self.archive_directory:
                self.archive = RecallArchive(memory.recall_strategy)
            if app.runtime.ports.get("execution_memory"):
                self.execution = app.runtime.unique("execution_memory", ExecutionMemory)

            async def record_processor(event):
                self.processor_runs.append({"name": event.processor, "records": len(event.refs)})

            memory.events.subscribe("processor.completed", record_processor)
            return memory
        memory = create_memory(formation=self.profile not in SKILL_PROFILES, embedding=embedding)
        # 轨迹来源用内容摘要标识，按该标识排序会打乱技能的相关性顺序。
        if self.profile not in SKILL_PROFILES:
            memory.recall_strategy.composer = DialogueComposer()
        if embedding is not None:
            memory.processors.clear()
            memory.eager_processors = ()
            memory.recall_strategy.chunker = SlidingTextChunker(max_chars=800, overlap=160)
        memory.recall_strategy.retrievers = (IndexedSourceRetriever(memory.store), *memory.recall_strategy.retrievers)
        memory.recall_strategy.expanders = (AdjacentSourceExpander(memory.store),)
        if self.profile == "hybrid-rerank":
            from onnx_embedding import LocalBgeReranker

            memory.recall_strategy.ranker = CrossEncoderRanker(
                LocalBgeReranker(Path(self.reranker_dir)), max_candidates=320,
            )
        if self.profile == "hybrid-window":
            from best_memory.plugins.formation.processors import WindowProcessor

            memory.processors["window"] = WindowProcessor(size=4)
            memory.eager_processors = ("window",)
            memory.recall_strategy.chunker = ContextualChunker(memory.recall_strategy.chunker)
            memory.recall_strategy.expanders = (SourceLineageExpander(limit=80),)
            memory.recall_strategy.ranker = SourceProjectionRanker()
        if self.profile in SKILL_PROFILES:
            from best_memory.plugins.formation.processors import CurateProcessor
            from best_memory.plugins.formation.curators import EvidenceCurator
            from best_memory.plugins.support import BudgetedSupportSelector, SupportBudget

            support = None
            if self.max_support_chars is not None:
                support = BudgetedSupportSelector(SupportBudget(self.max_support_chars))

            memory.processors["skill"] = CurateProcessor(EvidenceCurator(
                memory.store, self.curator_model, transitions={"episode": "skill"},
                outcome_claim=OUTCOME_PREDICATE if self.profile == "trajectory-feedback" else None,
                allow_revisions=self.allow_revisions, include_related_support=self.include_related_support,
                support_selector=support,
                max_revision_target_chars=self.max_revision_target_chars,
            ))
        if self.profile == "trajectory-feedback":
            memory.recall_strategy.retrievers = (
                LexicalRetriever(memory.store, layers=(Layer.SKILL,), include_sources=False),
            )
            if self.example_limit:
                from best_memory.plugins.experience.actions import ActionExampleConfig, ActionExampleCurator

                memory.processors["examples"] = CurateProcessor(
                    ActionExampleCurator(ActionExampleConfig(OUTCOME_PREDICATE), memory.store)
                )
                memory.recall_strategy.retrievers += (
                    LexicalRetriever(memory.store, layers=("example",), memory_title_only=True,
                                     include_sources=False),
                )
                memory.recall_strategy.composer = BudgetComposer(
                    CompositionConfig(layer_limits={"example": self.example_limit})
                )
            memory.recall_strategy.expanders = ()
        return await self.resources.enter_async_context(memory)

    @staticmethod
    def _access(task):
        space = SpaceRef("agentmemorybench", task)
        return space, AccessContext(
            "agentmemorybench", "benchmark", frozenset({space}), frozenset({space})
        )

    def _original(self, task: str, content: str) -> str:
        previous = self.augmented.get(task)
        return previous[1] if previous and previous[0] == content else content

    def _messages(self, task, history):
        rows = []
        for message in history:
            row = getattr(message, "root", message)
            if isinstance(row, Mapping):
                content = row.get("content")
                role = row.get("role")
                if isinstance(content, str) and role in ("user", "assistant"):
                    rows.append((role, self._original(task, content)))
        return rows

    def use_memory(self, task: str, messages: list[dict]) -> list[dict]:
        """保持官方消息列表与角色顺序，只补充最后一条用户请求的上下文。"""
        if not messages:
            return messages
        positions = [
            i
            for i, row in enumerate(messages)
            if row.get("role") == "user" and isinstance(row.get("content"), str)
        ]
        if not positions:
            return messages
        pos = positions[-1]
        query = self._original(task, messages[pos]["content"])
        _, access = self._access(task)
        from smoke import evidence_text

        prefix, suffix = "Memories:\n\n", "\n\n"

        def overhead(item, index):
            header = len(evidence_text((item,))) - len(item.text) if self.embedding_dir else 0
            return header + (1 if index else len(prefix) + len(suffix))

        # 一次性计入标题和分隔符。交付顺序完全由组装插件决定。
        start = monotonic()
        model = self.curator_model.model if self.profile == CONFIGURED else None
        calls = model.calls if model else 0
        try:
            with (self.archive.capture() if self.archive else nullcontext((None, {}))) as (trace, recall_state):
                evidence = self.runner.run(self.memory.recall(
                    access, query, self.budget, limit=self.limit, overhead=overhead, trace=trace,
                ), context=copy_context() if self.archive else None)
        finally:
            if model:
                self.recall_calls += model.calls - calls
        self.recall_ms.append((monotonic() - start) * 1000)
        if self.profile == CONFIGURED:
            self.recall_deliveries.append({
                "layers": dict(Counter(item.layer or "source" for item in evidence)),
                "refs": [reference(item.ref) for item in evidence],
            })
        context = evidence_text(evidence) if self.embedding_dir else "\n".join(item.text for item in evidence)
        output = [dict(row) for row in messages]
        augmented = prefix + context + suffix + query if context else query
        self.augmented[task] = (augmented, query)
        output[pos]["content"] = augmented
        if self.archive_directory:
            self.archive_step += 1
            save_question(self.archive_directory, self.archive_step, question={"text": query},
                          context=context, selected=evidence, recall=recall_state, requests={"messages": output},
                          results={"episode": self.archive_episode, "message_index": pos,
                                   "recall_ms": self.recall_ms[-1]})
        return output

    def set_archive_episode(self, index):
        """关联本次注入和原生评估回执中的任务序号。"""
        self.archive_episode = index

    def update_memory(self, task: str, history: Sequence, result: Mapping, *, observed_reward=None,
                      executed_calls: Mapping[str, Mapping[str, str]] | None = None):
        """接收可见历史。自定义装配回报这次写入实际完成的处理器。"""
        space, access = self._access(task)
        trajectory = None
        feedback = self.profile == "trajectory-feedback"
        status, reward = result.get("status"), result.get("reward", 0)
        if executed_calls and (self.execution is None or observed_reward is None
                               or result.get("type") == "session_injection"):
            raise ValueError("Execution receipts require a configured completion and an observed outcome")
        receipts = []
        if result.get("type") == "session_injection":
            if observed_reward is not None:
                raise ValueError("Execution feedback requires a completed trajectory")
            messages = self._messages(task, history)
            if not messages:
                return []
            session = int(result["session_id"])
            occurred_at = None
            for _, content in messages:
                header = re.fullmatch(r"--- Session \d+ started at (.+) ---", content)
                if header:
                    occurred_at = datetime.strptime(
                        header.group(1), "%I:%M %p on %d %B, %Y"
                    ).replace(tzinfo=UTC)
                    break
            sources = [
                Source(
                    SourceRef(space, "inline", f"session-{session:08d}:{i:08d}", "1"),
                    {"session": str(session), "ordinal": i},
                    role,
                    occurred_at,
                    content,
                )
                for i, (role, content) in enumerate(messages)
            ]
        elif self.profile in (PRODUCT, CONFIGURED) or ("locomo" not in task.casefold() and (
            (not feedback and status == "completed" and reward > 0)
            or (feedback and status in SCORED_TRAJECTORY_STATES
                and type(reward) in (int, bool) and reward in (0, 1))
        )):
            # 轨迹保留观察、工具请求与反馈，结果可沿原始证据回读。
            messages = []
            for message in history:
                row = getattr(message, "root", message)
                if not isinstance(row, Mapping) or row.get("role") not in (
                    "user",
                    "assistant",
                    "tool",
                ):
                    continue
                item = ({key: row[key] for key in ("role", "content", "tool_calls", "tool_call_id", "name")
                         if key in row} if self.profile in (PRODUCT, CONFIGURED) else dict(row))
                if isinstance(item.get("content"), str):
                    item["content"] = self._original(task, item["content"])
                messages.append(item)
            if executed_calls:
                linked = {i: row["tool_call_id"] for i, row in enumerate(messages)
                          if row["role"] == "tool" and row.get("tool_call_id") in executed_calls}
                if len(linked) != len(executed_calls) or set(linked.values()) != executed_calls.keys():
                    raise ValueError("Expected exactly one tool observation per execution receipt")
                for index, call_id in linked.items():
                    messages[index]["executed_call"] = dict(executed_calls[call_id])
            if not messages:
                return []
            claims = ()
            title = "Successful task trajectory"
            if feedback:
                success = bool(reward)
                messages.append({"role": "environment", "outcome": {"status": status, "reward": int(success)}})
                claims = (Claim(OUTCOME_PREDICATE, success, {"status": status}),)
                title = "Successful task trajectory" if success else "Failed task trajectory"
            paragraphs = [json.dumps(row, ensure_ascii=False, sort_keys=True) for row in messages]
            content = "\n".join(paragraphs)
            trajectory_id = identity("trajectory", content)
            sources = []
            requests = {}
            for index, (row, text) in enumerate(zip(messages, paragraphs, strict=True)):
                ref = SourceRef(space, "inline", f"trajectory-{trajectory_id}:{index:08d}", "1")
                locator = trajectory_locator(trajectory_id, index, row)
                # 只从当前轨迹内已出现的调用填入精确引用，重复 ID 不建立新链接。
                if locator.get("pair_role") == "request":
                    for key in request_ids(locator):
                        requests[key] = None if key in requests else ref
                elif locator.get("pair_role") == "response" and (parent := requests.get(locator["pair_id"])):
                    locator["request_ref"] = {"source_id": parent.source_id, "source_version": parent.source_version}
                sources.append(Source(ref, locator, row["role"], None, text))
            if executed_calls:
                receipts = [sources[index].ref for index in linked]
            # 推荐版只索引可见历史，评分、成功标签和派生经验不参与记忆形成。
            if self.profile not in (PRODUCT, CONFIGURED):
                trajectory = MemoryRecord(
                    MemoryRef(space, trajectory_id, 1),
                    Layer.EPISODE,
                    title,
                    "trajectory",
                    "agent",
                    None,
                    content,
                    sources=tuple(source.ref for source in sources),
                    claims=claims,
                )
        else:
            return
        if self.profile == CONFIGURED:
            self.processor_runs = []
            self.curator_model.observing = True
            try:
                if self.execution is not None and observed_reward is not None:
                    if type(observed_reward) not in (int, float) or observed_reward not in (0, 1):
                        raise ValueError("Expected a binary outcome from the live environment")
                    observed_reward = int(observed_reward)
                    key = identity("observed-execution-outcome", trajectory_id, str(observed_reward))
                    receipt = Source(SourceRef(space, "inline", key, "1"), {}, "environment", None,
                                     json.dumps({"reward": observed_reward}))
                    self.runner.run(self.memory.observe(access, space, [*sources, receipt]))
                    outcome = ExecutionFeedback(trajectory_id, bool(observed_reward), (receipt.ref,), observed_reward)
                    self.runner.run(self.execution.complete(
                        self.memory, access, [row.ref for row in sources], outcome, execution_receipts=receipts,
                    ))
                else:
                    self.runner.run(self.memory.observe(access, space, sources))
                self.runner.run(self.memory.sync_index(access, space))
            finally:
                self.curator_model.observing = False
            return self.processor_runs
        self.runner.run(self.memory.observe(access, space, sources))
        if trajectory is not None:
            self.runner.run(
                self.memory.publish(access, Revision(trajectory, 0, trajectory.ref.memory_id))
            )
            if self.example_limit:
                self.runner.run(self.memory.run_processor(access, space, "examples"))
            if self.profile in SKILL_PROFILES:
                self.runner.run(self.memory.run_processor(access, space, "skill"))
        if self.embedding_dir:
            self.runner.run(self.memory.sync_index(access, space))

    def take_timings(self):
        """按任务归档召回耗时，恢复训练轨迹时不重计。"""
        timings, self.recall_ms = self.recall_ms, []
        return timings

    def take_recall_usage(self):
        """按任务交付顺序归档，避免把回放请求计入后续任务。"""
        usage = {"recall_calls": self.recall_calls, "recall_deliveries": self.recall_deliveries}
        self.recall_calls, self.recall_deliveries = 0, []
        return usage

    def close(self):
        """关闭同步 runner 持有的异步引擎。"""
        if self.memory is not None:
            try:
                if self.archive_directory:
                    _, access = self._access(self.archive_task)
                    args, _ = self.candidate
                    self.runner.run(save_history(self.archive_directory, self.archive_task, self.memory, access))
                    if args.output.is_file():
                        write_json(self.archive_directory / "trajectory.json", {
                            "case": self.archive_task, "receipt": os.path.relpath(args.output, self.archive_directory),
                        })
            finally:
                try:
                    self.runner.run(self.resources.aclose())
                finally:
                    self.runner.close()
                    self.memory = None


def load_best_memory_from_yaml(config_path: str) -> AgentMemoryBenchMemory:
    """读取官方注册表传来的 YAML 配置。"""
    import yaml

    with Path(config_path).open(encoding="utf-8") as stream:
        return AgentMemoryBenchMemory(yaml.safe_load(stream) or {})
