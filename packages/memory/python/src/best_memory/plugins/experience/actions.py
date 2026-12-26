"""从已结束的任务提取有工具响应的操作，分别记录成功示例和可选的失败尝试。"""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
import json
from itertools import islice, zip_longest
from math import fsum
from typing import Literal

from ...models import (
    AccessContext, Claim, CommitReceipt, Evidence, Expansion, JSON, Layer, MemoryRecord, MemoryRef, ReadScope,
    Ref, Revision, SourceRef, TextSpan, identity,
)
from ...ports import EvidenceExpander, SemanticStore
from ...text import json_array_item_spans, json_object_fields, project_spans, terms
from ..formation.contracts import Curator
from .feedback import EXECUTION_ENVIRONMENT, EXECUTION_OUTCOME, ExecutionFeedback


ACTION_SOURCES = "execution.action_sources"
ACTION_RECEIPTS = "execution.action_receipts"
ACTION_LESSON_STEPS = "execution.actions"
ACTION_PRECEDING_OBSERVATIONS = "execution.preceding_observations"


@dataclass(frozen=True, slots=True)
class ActionExampleConfig:
    """配置任务结果谓词、失败尝试及成功示例的任务正文。"""

    outcome_claim: str
    record_failures: bool = False
    from_trace: bool = False
    compact_request: bool = False

    def __post_init__(self):
        if not isinstance(self.outcome_claim, str) or not self.outcome_claim.strip():
            raise ValueError("Action examples require an outcome predicate")
        if type(self.record_failures) is not bool:
            raise ValueError("Expected boolean record_failures")
        if type(self.from_trace) is not bool:
            raise ValueError("Expected boolean from_trace")
        if type(self.compact_request) is not bool or (self.compact_request and not self.from_trace):
            raise ValueError("Compact examples require an action trace")


def _valid_call(value: object) -> bool:
    """动作参数沿用工具协议中的原始字符串。"""
    return (isinstance(value, dict) and value.keys() == {"name", "arguments"}
            and isinstance(value["name"], str) and bool(value["name"].strip())
            and isinstance(value["arguments"], str))


def _extract_actions(
    messages: Sequence[str], receipt_offsets: frozenset[int] = frozenset(),
) -> tuple[str, list[dict[str, object]], list[list[int]]]:
    """按原始调用顺序整理动作，仅接受宿主指定的工具返回作为实际执行回执。"""
    request = None
    calls = {}
    executed = {}
    positions: dict[str, list[int]] = {}
    for offset, line in enumerate(messages):
        message = json.loads(line)
        if not isinstance(message, dict):
            raise ValueError("Expected a trajectory message")
        role = message.get("role")
        if offset in receipt_offsets and role != "tool":
            raise ValueError("Execution receipt must be a tool response")
        if role == "user" and request is None:
            request = message.get("content")
            if not isinstance(request, str) or not request.strip():
                raise ValueError("Expected a nonempty task request")
        elif role == "assistant":
            tools = message.get("tool_calls", [])
            if not isinstance(tools, list) or (tools and request is None):
                raise ValueError("Expected tool calls after the task request")
            for call in tools:
                if not isinstance(call, dict):
                    raise ValueError("Expected a tool call")
                key = call.get("id")
                function = call.get("function")
                if (not isinstance(key, str) or not key or key in calls or not isinstance(function, dict)
                        or not isinstance(function.get("name"), str) or not function["name"]
                        or not isinstance(function.get("arguments"), str)):
                    raise ValueError("Invalid or ambiguous trajectory action")
                # 只投影这两个字段，不将扩展元数据、观察或助手正文写入示例。
                calls[key] = {"arguments": function["arguments"], "name": function["name"]}
                positions[key] = [offset]
        elif role == "tool":
            key = message.get("tool_call_id")
            if not isinstance(key, str) or key not in calls:
                raise ValueError("Tool observation without a preceding call")
            positions[key].append(offset)
            if offset in receipt_offsets:
                call = message.get("executed_call")
                if not _valid_call(call):
                    raise ValueError("Execution receipt requires a valid executed_call")
                if key in executed and executed[key] != call:
                    raise ValueError("Conflicting executed calls for the same tool call")
                executed[key] = call
    if not request:
        raise ValueError("Missing task request")
    observed = [key for key in calls if len(positions[key]) > 1]
    actions = []
    for key in observed:
        proposal = calls[key]
        actual = executed.get(key, proposal)
        action = dict(actual)
        if receipt_offsets:
            action["execution_confirmed"] = key in executed
        if actual != proposal:
            action["proposed"] = proposal
        actions.append(action)
    return request, actions, [positions[key] for key in observed]


