"""从宿主配置加载长期规则，每次请求把它与会话、任务和本次覆盖合并。"""

import asyncio
from dataclasses import dataclass
from best_memory import ReadScope, BestMemory, SpaceRef, builtin_registry
from best_memory.plugins.injection import ContextRequest, InjectionRule, Lifetime
from best_memory.plugins.views.contracts import ViewPlan
from best_memory.plugins.views.planning import ViewStrategy
from best_memory.runtime import PluginSpec


@dataclass(frozen=True)
class ReportOptions:
    """宿主配置中跨会话生效的报表单位。"""

    unit: str


class ReportView(ViewStrategy):
    """项目、会话与请求身份由宿主解析，策略只返回本次可用的挂载与规则。"""

    def __init__(self, options: ReportOptions):
        self.options = options

    async def resolve(self, request: ContextRequest, access: ReadScope) -> ViewPlan:
        rules = [InjectionRule("amount-unit", self.options.unit, task="report", required=True)]
        if request.session_id == "review":
            rules.append(InjectionRule("language", "英文", Lifetime.SESSION, owner="review"))
        if request.data == "use-yuan":
            rules.append(InjectionRule("amount-unit", "元", Lifetime.REQUEST,
                                       owner=request.request_id, task="report", required=True))
        return ViewPlan((), tuple(rules))


async def main():
    registry = builtin_registry()
    registry.register(PluginSpec("app.report-view", 1, "view", ReportOptions), ReportView)
    config = {
        "bindings": {
            "policy": {"plugin_id": "app.report-view", "options": {"unit": "万元"}},
            "reports": {"plugin_id": "view.service", "dependencies": {
                "strategy": "policy", "providers": [],
            }},
        },
        "views": {"reports": "reports"},
    }
    space = SpaceRef("demo", "finance")
    access = ReadScope("demo", "analyst", frozenset({space}))
    async with BestMemory(config, registry) as memory:
        request = ContextRequest("first", "编制报告", "review", "report", data="use-yuan")
        first = await memory.resolve_context("reports", access, request, budget=100)
        assert [item.text for item in first.items] == ["元", "英文"]
        next_request = ContextRequest("second", "编制报告", task="report")
        second = await memory.resolve_context("reports", access, next_request, budget=100)
        assert [item.text for item in second.items] == ["万元"]


if __name__ == "__main__":
    asyncio.run(main())
