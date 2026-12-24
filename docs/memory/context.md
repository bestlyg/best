# 上下文注入与规则优先级

召回回答「哪些材料相关」，注入回答「这次调用必须带上哪些内容」。例如应用默认输出月报，但某个会话讨论的是周报。这是宿主规则的临时覆盖，不需要改写用户长期偏好。

## 同键只选一个生效值

| 生效范围 | `owner` | 举例 |
| --- | --- | --- |
| `PERSISTENT` | 不设置 | 默认按月汇总 |
| `SESSION` | 匹配 `session_id` | 本次分析会话按周汇总 |
| `REQUEST` | 匹配 `request_id` | 仅本次按日展开 |

先按任务、时间窗和所属请求筛选，再按同一个 `key` 选择最短生效范围。最高优先级仍有多条同键规则时会报歧义，不会任意挑选。规则作用域不同于记忆的业务有效期。

## 试一次会话覆盖

下面的 Python 示例只使用宿主提供的固定文案，不读取记忆，也不调用模型。把 `budget` 改成 1，整条规则放不下，结果会记录缺失原因而不是截断文案。

```python
import asyncio
from best_memory import BestMemory, ReadScope
from best_memory.plugins.injection import ContextRequest, InjectionRule, Lifetime, resolve_injections

async def main():
    rules = [
        InjectionRule("period", "按月汇总"),
        InjectionRule("period", "按周汇总", Lifetime.SESSION, owner="s1", required=True),
    ]
    request = ContextRequest("r1", "生成报表", session_id="s1")
    async with BestMemory(environ={}) as app:
        scope = ReadScope("demo", "alice", set())
        result = await resolve_injections(app.engine, scope, request, rules, budget=64)
        print(result.items[0].text)
        short = await resolve_injections(app.engine, scope, request, rules, budget=1)
        print(short.missing[0].reason)

asyncio.run(main())
```

预期依次输出 `按周汇总`、`budget`。`required` 让规则优先占用预算；宿主仍需检查 `missing`，自行决定是否停止回答。

## 从固定文案切换到记忆

- `CurrentMemory` 按空间和记忆 ID 查当前版本，可配 `on_recall_hit`。通过视图调用时，目标还要在任务目录可见范围内。
- `SourceRef` 固定来源版本，可用 `source_spans` 指定原文区间。`SourceQuery` 用于当前请求的动态查询。两者都受授权与白名单限制。
- `ResolvedContext.items` 包含正文和可选证据。固定文案没有来源证据，不应当作用户原话引用；未交付原因见 `missing` 的 `budget` 或 `unavailable`。

[视图计划](./view-layer) · [证据回读](./evidence) · [Python 规则实现](https://github.com/bestlyg/best/blob/main/packages/memory/python/src/best_memory/plugins/injection.py)
