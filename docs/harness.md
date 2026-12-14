# 接入 Agent 框架

宿主为一次任务打开一个 Session，再把 `sandbox_bash` 与 `sandbox_python` 注册到同一 Agent。两个工具只接收 `code`。应用在创建 Session 时指定文件、权限和后端，在创建工具时设定超时和输出上限。不要把一个用户的工具对象注册到其他用户共享的全局容器。

每个示例都可以离线运行，无需模型密钥。大多数示例先用 Bash 写入 `workspace/value`，再用 Python 读取并计算出 `42`。运行示例前需要满足[操作系统要求](./guide#安装)。在仓库根目录执行 `npm run examples` 可一次验证全部程序，安装步骤见[验证指南](./testing)。

| 框架 | Python 入口 | TypeScript 入口 |
|---|---|---|
| LangChain | `best_sandbox.langchain.SandboxMiddleware` | `best-sandbox/langchain` |
| DeepSeek Harness | `best_sandbox.dsh.create_server` | `best-sandbox/dsh` |
| Pi Agent | `best_sandbox.piagent.attach_sandbox_tools` | `best-sandbox/piagent` |

## LangChain

### Agent 中间件

从 0.2.0 开始，Python 提供 `AgentMiddleware` 子类，TypeScript 提供 `createMiddleware` 工厂。两端都向 Agent 注册两个工具。在工具可见时，中间件追加工作区路径和退出码提示，保留应用已有的系统消息。一个中间件绑定一个由宿主创建的 Session，Agent 执行完成或异常退出后，由宿主关闭它。

::: code-group
```sh [Python 安装]
python -m pip install 'best-sandbox[langchain]'
```

```sh [Node 安装]
npm install best-sandbox langchain@^1.6.11 @langchain/core@^1.5.4 zod@^4.6.7
```
:::

下面的两个示例都运行完整的 LangChain Agent 循环。模型响应由测试代码给定，Bash 和 Python 工具在真实系统沙箱执行。接入实际模型时，将 `OfflineModel` 换成业务使用的模型对象。两个工具已随中间件注册，无需再放入 `tools`。

::: code-group
<<< ../examples/langchain/middleware.py{python} [Python]

<<< ../examples/langchain/middleware.mjs{ts} [Node ESM]
:::

### 直接调用工具

需要自行装配工具列表时，使用 `sandbox_tools(session)` 或 `sandboxTools(session)`。工具返回 JSON 文本，保留退出码、标准输出、标准错误、超时标志与调用 ID。Python 使用异步 `ainvoke`，Node 使用 `invoke`。

::: code-group
<<< ../examples/langchain/main.py{python} [Python]

<<< ../examples/langchain/main.mjs{ts} [Node ESM]
:::

## DeepSeek Harness

### TypeScript 插件

针对 `@deepseek-ai/dsh-tools@0.2.2-rc.5`。在已有的作用域中调用 `const plugin = ctx.plugin(sandboxPlugin(session))`，等待 `await plugin` 完成装载，结束时用 `await plugin.dispose()` 移除该插件的工具。DSH 的工具服务负责在插件卸载时撤销注册。已有插件也可以调用 `registerSandboxTools(ctx, session)` 获取手动释放函数。也可以用 `sandboxTools(session)` 获得两份 `defineTool` 定义并自行选择其中一项。DSH 提供的调用 ID 和取消信号会传给 Session。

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

用 `python -m best_sandbox.dsh --plugin-config` 可生成包含当前解释器绝对路径的 DSH 插件配置，或者在 Python 中调用 `plugin_config(server_name="best")` 获取同样的字典。

上面最后一条命令启动标准输入输出服务，会等待客户端握手。接入 DSH 时由其自动启动进程，可在插件列表中加入下面的配置。替换为安装了该扩展的解释器绝对路径。

```yaml
- id: mcp-best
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

Python 使用 `pi-agent-core`，Node 使用 `@earendil-works/pi-agent-core` 和同版本的 `pi-schema`。Python 使用 `with attach_sandbox_tools(agent, session)`，Node 调用 `attachSandboxTools(agent, session)` 并保存卸载函数。接入过程保留其他工具，遇到重名时拒绝覆盖。卸载仅移除本次注册的对象。接入已有应用时保留其模型、流式输出函数与消息状态。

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
