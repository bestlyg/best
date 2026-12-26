"""声明式记忆层数据契约（consumes_layers / produces_layers）解析与装配校验。"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from ..ports import SpaceProcessor
from ..runtime import PluginRuntime
from .schema import EngineConfig

SOURCE_LAYER = "source"


@dataclass(frozen=True, slots=True)
class LayerNode:
    """一次装配中某个处理器或宿主持久化生产者的记忆层契约。"""

    name: str
    plugin_id: str
    role: str
    consumes_layers: tuple[str, ...] = ()
    produces_layers: tuple[str, ...] = ()
    eager: bool = False


@dataclass(frozen=True, slots=True)
class MissingUpstream:
    """某个处理器消费的记忆层在当前装配中没有任何上游生产者。"""

    processor: str
    plugin_id: str
    missing_layers: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EagerOrderIssue:
    """eager_processors 中下游消费者排在了上游生产者之前，写入时会白跑一轮。"""

    consumer: str
    producer: str
    layer: str


@dataclass(frozen=True, slots=True)
class LayerContractReport:
    """整套装配的记忆演化图与静态数据契约校验结果。"""

    produced_layers: tuple[str, ...]
    external_layers: tuple[str, ...]
    nodes: tuple[LayerNode, ...]
    missing_upstream: tuple[MissingUpstream, ...]
    eager_order_issues: tuple[EagerOrderIssue, ...]
    topological_order: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.missing_upstream and not self.eager_order_issues

    def summary(self) -> str:
        parts: list[str] = []
        for item in self.missing_upstream:
            layers = ", ".join(item.missing_layers)
            parts.append(
                f"processor '{item.processor}' ({item.plugin_id}) consumes layer(s) [{layers}] "
                "with no producer in this configuration"
            )
        for issue in self.eager_order_issues:
            parts.append(
                f"eager processor '{issue.consumer}' consumes layer '{issue.layer}' before "
                f"producer '{issue.producer}' runs"
            )
        return "; ".join(parts)


def _normalize_layers(raw: object) -> tuple[str, ...]:
    if not raw or not isinstance(raw, (tuple, list, set, frozenset)):
        return ()
    seen: list[str] = []
    for item in raw:
        if isinstance(item, str) and item and item not in seen:
            seen.append(item)
    return tuple(seen)


def _topological_order(nodes: Sequence[LayerNode]) -> tuple[str, ...]:
    proc_nodes = [n for n in nodes if n.role == "processor"]
    if len(proc_nodes) <= 1:
        return tuple(n.name for n in proc_nodes)
    order_index = {n.name: i for i, n in enumerate(proc_nodes)}
    producers_by_layer: dict[str, list[str]] = {}
    for node in proc_nodes:
        for layer in node.produces_layers:
            producers_by_layer.setdefault(layer, []).append(node.name)

    edges: dict[str, set[str]] = {n.name: set() for n in proc_nodes}
    indegree: dict[str, int] = {n.name: 0 for n in proc_nodes}
    for consumer in proc_nodes:
        for layer in consumer.consumes_layers:
            for producer in producers_by_layer.get(layer, ()):
                if producer != consumer.name and consumer.name not in edges[producer]:
                    edges[producer].add(consumer.name)
                    indegree[consumer.name] += 1

    ready = deque(sorted((name for name, deg in indegree.items() if deg == 0), key=order_index.__getitem__))
    ordered: list[str] = []
    while ready:
        current = ready.popleft()
        ordered.append(current)
        newly_ready: list[str] = []
        for nxt in edges[current]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                newly_ready.append(nxt)
        if newly_ready:
            merged = sorted((*ready, *newly_ready), key=order_index.__getitem__)
            ready = deque(merged)
    for node in proc_nodes:
        if node.name not in ordered:
            ordered.append(node.name)
    return tuple(ordered)


def validate_layer_contracts(
    runtime: PluginRuntime,
    config: EngineConfig,
    *,
    external_layers: Iterable[str] = (),
    strict: bool = False,
) -> LayerContractReport:
    """根据已装配插件的 consumes_layers / produces_layers 校验数据层契约与执行顺序。"""
    ext = _normalize_layers(tuple(external_layers))
    binding_ids = {b.name: b.plugin_id for b in config.bindings}
    eager_set = frozenset(config.eager_processors)
    processor_set = frozenset(config.processors)

    nodes: list[LayerNode] = []
    produced: list[str] = [SOURCE_LAYER, *ext]
    produced_set: set[str] = set(produced)

    # 1. 收集所有具名处理器的消费与产出层
    for name in config.processors:
        instance = runtime.instances.get(name)
        if not isinstance(instance, SpaceProcessor):
            continue
        consumes = _normalize_layers(getattr(instance, "consumes_layers", ()))
        produces = _normalize_layers(getattr(instance, "produces_layers", ()))
        nodes.append(
            LayerNode(
                name=name,
                plugin_id=binding_ids.get(name, type(instance).__name__),
                role="processor",
                consumes_layers=consumes,
                produces_layers=produces,
                eager=name in eager_set,
            )
        )
        for layer in produces:
            if layer not in produced_set:
                produced.append(layer)
                produced_set.add(layer)

    # 2. 收集非处理器形态的宿主记录型生产者（如 action.trace、evidence.feedback、tree.summary）
    for binding in config.bindings:
        if binding.name in processor_set:
            continue
        instance = runtime.instances.get(binding.name)
        if instance is None:
            continue
        # 仅当该绑定不是某处理器的私有 reviewer/curator，或显式独立产出层时计入生产者
        produces = _normalize_layers(getattr(instance, "produces_layers", ()))
        if not produces:
            continue
        # Reviewer / Curator 只有被某个已注册 processor 绑定时才真正运行，不单独当作独立生产者
        from ..plugins.formation.contracts import Curator, Reviewer

        if isinstance(instance, (Reviewer, Curator)):
            continue
        nodes.append(
            LayerNode(
                name=binding.name,
                plugin_id=binding.plugin_id,
                role="producer",
                consumes_layers=_normalize_layers(getattr(instance, "consumes_layers", ())),
                produces_layers=produces,
                eager=False,
            )
        )
        for layer in produces:
            if layer not in produced_set:
                produced.append(layer)
                produced_set.add(layer)

    # 3. 校验缺失上游生产者
    missing: list[MissingUpstream] = []
    for node in nodes:
        if node.role != "processor" or not node.consumes_layers:
            continue
        unmet = tuple(layer for layer in node.consumes_layers if layer not in produced_set)
        if unmet:
            missing.append(MissingUpstream(node.name, node.plugin_id, unmet))

    # 4. 校验 eager_processors 执行顺序（上游 eager 生产者不应排在下游 eager 消费者之后）
    node_by_name = {n.name: n for n in nodes if n.role == "processor"}
    eager_issues: list[EagerOrderIssue] = []
    seen_produced: set[str] = {SOURCE_LAYER, *ext}
    for n in nodes:
        if n.role == "producer":
            seen_produced.update(n.produces_layers)
    eager_names = [name for name in config.eager_processors if name in node_by_name]
    for idx, name in enumerate(eager_names):
        node = node_by_name[name]
        later = eager_names[idx + 1 :]
        for layer in node.consumes_layers:
            if layer in seen_produced:
                continue
            for later_name in later:
                later_node = node_by_name[later_name]
                if layer in later_node.produces_layers:
                    eager_issues.append(EagerOrderIssue(name, later_name, layer))
                    break
        seen_produced.update(node.produces_layers)

    report = LayerContractReport(
        produced_layers=tuple(produced),
        external_layers=ext,
        nodes=tuple(nodes),
        missing_upstream=tuple(missing),
        eager_order_issues=tuple(eager_issues),
        topological_order=_topological_order(nodes),
    )
    if strict and not report.ok:
        raise ValueError(f"Invalid memory layer contract: {report.summary()}")
    return report
