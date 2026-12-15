# 接入 Agent 框架

先确定谁负责打开和关闭工作区。LangChain 和 Pi 将工具绑定到应用创建的会话。DSH 可以直接使用同进程的工具，也可以通过 MCP 连接独立的 Python 进程。

| 你已经在用 | 应该从哪里开始 | 工具何时释放 |
|---|---|---|
| LangChain Agent | [LangChain 中间件](./agents/langchain) | Agent 执行结束后由宿主关闭会话 |
| DeepSeek Harness | [DSH 插件或 MCP 服务](./agents/dsh) | 卸载插件或结束独立服务进程 |
| Pi Agent | [Pi 工具注册](./agents/piagent) | 离开 Python 上下文或调用 Node 卸载函数 |

适配器按 `session.runtimes` 注册工具。Python 端默认提供 `sandbox_bash` 和 `sandbox_python`，Node 端默认提供 `sandbox_bash` 和 [`sandbox_ts`](./concepts/execution#typescript)，启用 [JavaScript](./concepts/execution#javascript) 后还可使用 `sandbox_js`。模型只需要提交一个非空字符串字段 `code`。后端、身份、文件和时间限制由宿主预先确定。同一组工具绑定到一个[会话](./concepts/session)，可以用工作区传递文件。

## LangChain

### Agent 中间件

已有 `create_agent` 或 `createAgent` 时，用[中间件](./agents/langchain#agent-中间件)注册工具并补充工作区说明。

### 直接调用工具

若现有应用已经负责工具选择和提示词，直接使用[工具工厂](./agents/langchain#直接调用工具)。两种注册方式选一种，以免重名。

## DeepSeek Harness

### TypeScript 插件

需要访问当前应用的卷和宿主命令时，选[进程内插件](./agents/dsh#typescript-插件)。工具跟随插件作用域释放。

### Python MCP 服务

沙箱在单独的 Python 环境中运行时，按[标准输入输出服务](./agents/dsh#python-mcp-服务)配置解释器与服务名。一个服务进程持有一个会话。

## Pi Agent

在已有 Agent 的任务边界内[临时添加工具](./agents/piagent)。工具返回值同时面向模型和应用，应用可以直接检查 `details`。

## 接入检查

先完成[本机安装](./guide#安装)。三篇教程都引用仓库内的实际示例，无需模型密钥。可以[进入对应项目单独运行](./testing#单独启动示例)，也可以在仓库根目录按[验证指南](./testing#从仓库构建)安装依赖，运行 `pnpm run examples`。

- 工具默认超时 30 秒，输出上限 65,536 字节。在宿主侧传入 `timeout` 和 `max_output_bytes` 或 `maxOutputBytes` 调整。超时结果的退出码为 124。
- 区分工具调用成功和脚本成功。LangChain、DSH 需要检查 `exit_code` 或 `exitCode`。超时和通信失败后避免自动重放可能修改外部系统的任务。
- 同一 Session 内的命令排队运行。每次命令都使用独立解释器，跨命令的数据应放在工作区，避免依赖前一次进程的内存。
- 先释放工具，再关闭 Session，最后关闭 Sandbox。注册工具不会自动限制 Agent 持有的其他宿主命令。面向不可信代码时应检查完整工具列表与[后端安全边界](./backends#安全边界)。

如果应用需要在脚本完成后访问数据库，优先让宿主通过 [Service](./plugins/service) 处理。确实需要让脚本发起受限操作时，再注册 [Command](./plugins/command)。
