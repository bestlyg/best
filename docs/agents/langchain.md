# LangChain 中间件与工具

当一个 Agent 需要先用 Bash 整理文件，再让 Python 或 TypeScript 分析同一批数据时，创建一个会话并把它交给中间件。保留会话直到最后一条工具调用结束。下一位用户应得到新的会话和独立的中间件。

| 需求 | Python | TypeScript |
|---|---|---|
| 自动提供工具与使用提示 | `SandboxMiddleware(session)` | `sandboxMiddleware(session)` |
| 自行选择工具与提示 | `sandbox_tools(session)` | `sandboxTools(session)` |
| 调整每次调用的预算 | `timeout=10, max_output_bytes=8192` | `{ timeout: 10, maxOutputBytes: 8192 }` |

## Agent 中间件

从 0.2.0 开始，Python 提供 `AgentMiddleware` 子类，TypeScript 提供 `createMiddleware` 工厂。Python 端默认注册 Bash 和 Python，Node 端默认注册 Bash 和 TypeScript。本地 0.3.0 的中间件和工具工厂会按 `session.runtimes` 注册工具。例如 `["js"]` 只生成 `sandbox_js`，在模型调用前可按工具名检查。在工具可见时，中间件追加工作区路径和退出码提示，保留应用已有的系统消息。一个中间件绑定一个由宿主创建的 Session，Agent 执行完成或异常退出后，由宿主关闭它。

::: code-group
```sh [Python 安装]
uv add 'best-sandbox[langchain]'
```

```sh [Node 安装]
pnpm add best-sandbox langchain@^1.6.11 @langchain/core@^1.5.4 zod@^4.6.7
```
:::

在已有应用里，Python 将 `SandboxMiddleware(session, timeout=10)` 放进 `create_agent` 的 `middleware` 列表，并使用 `await agent.ainvoke(...)`。Node 将 `sandboxMiddleware(session, { timeout: 10 })` 放进 `createAgent` 的 `middleware` 数组。中间件按本次请求可见的工具名称决定是否加入提示，后续请求仍保留原始系统消息。

下面的两个示例都运行完整的 LangChain Agent 循环。模型响应由测试代码给定，Bash 和当前 SDK 的默认脚本工具在真实系统沙箱执行。接入实际模型时，将 `OfflineModel` 换成业务使用的模型对象。两个工具已随中间件注册，无需再放入 `tools`。

::: code-group
<<< ../../examples/langchain-middleware-py/main.py{python} [Python]

<<< ../../examples/langchain-middleware-ts/main.ts{ts} [Node ESM]
:::

## 直接调用工具

需要自行装配工具列表时，使用 `sandbox_tools(session)` 或 `sandboxTools(session)`。工具返回 JSON 文本，保留退出码、标准输出、标准错误、超时标志与调用 ID。Python 使用异步 `ainvoke`，Node 使用 `invoke`。

::: code-group
<<< ../../examples/langchain-tools-py/main.py{python} [Python]

<<< ../../examples/langchain-tools-ts/main.ts{ts} [Node ESM]
:::

## 在本地验证

完成[示例环境准备](../testing#单独启动示例)后，从源码仓库根目录执行以下命令。每行都在对应的项目目录中运行。

::: code-group
```sh [Python]
(cd examples/langchain-middleware-py && uv run --locked main.py)
(cd examples/langchain-tools-py && uv run --locked main.py)
```
```sh [Node ESM]
(cd examples/langchain-middleware-ts && pnpm start)
(cd examples/langchain-tools-ts && pnpm start)
```
:::

中间件示例预期输出 `LangChain middleware 42`。检查消息时，第一条工具消息应报告写入成功，第二条应返回 `42`。真实模型的最后一条消息可能只是一段自然语言总结，保存计算结果应从工具消息中读取。

## 排查调用失败

- **看得到提示却没有工具**。检查其他中间件是否过滤了工具列表。单独调用工具工厂可确认沙箱执行是否可用。
- **Python 报同步调用错误**。适配器提供异步工具与 `awrap_model_call`，需使用异步 Agent 接口。
- **拿到 JSON 但任务失败**。解析 `ToolMessage.content` 后先看 `exit_code` 或 `exitCode`，再看标准错误和超时标记。超时后的文件状态见[取消调用](../concepts/cancellation#再试之前要检查什么)。
- **第二次调用找不到文件**。确认两次工具调用使用同一个 Session，脚本使用相对路径 `workspace/value`，并且第一次调用退出码为零。