def _tool_call_spans(text: str) -> dict[str, TextSpan]:
    """定位原始助手消息中各调用对象的绝对区间。"""
    fields = json_object_fields(text, ("role", "tool_calls"))
    calls, field = fields["tool_calls"]
    if fields["role"][0] != "assistant" or not isinstance(calls, list):
        raise ValueError("Expected an assistant message with tool calls")
    spans: dict[str, TextSpan] = {}
    for call, span in zip(calls, json_array_item_spans(text, field, len(calls)), strict=True):
        key = call.get("id") if isinstance(call, dict) else None
        if not isinstance(key, str) or not key or key in spans:
            raise ValueError("Invalid or ambiguous trajectory action")
        spans[key] = span
    return spans


def _action_source_group(
    record: MemoryRecord, offsets: object, *, receipts: frozenset[int] | None = None,
) -> tuple[SourceRef, ...]:
    """按精确顺序取一个调用及其返回，可只保留宿主确认的返回版本。"""
    if not isinstance(offsets, list) or len(offsets) < 2:
        return ()
    if any(type(i) is not int or not 0 <= i < len(record.sources) for i in offsets):
        return ()
    if offsets != sorted(set(offsets)):
        return ()
    call, *responses = offsets
    if receipts is not None:
        responses = [i for i in responses if i in receipts]
    return tuple(record.sources[i] for i in (call, *responses)) if responses else ()


def _action_receipts(record: MemoryRecord, required: bool) -> frozenset[int] | None:
    """区分未限制的原始观察和没有任何已确认执行的轨迹。"""
    return next((frozenset(claim.value) for claim in record.claims if claim.predicate == ACTION_RECEIPTS),
                frozenset() if required else None)


def _lesson_step_indices(lesson: MemoryRecord) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """直接引用与形成时提供的前置观察共享同一精确父轨迹。"""
    steps = next((claim.value for claim in lesson.claims if claim.predicate == ACTION_LESSON_STEPS), None)
    if (not isinstance(steps, list) or not steps or any(type(step) is not int or step < 0 for step in steps)
            or steps != sorted(set(steps))):
        return (), ()
    preceding = next((claim.value for claim in lesson.claims
                      if claim.predicate == ACTION_PRECEDING_OBSERVATIONS), [])
    if (not isinstance(preceding, list)
            or any(type(step) is not int or step <= 0 or step not in steps for step in preceding)):
        return (), ()
    earlier = tuple(sorted({step - 1 for step in preceding}.difference(steps)))
    return tuple(steps), earlier


@dataclass(frozen=True, slots=True)
class ActionObservationExpansionConfig:
    """限制参与补查的经验、工具返回总数及示例动作选择规则。"""

    max_observations: int = 2
    step_selection: Literal["endpoints", "query_overlap", "trajectory_order"] = "endpoints"
    max_anchors: int = 1
    layers: tuple[Literal["example", "skill", "caution"], ...] = ("example",)
    require_execution_receipts: bool = False

    def __post_init__(self) -> None:
        if type(self.max_observations) is not int or self.max_observations < 1:
            raise ValueError("Action observation expansion requires a positive response limit")
        if type(self.max_anchors) is not int or self.max_anchors < 1:
            raise ValueError("Action observation expansion requires a positive anchor limit")
        if (not isinstance(self.layers, (list, tuple)) or not self.layers
                or any(layer not in ("example", "skill", "caution") for layer in self.layers)
                or len(set(self.layers)) != len(self.layers)):
            raise ValueError("Expected distinct action observation layers")
        if type(self.require_execution_receipts) is not bool:
            raise ValueError("Expected boolean require_execution_receipts")
        if self.step_selection not in ("endpoints", "query_overlap", "trajectory_order"):
            raise ValueError("Unknown action observation step selection")
        object.__setattr__(self, "layers", tuple(self.layers))


