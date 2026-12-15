# Pi Agent 工具注册

适合已有 Pi Agent、只希望它在当前任务使用沙箱的应用。注册函数把会话启用的工具追加到已有列表，退出后移除本次添加的对象。它不会替用户选择模型，也不会删除已有的文件或命令工具。

## 安装与最小示例

Python 使用 `pi-agent-core`，Node 使用 `@earendil-works/pi-agent-core` 和同版本的 `pi-schema`。Python 使用 `with attach_sandbox_tools(agent, session)`，Node 调用 `attachSandboxTools(agent, session)` 并保存卸载函数。接入过程保留其他工具，遇到重名时拒绝覆盖。卸载仅移除本次注册的对象。接入已有应用时保留其模型、流式输出函数与消息状态。

::: code-group
```sh [Python 安装]
uv add 'best-sandbox[piagent]'
```

```sh [Node 安装]
pnpm add best-sandbox @earendil-works/pi-agent-core@1.10.0 @earendil-works/pi-schema@1.10.0
```
:::

::: code-group
<<< ../../examples/piagent-py/main.py{python} [Python]

<<< ../../examples/piagent-ts/main.ts{ts} [Node ESM]
:::

Pi 的工具调用 ID 在同一个 Session 内必须唯一。Node 通过 `isError` 标记非零退出，结果保存在 `details`。Python 的 Pi 循环通过捕获异常标记失败，适配器会把失败结果编码成异常消息。两端都支持取消。

## 把工具限定在一次任务

1. 宿主先打开[会话](../concepts/session)，准备好授权数据和权限。注册工具本身不会启动执行实例。
2. Python 在 `with attach_sandbox_tools(agent, session, timeout=10)` 内等待 Agent 任务结束。Node 在 `try` 中等待任务，在 `finally` 中先调用 `detach()` 再关闭 Session。
3. 只开放 Python 可设置 `runtimes` 为 `["python"]`。使用本地 0.3.0 的 [JavaScript 会话](../concepts/execution#javascript) 时，`["js"]` 只注册 `sandbox_js`。已有工具列表的顺序可能变化，业务代码应按名称查找。
4. 工具注册会改变 `agent.state.tools`。同时为两位用户处理任务时，各用独立的 Agent 和 Session。若原 Agent 已持有直连宿主的 Shell 工具，需在宿主另行限制。

## 读取结果和取消

| 事件 | Python | Node ESM |
|---|---|---|
| 成功 | `result.details["stdout"]` | `result.details.stdout` |
| 调用标识 | `details["call_id"]` | `details.callId` |
| 取消请求 | 给执行方法传入 `cancel_event` | 传入 `AbortSignal` |
| 失败 | 非零退出引发异常，消息中有结果 | `isError` 为真并保留 `details` |

Node 工具声明顺序执行，并将 `replay` 设为 `never`。这对可能触发宿主命令的任务很重要。重试前检查是否已产生外部副作用，并使用新的调用 ID。

## 运行验证

按[示例启动说明](../testing#单独启动示例)准备本地环境。进入 `examples/piagent-py` 运行 `uv run --locked main.py`，或进入 `examples/piagent-ts` 运行 `pnpm start`。示例直接执行已注册的工具，断言第二次调用读取第一次写入的文件、返回 `42`，并检查卸载后的工具列表。

出现 `Sandbox tools already registered` 时，检查上一次任务是否已退出注册上下文。若工具仍然存在但执行报会话关闭，检查卸载和关闭是否放在正确的 `finally` 层级。
