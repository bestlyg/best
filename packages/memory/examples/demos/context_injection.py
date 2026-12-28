"""从宿主配置加载长期规则，每次请求把它与会话、任务和本次覆盖合并。"""

import asyncio
from dataclasses import dataclass
from best_memory import ReadScope, BestMemory, SpaceRef, builtin_registry
from best_memory.plugins.injection import ContextRequest, InjectionRule, Lifetime


@dataclass(frozen=True)
class ReportOptions:
    """宿主配置中跨会话生效的报表单位。"""

    unit: str


def report_rules(options: ReportOptions):
    """项目、会话与请求身份由宿主解析，规则函数独立返回本次上下文注入规则（无需构造虚拟目录 ViewPlan）。"""

    async def resolve(request: ContextRequest, access: ReadScope):
        rules = [InjectionRule("amount-unit", options.unit, task="report", required=True)]
        if request.session_id == "review":
            rules.append(InjectionRule("language", "英文", Lifetime.SESSION, owner="review"))
        if request.data == "use-yuan":
            rules.append(InjectionRule("amount-unit", "元", Lifetime.REQUEST,
                                       owner=request.request_id, task="report", required=True))
        return tuple(rules)

    return resolve


async def main():
    space = SpaceRef("demo", "finance")
    access = ReadScope("demo", "analyst", frozenset({space}))
    async with BestMemory(injections={"reports": report_rules(ReportOptions(unit="万元"))}) as memory:
        request = ContextRequest("first", "编制报告", "review", "report", data="use-yuan")
        first = await memory.resolve_context(access, request, budget=100, profile="reports")
        assert [item.text for item in first.items] == ["元", "英文"]
        next_request = ContextRequest("second", "编制报告", task="report")
        second = await memory.resolve_context(access, next_request, budget=100, profile="reports")
        assert [item.text for item in second.items] == ["万元"]


if __name__ == "__main__":
    asyncio.run(main())
