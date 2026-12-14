# 接入 Agent 框架

宿主为一次任务打开一个 Session，再把 `sandbox_bash` 与 `sandbox_python` 注册到同一 Agent。两个工具只接收 `code`。应用在创建 Session 时指定文件、权限和后端，在创建工具时设定超时和输出上限。不要把一个用户的工具对象注册到其他用户共享的全局容器。

每个示例都可以离线运行，无需模型密钥。大多数示例先用 Bash 写入 `workspace/value`，再用 Python 读取并计算出 `42`。运行示例前需要满足[操作系统要求](./guide#安装)。在仓库根目录执行 `npm run examples` 可一次验证全部程序，安装步骤见[验证指南](./testing)。

| 框架 | Python 入口 | TypeScript 入口 |
|---|---|---|
| LangChain | `best_sandbox.langchain.sandbox_tools` | `best-sandbox/langchain` |
| DeepSeek Harness | `best_sandbox.dsh.create_server` | `best-sandbox/dsh` |
| Pi Agent | `best_sandbox.piagent.sandbox_tools` | `best-sandbox/piagent` |

## LangChain

只需要 LangChain Core。把返回的列表传给 Agent 的 `tools`，或像下面这样在接入模型前直接调用。Python 使用异步 `ainvoke`，Node 使用 `invoke`。工具返回 JSON 文本，保留命令退出码、标准输出、标准错误、超时标志与调用 ID。

::: code-group
```sh [Python 安装]
python -m pip install 'best-sandbox[langchain]'
```

```sh [Node 安装]
npm install best-sandbox @langchain/core@^1.5.4 zod@^4.6.7
```
:::

::: code-group
<<< ../examples/langchain/main.py{python} [Python]

<<< ../examples/langchain/main.mjs{ts} [Node ESM]
:::

## DeepSeek Harness

### 原生 TypeScript 工具

针对 `@deepseek-ai/dsh-tools@0.2.2-rc.5`。在已装载工具服务的插件中调用 `registerSandboxTools(ctx, session)`，保存返回的释放函数，在关闭 Session 前先移除工具。也可以用 `sandboxTools(session)` 获得两份 `defineTool` 定义并自行选择其中一项。DSH 提供的调用 ID 和取消信号会传给 Session。

```sh
npm install best-sandbox @deepseek-ai/dsh-tools@0.2.2-rc.5
# 独立示例还会创建自己的插件容器与系统提示服务
npm install @deepseek-ai/cordis@4.1.0 @deepseek-ai/dsh-system-prompt@0.2.2-rc.5
```

<<< ../examples/dsh/main.mjs{ts}

示例直接调用注册表中的工具以检查参数和工作区。在真实部署中交给 DSH 执行器调度，以保留宿主的审批、权限和日志流程。

### Python MCP 服务

```sh
python -m pip install 'best-sandbox[dsh]'
python -m best_sandbox.dsh
```

最后一条命令启动标准输入输出服务，会等待客户端握手。接入 DSH 时由其自动启动进程，可在插件列表中加入下面的配置。替换为安装了该扩展的解释器绝对路径。

```yaml
- id: mcp-best-sandbox
  name: '@deepseek-ai/dsh-mcp-client'
  config:
    serverName: best
    transport: stdio
    command: /absolute/path/to/.venv/bin/python
    args: ['-m', 'best_sandbox.dsh']
    failOnStartupError: true
```

DSH 会发现 `mcp__best__sandbox_bash` 和 `mcp__best__sandbox_python`。同一个服务进程的调用会共享工作区，断开并重启后得到新的工作区。每个独立授权范围使用自己的进程。若需定制挂载和权限，在自己的启动模块里用 `create_server(factory=...)` 提供返回新 Sandbox 的工厂，再调用 `.run(transport="stdio")`。请把服务日志写到 stderr，保留 stdout 用于协议。

以下两种客户端都会自行启动并关闭服务。Node 示例还需要 `npm install @deepseek-ai/dsh-mcp-client@0.2.2-rc.5` 和上面的插件容器依赖。可设置环境变量 `PYTHON` 指定服务端解释器。

::: code-group
<<< ../examples/dsh/main.py{python} [MCP Python 客户端]

<<< ../examples/dsh/mcp.mjs{ts} [DSH 官方客户端]
:::

## Pi Agent

Python 使用 `pi-agent-core`，Node 使用 `@earendil-works/pi-agent-core` 和同版本的 `pi-schema`。示例先把工具装入 Agent，再通过 Agent 的工具列表执行。接入已有应用时保留其模型、流式输出函数与消息状态。

::: code-group
```sh [Python 安装]
python -m pip install 'best-sandbox[piagent]'
```

```sh [Node 安装]
npm install best-sandbox @earendil-works/pi-agent-core@1.10.0 @earendil-works/pi-schema@1.10.0
```
:::

::: code-group
<<< ../examples/piagent/main.py{python} [Python]

<<< ../examples/piagent/main.mjs{ts} [Node ESM]
:::

Pi 的工具调用 ID 在同一个 Session 内必须唯一。Node 通过 `isError` 标记非零退出，结果保存在 `details`。Python 的 Pi 循环通过捕获异常标记失败，适配器会把失败结果编码成异常消息。两端都支持取消。

## 接入检查

- 工具默认超时 30 秒，输出上限 65,536 字节。在宿主侧传入 `timeout` 和 `max_output_bytes` 或 `maxOutputBytes` 调整。超时结果的退出码为 124。
- 区分工具调用成功和脚本成功。LangChain、DSH 需要检查 `exit_code` 或 `exitCode`。超时和通信失败后避免自动重放可能修改外部系统的任务。
- 同一 Session 内的命令排队运行。每次命令都使用独立解释器，跨命令的数据应放在工作区，避免依赖前一次进程的内存。
- 先释放工具，再关闭 Session，最后关闭 Sandbox。注册工具不会自动限制 Agent 持有的其他宿主命令。面向不可信代码时应检查完整工具列表与[后端安全边界](./backends#安全边界)。
