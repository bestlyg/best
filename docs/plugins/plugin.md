# SandboxPlugin 生命周期插件

创建沙箱时，用 `plugins` 给所有会话配置日志、指标或追踪。只想统计成功率时，注册一个执行结束钩子即可。需要记录所有[生命周期事件](./events)时，可以加一个[日志插件](./logger)。

## 组合日志和指标

下面的应用运行一次 `echo 42`。第一个插件将每个事件写入内存日志，第二个插件只在执行结束时按状态计数。关闭会话后，应用检查最后一条日志，并输出 `plugins 1 succeeded`。

::: code-group

<<< ../../examples/plugins-py/main.py{python} [Python]

<<< ../../examples/plugins-ts/main.ts{ts} [TypeScript]

:::

从源码运行时，进入 `examples/plugins-py` 执行 `uv run --locked main.py`，或进入 `examples/plugins-ts` 执行 `pnpm start`。首次安装见[验证与发布](../testing)。

## 分发顺序与错误处理

`Sandbox.create` 会复制插件列表。后续修改原列表不会影响这个沙箱。每个插件的 `name` 可选，便于应用标记来源，SDK 按列表顺序分发。

假设 A 和 B 都实现了通用钩子和执行结束钩子。一次 `execution.end` 会依次触发以下四次调用。

1. A 的 `on_event` / `onEvent`
2. A 的 `on_execution_end` / `onExecutionEnd`
3. B 的 `on_event` / `onEvent`
4. B 的 `on_execution_end` / `onExecutionEnd`

同一事件传给各钩子时保持只读。任一钩子抛出普通异常，SDK 仍会调用后续钩子，原执行结果保持不变。避免在通用钩子和专用钩子里重复累计同一指标。授权、配额和输入校验应在提交任务前完成。

钩子在宿主中同步执行。Python 在创建时检查异步回调，TypeScript 不等待钩子返回的 Promise。耗时上报可在钩子中尝试写入有界队列，由后台任务批量发送。队列满时如何处理、失败重试和关闭时排空队列都由应用负责。需要组合和过滤事件流时，可以[接入 RxPY 或 RxJS](./reactive)。

## 从旧配置迁移

此改动移除了 `Observer`、`Logger` 导出以及 `Sandbox.create` 的 `observer`、`logger` 选项。旧配置会在创建时失败。把下表中的新插件放到同一个 `plugins` 列表中。要保持旧顺序，先放原来的单个观察者，再放其他插件，最后放日志插件。

| 旧用法 | Python | TypeScript |
| --- | --- | --- |
| `observer` 或 `plugins` 里的 `record(event)` | `SandboxPlugin(on_event=receive)` | `{ onEvent: receive }` |
| `record` 里只处理执行结束 | `SandboxPlugin(on_execution_end=count)` | `{ onExecutionEnd: count }` |
| `logger` | `logger_plugin(log)` | `loggerPlugin(log)` |

Python 回调应将字典访问如 `event["callId"]` 改为属性访问 `event.call_id`。TypeScript 回调先用 `event.op` 缩小类型，再读取专有字段。已有日志分析器可以继续使用 `callId` 等驼峰字段。

查看完整签名与每个钩子的参数说明，见 [Python SandboxPlugin](../api/python/sandboxplugin) 和 [TypeScript SandboxPlugin](../api/typescript/sandboxplugin)。
