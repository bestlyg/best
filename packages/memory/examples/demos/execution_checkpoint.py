"""从宿主执行器回读当前工具结果与待满足的约束，只用于本次模型调用。"""

import asyncio
from dataclasses import dataclass
import json

from best_memory import (
    BestMemory, ReadScope, ReadStatus, Source, SourceQuery, SourceReadResult, SourceRef, SpaceRef, builtin_registry,
)
from best_memory.plugins.injection import ContextRequest, InjectionRule, Lifetime
from best_memory.plugins.views.contracts import ViewPlan
from best_memory.plugins.views.planning import ViewStrategy
from best_memory.ports import QueryableSourceProvider
from best_memory.runtime import EmptyConfig


@dataclass(frozen=True, slots=True)
class RunPosition:
    """调用方请求的执行标识与预期工具序号。"""

    run_id: str
    step: int

    def __post_init__(self) -> None:
        if not isinstance(self.run_id, str) or not self.run_id or type(self.step) is not int or self.step < 1:
            raise ValueError("Invalid execution position")


@dataclass(frozen=True, slots=True)
class Checkpoint:
    """由业务执行器根据已确认的工具回执更新。"""

    step: int
    remaining: tuple[str, ...]
    observation: str

    def render(self) -> str:
        return json.dumps({"remaining_constraints": self.remaining, "latest_tool_result": self.observation},
                          ensure_ascii=False)


class ConfirmedRuns(QueryableSourceProvider):
    """从宿主状态表读取当前版本，拒绝跨主体或过期的执行位置。"""

    provider_id = "confirmed-runs"
    query_model = RunPosition

    def __init__(self, runs: dict[tuple[SpaceRef, str, str], Checkpoint]):
        self.runs = runs

    def current(self, access: ReadScope, space: SpaceRef, run_id: str) -> Checkpoint | None:
        return self.runs.get((space, access.principal_id, run_id)) if space in access.read_spaces else None

    async def search(self, connection, request, access, query, limit):
        position = RunPosition(**request.parameters)
        state = self.current(access, request.space, position.run_id)
        if state is None or state.step != position.step:
            return ()
        ref = SourceRef(request.space, connection.connection_id, position.run_id, str(state.step))
        return (Source(ref, {}, "host", None, state.render()),)

    async def read_many(self, connection, refs, access):
        results = []
        for source in refs:
            ref = source.ref
            state = self.current(access, ref.space, ref.source_id)
            if state is None:
                results.append(SourceReadResult(ref, ReadStatus.DENIED))
            elif str(state.step) != ref.source_version:
                results.append(SourceReadResult(ref, ReadStatus.CHANGED, actual_version=str(state.step)))
            else:
                results.append(SourceReadResult(ref, ReadStatus.OK, state.render(), ref.source_version))
        return results


class ExecutionContext(ViewStrategy):
    """只接收运行标识，正文由具备服务端权限的提供方补齐。"""

    def __init__(self, space: SpaceRef):
        self.space = space

    async def resolve(self, request: ContextRequest, access: ReadScope) -> ViewPlan:
        fields = request.data
        if self.space not in access.read_spaces or not isinstance(fields, dict):
            return ViewPlan(())
        try:
            position = RunPosition(**fields)
        except (TypeError, ValueError):
            return ViewPlan(())
        query = SourceQuery(self.space, "execution-state", {"run_id": position.run_id, "step": position.step})
        rule = InjectionRule("execution-checkpoint", query, Lifetime.REQUEST, owner=request.request_id, required=True)
        return ViewPlan((), (rule,))


def execution_memory(space: SpaceRef, runs: dict[tuple[SpaceRef, str, str], Checkpoint]) -> BestMemory:
    """装配同一个 SDK 或 HTTP 实例，留存交由动态连接策略。"""
    registry = builtin_registry()
    registry.add("host.confirmed-runs", "source", EmptyConfig, lambda _: ConfirmedRuns(runs))
    registry.add("host.execution-context", "view", EmptyConfig, lambda _: ExecutionContext(space))
    return BestMemory({
        "bindings": {
            "runs": {"plugin_id": "host.confirmed-runs"},
            "policy": {"plugin_id": "host.execution-context"},
            "execution": {"plugin_id": "view.service", "dependencies": {"strategy": "policy", "providers": []}},
        },
        "providers": ["source", "runs"],
        "connections": {"execution-state": {"provider_id": "confirmed-runs", "policy": {
            "persist_reference": False, "persist_content": False, "index_content": False,
            "persist_derivations": False, "recheck_access_on_use": True,
        }}},
        "views": {"execution": "execution"},
    }, registry, environ={})


async def main():
    space = SpaceRef("demo", "operations")
    access = ReadScope("demo", "operator", {space})
    key = (space, "operator", "monthly-export")
    runs = {key: Checkpoint(1, ("核对导出的币种列",), "已找到本月账单。")}
    async with execution_memory(space, runs) as memory:
        first = ContextRequest("first", "继续导出", data={"run_id": key[2], "step": 1})
        result = await memory.resolve_context("execution", access, first, 640)
        item, = result.items
        assert item.evidence.request_only and item.evidence.ref.source_id != key[2]
        print(item.text)
        runs[key] = Checkpoint(2, ("提交人工复核",), "已核对币种列。")
        previous = await memory.resolve_context("execution", access, first, 640)
        assert not previous.items and previous.missing[0].required
        next_request = ContextRequest("second", first.query, data={"run_id": key[2], "step": 2})
        updated = await memory.resolve_context("execution", access, next_request, 640)
        print(updated.items[0].text)
        assert not await memory.engine.store.candidates(access)


if __name__ == "__main__":
    asyncio.run(main())