def _query_steps(text: str, count: int, query: str) -> tuple[int, ...]:
    """以示例正文中的实际动作选材，相同词在多步出现时降低其权重。"""
    query_terms = {term for term in terms(query) if not term.isdecimal()}
    if not query_terms:
        return ()
    try:
        actions, _ = json_object_fields(text, ("actions",))["actions"]
    except (KeyError, ValueError, RecursionError):
        return ()
    if not isinstance(actions, list) or len(actions) != count:
        return ()
    matches = []
    for action in actions:
        if (not isinstance(action, dict) or not isinstance(action.get("name"), str)
                or not isinstance(action.get("arguments"), str)):
            return ()
        matches.append(query_terms.intersection(terms(f"{action['name']} {action['arguments']}")))
    frequency = Counter(term for match in matches for term in match)
    return tuple(sorted(
        (step for step, match in enumerate(matches) if match),
        key=lambda step: (-fsum(1 / frequency[term] for term in sorted(matches[step])), step),
    ))


class ActionObservationExpander(EvidenceExpander):
    """按入选经验顺序交错提出工具观察，交付受当前请求余量约束。"""

    def __init__(self, config: ActionObservationExpansionConfig, store: SemanticStore) -> None:
        self.config = config
        self.store = store

    async def expand(
        self, access: ReadScope, query: str, candidates: Sequence[Evidence], *, allowed_refs: frozenset[Ref] | None,
    ) -> Sequence[Expansion]:
        """只提出原始返回引用，由核心与经验锚点一起复核及计费。"""
        selected = (item for item in candidates if item.layer in self.config.layers and not item.spans
                    and isinstance(item.ref, MemoryRef) and access.permits(item.ref, allowed_refs))
        groups = [await self._observations(access, item, query, allowed_refs)
                  for item in islice(selected, self.config.max_anchors)]
        delivered = {item.ref for item in candidates}
        proposals = []
        for batch in zip_longest(*groups):
            for proposal in batch:
                if proposal is None or proposal.ref in delivered:
                    continue
                proposals.append(proposal)
                delivered.add(proposal.ref)
                if len(proposals) == self.config.max_observations:
                    return tuple(proposals)
        return tuple(proposals)

    async def _observations(
        self, access: ReadScope, anchor: Evidence, query: str, allowed_refs: frozenset[Ref] | None,
    ) -> Iterable[Expansion]:
        """只查询对应真实执行结果、具备出处的动作组。"""
        ref = anchor.ref
        assert isinstance(ref, MemoryRef)
        record = await self.store.record(ref)
        if record is None or record.layer != anchor.layer or len(record.parents) != 1:
            return ()
        parent, = record.parents
        if not access.permits(parent, allowed_refs):
            return ()
        trace = await self.store.record(parent)
        if trace is None or trace.layer != "action_trace":
            return ()
        outcomes = [claim.value for claim in trace.claims if claim.predicate == EXECUTION_OUTCOME]
        if len(outcomes) != 1 or outcomes[0] is not (record.layer != "caution"):
            return ()
        positions = next((claim.value for claim in trace.claims if claim.predicate == ACTION_SOURCES), None)
        if not isinstance(positions, list) or not positions:
            return ()
        if record.layer == "example":
            match self.config.step_selection:
                case "endpoints":
                    steps = tuple(dict.fromkeys((0, len(positions) - 1)))
                case "query_overlap":
                    steps = _query_steps(anchor.text, len(positions), query)
                case "trajectory_order":
                    steps = range(len(positions))
        else:
            cited, earlier = _lesson_step_indices(record)
            if not cited or cited[-1] >= len(positions):
                return ()
            # 剩余预算优先留给直接引用；同一条观察只进入候选一次。
            steps = (*cited, *earlier)
        receipts = _action_receipts(trace, self.config.require_execution_receipts)
        return (
            Expansion(observation, ref, via=parent)
            for step in steps
            if (group := _action_source_group(trace, positions[step], receipts=receipts))
            and all(access.permits(ref, allowed_refs) for ref in group)
            for observation in group[1:]
        )


