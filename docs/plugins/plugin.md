# SandboxPlugin 生命周期插件

创建沙箱时，用 `plugins` 给所有会话配置日志、指标或追踪。只想统计成功率时，注册一个执行结束钩子即可。需要记录所有[生命周期事件](./events)时，可以加一个[日志插件](./logger)。

## 优势与限制

- **优势**　同一个插件可以在多个阶段复用指标对象，按事件类型只收集需要的字段，无需引入订阅库。
- **限制**　慢钩子会拖慢调用，抛出普通异常也不能阻断执行。异步上报和失败重试要由应用管理。
- **如何选择**　统计退出状态时用专用钩子。需要完整的事件时间线时用[通用钩子](./events#在通用钩子里区分类型)，已有文本日志系统可直接用[日志插件](./logger)。

## 组合日志和指标

下面的应用运行一次 `echo 42`。第一个插件将每个事件写入内存日志，第二个插件只在执行结束时按状态计数。关闭会话后，应用检查最后一条日志，并输出 `plugins 1 succeeded`。

::: code-group

<<< ../../examples/plugins-py/main.py{python} [Python]

<<< ../../examples/plugins-ts/main.ts{ts} [TypeScript]

:::

从源码运行时，进入 `examples/plugins-py` 执行 `uv run --locked python main.py`，或进入 `examples/plugins-ts` 执行 `pnpm start`。首次安装见[验证与发布](../testing)。

## 分发顺序与错误处理

`Sandbox.create` 会复制插件列表。后续修改原列表不会影响这个沙箱。每个插件至少要提供一个可调用的生命周期钩子。`name` 可选，便于应用标记来源。SDK 按列表顺序分发。

假设 A 和 B 都实现了通用钩子和执行结束钩子。一次 `execution.end` 会依次触发以下四次调用。

1. A 的 `on_event` / `onEvent`
2. A 的 `on_execution_end` / `onExecutionEnd`
3. B 的 `on_event` / `onEvent`
4. B 的 `on_execution_end` / `onExecutionEnd`

同一事件传给各钩子时保持只读。任一钩子抛出普通异常，SDK 仍会调用后续钩子，原执行结果保持不变。避免在通用钩子和专用钩子里重复累计同一指标。授权、配额和输入校验应在提交任务前完成。

钩子在宿主中同步执行。Python 在创建时检查异步回调，TypeScript 不等待钩子返回的 Promise。耗时上报可在钩子中尝试写入有界队列，由后台任务批量发送。队列满时如何处理、失败重试和关闭时排空队列都由应用负责。需要组合和过滤事件流时，可以[接入 RxPY 或 RxJS](./reactive)。

查看完整签名与每个钩子的参数说明，见 [Python SandboxPlugin](../api/python/sandboxplugin) 和 [TypeScript SandboxPlugin](../api/typescript/sandboxplugin)。
