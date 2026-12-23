"""用同一任务的成对执行结果学习整组证据的相对收益。"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from math import isfinite
from types import MappingProxyType
from typing import TYPE_CHECKING

from ...models import Evidence, ReadScope, Ref, SourceRef, SpaceRef
from ...recall_session import CompositionDecision, RecallRequest, record_composition_choice
from ...text import project_spans, terms
from ..experience.feedback import ExecutionFeedback
from .composition import EvidenceComposer

if TYPE_CHECKING:
    from ...engine import MemoryEngine


@dataclass(frozen=True, slots=True)
class ExecutionPair:
    """宿主在同一任务初态、模型和预算下，只替换实际交付的证据后取得的两份回执。"""

    query: str
    baseline: tuple[Evidence, ...]
    alternative: tuple[Evidence, ...]
    baseline_result: ExecutionFeedback
    alternative_result: ExecutionFeedback
    input_offsets: Mapping[SpaceRef, int] = field(kw_only=True)

    def __post_init__(self) -> None:
        if not isinstance(self.input_offsets, Mapping) or not self.input_offsets or any(
            not isinstance(space, SpaceRef) or type(seq) is not int or seq < 0
            for space, seq in self.input_offsets.items()
        ):
            raise ValueError("Expected input change offsets for the replay spaces")
        object.__setattr__(self, "input_offsets", MappingProxyType(dict(self.input_offsets)))

    async def verify(self, engine: MemoryEngine, access: ReadScope) -> None:
        """离线重新核验两臂的引用、原文区间和结果来源，拒绝缺项或已撤回样本。"""
        left, right = self.baseline_result, self.alternative_result
        if not self.query.strip() or not self.baseline or not self.alternative:
            raise ValueError("Expected a query and two nonempty evidence sets")
        if not left.environment_id or left.environment_id != right.environment_id:
            raise ValueError("Paired executions require the same explicit environment")
        items = self.baseline + self.alternative
        observations = set(left.observations) | set(right.observations)
        if not all(isinstance(ref, SourceRef) for ref in observations):
            raise ValueError("Expected source references for execution observations")
        refs = {item.ref for item in items} | observations
        inputs = {item.ref for item in items} | {ref for item in items for ref in item.sources}
        if not self.input_offsets.keys() <= access.read_spaces or any(
            not access.permits(ref) for ref in inputs | observations
        ) or any(item.request_only for item in items):
            raise PermissionError("Training inputs are outside the allowed scope or are request-only")
        if not observations.isdisjoint(inputs):
            raise ValueError("Execution results cannot be their own input")
        await self._verify_cutoff(engine, inputs, observations)
        current = await engine.read_evidence_batch(access, refs, query=self.query)
        if {row.ref for row in current} != refs or any(
            row.request_only or not engine._model_eligible(row.sources) for row in current
        ):
            raise PermissionError("Training evidence or observations are unavailable")
        by_ref = {row.ref: row for row in current}
        for item in items:
            row = by_ref[item.ref]
            if item.spans:
                if any(span.end_char > len(row.text) for span in item.spans):
                    raise ValueError("Evidence range exceeds source length")
                row = project_spans(row, item.spans)
            if (row.text, row.sources) != (item.text, item.sources):
                raise ValueError("Training evidence does not match the recorded version")

    async def _verify_cutoff(self, engine: MemoryEngine, inputs: set[Ref], observations: set[SourceRef]) -> None:
        """按空间变更日志校验实际提交顺序，回填的业务时间不改变当时的可见性。"""
        store = engine.store
        spaces = {ref.space for ref in inputs | observations}
        if not spaces <= self.input_offsets.keys():
            raise ValueError("A replay space is missing its input change offset")
        for space in spaces:
            cutoff = self.input_offsets[space]
            missing = {ref for ref in inputs if ref.space == space}
            earlier = cutoff + 1
            while missing and (events := await store.changes_before(space, earlier, 256)):
                missing.difference_update(event.object_ref for event in events)
                earlier = events[-1].seq
            if missing:
                raise ValueError("Training evidence was not committed at the replay input cutoff")

            remaining = {ref for ref in observations if ref.space == space}
            later = cutoff
            while remaining and (events := await store.changes(space, later, 256)):
                remaining.difference_update(event.object_ref for event in events)
                later = events[-1].seq
            if remaining:
                raise ValueError("Execution observations were not committed after the replay input cutoff")


def _features(query: set[str], items: Sequence[Evidence]) -> tuple[float, ...]:
    """仅编码组合关系，不把查询原词、来源标识或任务名称写入参数。"""
    bodies = [set(terms(item.text)) for item in items]
    union = set().union(*bodies)
    anchors = set().union(*(body for body in bodies if body & query)) - query
    # 未直接命中问题的段落可能通过共同实体补全另一段，不等于语义已被证实。
    bridges = sum(body.isdisjoint(query) and not body.isdisjoint(anchors) for body in bodies)
    originals = {item.ref for item in items if isinstance(item.ref, SourceRef)}
    grounded = sum(not isinstance(item.ref, SourceRef) and bool(originals.intersection(item.sources))
                   for item in items)
    size = sum(map(len, bodies))
    return (len(query & union) / max(1, len(query)), 1 - len(union) / size if size else 0.0,
            bridges / len(items), grounded / len(items))


def _contrast(query: str, baseline: Sequence[Evidence], alternative: Sequence[Evidence]) -> tuple[float, ...]:
    words = set(terms(query))
    return tuple(b - a for a, b in zip(_features(words, baseline), _features(words, alternative), strict=True))


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


@dataclass(frozen=True, slots=True)
class PairedUtility:
    """冻结的成对岭回归模型。仅在训练范围内、预估收益超过门槛时切换策略。"""

    tenant_id: str
    space_ids: tuple[str, ...]
    coverage: float
    repetition: float
    bridge: float
    grounding: float
    min_gain: float = 0.05

    def __post_init__(self) -> None:
        if (not isinstance(self.tenant_id, str) or not self.tenant_id
                or not isinstance(self.space_ids, (list, tuple)) or not self.space_ids
                or any(not isinstance(s, str) or not s for s in self.space_ids)):
            raise ValueError("Expected a tenant and nonempty training spaces")
        if len(set(self.space_ids)) != len(self.space_ids):
            raise ValueError("Expected distinct training spaces")
        object.__setattr__(self, "space_ids", tuple(sorted(self.space_ids)))
        if any(type(x) not in (int, float) or not isfinite(x) for x in (*self.weights, self.min_gain)):
            raise ValueError("Expected finite utility parameters")
        if not 0 <= self.min_gain <= 1:
            raise ValueError("Expected a minimum gain between zero and one")

    @property
    def weights(self) -> tuple[float, ...]:
        """权重顺序与覆盖、重复、跨段连接、原文支持四项特征一致。"""
        return self.coverage, self.repetition, self.bridge, self.grounding

    def gain(self, query: str, baseline: Sequence[Evidence], alternative: Sequence[Evidence]) -> float:
        """估计替换整个组合的收益。只供同配置内比较，返回值未经概率校准。"""
        if not baseline or not alternative:
            raise ValueError("Expected two nonempty evidence sets")
        return _dot(self.weights, _contrast(query, baseline, alternative))

    @classmethod
    async def fit(
        cls, engine: MemoryEngine, access: ReadScope, pairs: Iterable[ExecutionPair], *, min_gain: float = 0.05,
    ) -> PairedUtility:
        """按执行去重，拟合成功差值。平局也约束模型，不将成功归因给每一条记忆。"""
        executions: set[str] = set()
        observed: set[SourceRef] = set()
        # 递推最小二乘，初始逆矩阵为 I，等价于单位 L2 正则。只保留四维充分统计量。
        inverse = [[float(i == j) for j in range(4)] for i in range(4)]
        weights = [0.0] * 4
        for pair in pairs:
            left, right = pair.baseline_result, pair.alternative_result
            for result in (left, right):
                if result.execution_id in executions or not observed.isdisjoint(result.observations):
                    raise ValueError("Training requires distinct executions and independent observations")
                executions.add(result.execution_id)
                observed.update(result.observations)
            await pair.verify(engine, access)
            x = _contrast(pair.query, pair.baseline, pair.alternative)
            update = [_dot(row, x) for row in inverse]
            scale = 1 + _dot(x, update)
            residual = int(right.succeeded) - int(left.succeeded) - _dot(weights, x)
            for i, value in enumerate(update):
                weights[i] += value * residual / scale
                for j, other in enumerate(update):
                    inverse[i][j] -= value * other / scale
        if not executions:
            raise ValueError("Expected at least one execution pair")
        return cls(access.tenant_id, tuple(s.space_id for s in access.read_spaces), *weights, min_gain=min_gain)


class PairedUtilityComposer(EvidenceComposer):
    """在同一次授权召回内比较两套完整组装结果，不合并两侧片段或改写正文。"""

    def __init__(self, config: PairedUtility, baseline: EvidenceComposer, alternative: EvidenceComposer):
        self.config = config
        self.baseline = baseline
        self.alternative = alternative

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        model = self.config
        if (request.access.tenant_id != model.tenant_id
                or tuple(sorted(s.space_id for s in request.access.read_spaces)) != model.space_ids
                or request.historical or any(item.delivery_group or item.request_only for item in ranked)
                or not any(model.weights)):
            record_composition_choice("paired_utility", alternative=False)
            return await self.baseline.compose(request, ranked)

        async def run(composer: EvidenceComposer):
            # 暂存两臂的选材原因，只向外发布实际采用的一臂。
            log: list[tuple[CompositionDecision, Ref]] = []
            scoped = request
            if request.composition is not None:
                scoped = replace(request, composition=lambda decision, ref: log.append((decision, ref)))
            return await composer.compose(scoped, ranked), log

        chosen, decisions = await run(self.baseline)
        switched = False
        # 只在原方案发生取舍时尝试替换。特征与排列顺序无关，同一组原文不必重复分词。
        if chosen and len(chosen) < len(ranked):
            other, other_decisions = await run(self.alternative)
            changed = {(e.ref, e.spans) for e in chosen} != {(e.ref, e.spans) for e in other}
            if other and changed and model.gain(request.query, chosen, other) > model.min_gain:
                chosen, decisions = other, other_decisions
                switched = True
        record_composition_choice("paired_utility", alternative=switched)
        if request.composition is not None:
            for decision, ref in decisions:
                request.composition(decision, ref)
        return chosen