class ActionTraceRecorder:
    """由宿主在任务结束后按原顺序提交消息引用，只记录有返回的调用，不要求或推断任务结果。"""

    produces_layers = ("action_trace",)
    async def record(
        self, engine, access: AccessContext, refs: Sequence[SourceRef], *,
        allowed_refs: frozenset[Ref] | None = None, feedback: ExecutionFeedback | None = None,
        task_intent: str | None = None, execution_receipts: Sequence[SourceRef] = (),
    ) -> CommitReceipt | None:
        """按序提交 JSON 消息，可附带独立结果依据和首条用户请求中的任务目标。"""
        messages = tuple(refs)
        sources = messages + (feedback.observations if feedback else ())
        if not messages or len(set(sources)) != len(sources) or not all(isinstance(s, SourceRef) for s in sources):
            raise ValueError("Expected distinct trajectory source versions")
        witnessed = frozenset(execution_receipts)
        if len(witnessed) != len(execution_receipts) or not witnessed.issubset(messages):
            raise ValueError("Execution receipts must be distinct trajectory source versions")
        receipt_offsets = frozenset(i for i, source in enumerate(messages) if source in witnessed)
        space = sources[0].space
        if space not in access.write_spaces or any(
            s.space != space or not access.permits(s, allowed_refs) for s in sources
        ):
            raise PermissionError("Trajectory requires one authorized space")
        # 请求和工具参数是逐字摘录。允许生成摘要并不意味着可以保留这些原文字段。
        for source in sources:
            if not engine._connection(source).policy.allows_content_copy:
                raise PermissionError("Source policy forbids retaining trajectory fields")
        hits = await engine.read_evidence_batch(access, sources, allowed_refs=allowed_refs)
        if tuple(hit.ref for hit in hits) != sources:
            raise PermissionError("Ineligible trajectory source")
        request, actions, positions = _extract_actions([hit.text for hit in hits[:len(messages)]], receipt_offsets)
        if task_intent is not None and (
            not isinstance(task_intent, str) or not task_intent.strip() or task_intent not in request
        ):
            raise ValueError("Task intent must be a nonempty excerpt of the first user request")
        if not actions:
            return None
        title = request if task_intent is None else task_intent
        key = identity("action-trace", *(identity(s.connection_id, s.source_id, s.source_version) for s in sources))
        body: dict[str, object] = {"request": request, "observed_actions": actions}
        # 每个下标对应 observed_actions 的一项。第一项是调用消息，其余是按到达顺序的返回。
        claims: tuple[Claim, ...] = (Claim(ACTION_SOURCES, [[*position] for position in positions]),)
        if receipt_offsets:
            claims += (Claim(ACTION_RECEIPTS, sorted(receipt_offsets)),)
        if feedback:
            # 结果只标记整个任务。工具响应确认调用发生，不等于该步正确。
            body["task_succeeded"] = feedback.succeeded
            outcome = {"execution_id": feedback.execution_id, "reward": feedback.reward}
            if feedback.environment_id is not None:
                outcome[EXECUTION_ENVIRONMENT] = feedback.environment_id
            claims += (Claim(EXECUTION_OUTCOME, feedback.succeeded, outcome),)
            key = identity("execution", key, feedback.execution_id)
        existing = await engine.store.record(MemoryRef(space, key, 1))
        if existing and (existing.claims != claims or existing.title != title):
            raise ValueError("Conflicting execution metadata for the same observation versions")
        record = MemoryRecord(
            MemoryRef(space, key, 1), "action_trace", title, access.principal_id, access.principal_id,
            None, json.dumps(body, ensure_ascii=False), sources=sources, claims=claims,
        )
        return await engine.publish(access, Revision(record, 0, key))

    async def read_step(
        self, engine, access: ReadScope, trace: MemoryRef, step: int, *,
        allowed_refs: frozenset[Ref] | None = None, query: str = "", project_calls: bool = False,
        require_execution_receipts: bool = False,
    ) -> tuple[Evidence, ...]:
        """回读原始提议及工具返回，可要求有宿主确认的实际执行回执。"""
        if type(step) is not int or step < 0:
            raise ValueError("Expected a nonnegative action index")
        if not access.permits(trace, allowed_refs):
            return ()
        groups = await self._read_steps(
            engine, access, await engine.store.record(trace), (step,), (trace,), allowed_refs, query, project_calls,
            confirmed=require_execution_receipts,
        )
        return groups[0] if groups else ()

    async def read_lesson_steps(
        self, engine, access: ReadScope, lesson: MemoryRef, *,
        allowed_refs: frozenset[Ref] | None = None, query: str = "", project_calls: bool = False,
        require_execution_receipts: bool = False,
    ) -> tuple[tuple[Evidence, ...], ...]:
        """按原序回读技能的直接及前置观察组。任一来源失效则整批返回空。"""
        if not access.permits(lesson, allowed_refs):
            return ()
        record = await engine.store.record(lesson)
        if record is None or record.layer not in ("skill", "caution") or len(record.parents) != 1:
            return ()
        cited, earlier = _lesson_step_indices(record)
        if not cited:
            return ()
        steps = tuple(sorted((*cited, *earlier)))
        trace, = record.parents
        if not access.permits(trace, allowed_refs):
            return ()
        parent = await engine.store.record(trace)
        if parent is None:
            return ()
        return await self._read_steps(
            engine, access, parent, steps, (lesson, trace), allowed_refs, query, project_calls,
            confirmed=require_execution_receipts, prefer_receipts=True,
        )

    async def read_example_steps(
        self, engine, access: ReadScope, example: MemoryRef, steps: Sequence[int] | None = None, *,
        allowed_refs: frozenset[Ref] | None = None, query: str = "", project_calls: bool = False,
        require_execution_receipts: bool = False,
    ) -> tuple[tuple[Evidence, ...], ...]:
        """按原动作顺序回读成功示例的依据，可指定步骤并要求宿主确认的回执。"""
        requested = None if steps is None else tuple(steps)
        if requested is not None and (
            any(type(step) is not int or step < 0 for step in requested)
            or len(set(requested)) != len(requested)
        ):
            raise ValueError("Expected distinct nonnegative action indices")
        if requested == () or not access.permits(example, allowed_refs):
            return ()
        record = await engine.store.record(example)
        if record is None or record.layer != "example" or len(record.parents) != 1:
            return ()
        trace, = record.parents
        if not access.permits(trace, allowed_refs):
            return ()
        indices = None if requested is None else sorted(requested)
        return await self._read_steps(
            engine, access, await engine.store.record(trace), indices, (example, trace), allowed_refs, query, project_calls,
            confirmed=require_execution_receipts,
        )

    @staticmethod
    async def _read_steps(
        engine, access: ReadScope, record: MemoryRecord | None, steps: Sequence[int] | None,
        anchors: tuple[MemoryRef, ...], allowed_refs: frozenset[Ref] | None, query: str,
        project_calls: bool, *, confirmed: bool, prefer_receipts: bool = False,
    ) -> tuple[tuple[Evidence, ...], ...]:
        """整批复核精确锚点和原始消息版本，复用并行调用的原始消息。"""
        if record is None or record.layer != "action_trace":
            return ()
        receipts = _action_receipts(record, confirmed) if confirmed or prefer_receipts else None
        positions = next((claim.value for claim in record.claims if claim.predicate == ACTION_SOURCES), None)
        if not isinstance(positions, list):
            return ()
        indices = range(len(positions)) if steps is None else steps
        if any(step >= len(positions) for step in indices):
            return ()
        groups: list[tuple[SourceRef, ...]] = []
        for step in indices:
            group = _action_source_group(record, positions[step], receipts=receipts)
            if not group:
                return ()
            groups.append(group)
        refs = tuple(dict.fromkeys((*anchors, *(ref for group in groups for ref in group))))
        evidence = await engine.read_evidence_batch(access, refs, allowed_refs=allowed_refs, query=query)
        if tuple(item.ref for item in evidence) != refs:
            return ()
        checked = {item.ref: item for item in evidence}
        resolved = tuple(tuple(checked[ref] for ref in group) for group in groups)
        if not project_calls:
            return resolved

        spans: dict[Ref, dict[str, TextSpan]] = {}
        projected: list[tuple[Evidence, ...]] = []
        for call, *responses in resolved:
            try:
                if call.ref not in spans:
                    spans[call.ref] = _tool_call_spans(call.text)
                ids: set[str] = set()
                for response in responses:
                    message = json.loads(response.text)
                    if not isinstance(message, dict) or message.get("role") != "tool":
                        return ()
                    key = message.get("tool_call_id")
                    if not isinstance(key, str):
                        return ()
                    ids.add(key)
                if len(ids) != 1:
                    return ()
                key, = ids
                span = spans[call.ref][key]
            except (ValueError, KeyError):
                return ()
            projected.append((project_spans(call, (span,)), *responses))
        return tuple(projected)


class ActionExampleCurator(Curator):
    """以精确经历或行动记录为依据，任务结果不用于判断单个步骤的成败。"""

    def __init__(self, config: ActionExampleConfig, store: SemanticStore):
        self.config = config
        self.store = store

    @property
    def consumes_layers(self) -> tuple[str, ...]:
        return ("action_trace",) if self.config.from_trace else ("episode",)

    @property
    def produces_layers(self) -> tuple[str, ...]:
        return ("example", "failed_attempt") if self.config.record_failures else ("example",)

    def related_layers(self, parent):
        return ()

    async def curate(self, access, parent, event, related=()):
        parent_layer = "action_trace" if self.config.from_trace else Layer.EPISODE
        if parent.layer != parent_layer or parent.use_restrictions or not parent.content:
            return ()
        outcomes = [c.value for c in parent.claims if c.predicate == self.config.outcome_claim]
        if not outcomes:
            return ()
        if len(outcomes) != 1 or type(outcomes[0]) is not bool:
            raise ValueError("Expected one boolean outcome per trajectory")
        succeeded = outcomes[0]
        if not succeeded and not self.config.record_failures:
            return ()
        if self.config.from_trace:
            trace = json.loads(parent.content)
            request, observations = trace["request"], trace["observed_actions"]
            if (trace["task_succeeded"] is not succeeded or not isinstance(request, str) or not request.strip()
                    or not isinstance(observations, list)):
                raise ValueError("Invalid execution trace for an action example")
            actions = []
            for action in observations:
                if not isinstance(action, dict):
                    raise ValueError("Invalid execution trace for an action example")
                effective = {key: action.get(key) for key in ("name", "arguments")}
                if not _valid_call(effective):
                    raise ValueError("Invalid execution trace for an action example")
                if "execution_confirmed" in action:
                    confirmed = action["execution_confirmed"]
                    if type(confirmed) is not bool:
                        raise ValueError("Invalid execution confirmation")
                    effective["execution_confirmed"] = confirmed
                actions.append(effective)
        else:
            request, actions, _ = _extract_actions(parent.content.split("\n"))
        if not actions:
            return ()
        layer = "example" if succeeded else "failed_attempt"
        key = identity(layer, parent.ref.memory_id)
        space = parent.ref.space
        title = parent.title if self.config.from_trace else request
        compact = self.config.compact_request and succeeded
        # 只有来自原任务的标题可代替完整请求，完整正文仍由父轨迹保存。
        if compact and title not in request:
            raise ValueError("Compact example title must occur in the original task request")
        qualifiers: dict[str, JSON] = {}
        if compact:
            qualifiers["request_projection"] = "title"
        elif succeeded:
            # 正文可能单独存储，使用已发布的格式标记识别待升级的完整示例。
            qualifiers["outcome_in_body"] = True
        claims = (Claim(self.config.outcome_claim, succeeded, qualifiers),)
        # 正文独立交付时也要携带可信任务结果，结果不说明每个动作都成功。
        body = (
            {"request": title if compact else request, "actions": actions, "task_succeeded": True}
            if succeeded else {"request": request, "task_succeeded": False, "attempted_actions": actions}
        )
        content = json.dumps(body, ensure_ascii=False, separators=(",", ":") if compact else None)
        current = await self.store.current(MemoryRef(space, key, 1))
        if current:
            previous = await self.store.record(current)
            if previous is not None and previous.parents == (parent.ref,) and previous.claims == claims:
                return ()
        version = current.version if current else 0
        record = MemoryRecord(
            MemoryRef(space, key, version + 1), layer, title, parent.subject, parent.speaker,
            parent.occurred_at, content, parents=(parent.ref,), claims=claims,
        )
        operation = identity("action-example", event.event_id, key, str(version))
        return (Revision(record, version, operation),)
