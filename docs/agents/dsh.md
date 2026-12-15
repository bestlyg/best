# DeepSeek Harness 接入

在 Node 宿主里使用自定义命令、业务挂载或插件作用域时，选择 TypeScript 插件。需要由 Python 管理执行环境时，使用 DSH 的 MCP 客户端连接独立服务。两条路径可以在不同任务中使用，各自维护会话。

| 项目 | TypeScript 插件 | Python MCP |
|---|---|---|
| 工具名示例 | `sandbox_ts` | `mcp__best__sandbox_python` |
| 谁打开会话 | 应用在加载插件前打开 | 服务在生命周期开始时打开 |
| 数据如何共享 | 同一个 Session 对象 | 同一个 stdio 服务进程 |
| 结果的退出码 | JSON 中的 `exitCode` | Python 结构化结果中的 `exit_code` |

## TypeScript 插件

针对 `@deepseek-ai/dsh-tools@0.2.2-rc.5`。在已有的作用域中调用 `const plugin = ctx.plugin(sandboxPlugin(session))`，等待 `await plugin` 完成装载，结束时用 `await plugin.dispose()` 移除该插件的工具。DSH 的工具服务负责在插件卸载时撤销注册。已有插件也可以调用 `registerSandboxTools(ctx, session)` 获取手动释放函数。也可以用 `sandboxTools(session)` 获得所有已启用的 `defineTool` 定义并按名称选择。DSH 提供的调用 ID 和取消信号会传给 Session。

```sh
pnpm add best-sandbox @deepseek-ai/dsh-tools@0.2.2-rc.5
# 独立示例还会创建自己的插件容器与系统提示服务
pnpm add @deepseek-ai/cordis@4.1.0 @deepseek-ai/dsh-system-prompt@0.2.2-rc.5 @deepseek-ai/dsh-llm@0.2.2-rc.5
```

<<< ../../examples/dsh-ts/main.ts{ts}

示例直接调用注册表中的工具以检查参数和工作区。在真实部署中交给 DSH 执行器调度，以保留宿主的审批、权限和日志流程。

## Python MCP 服务

```sh
uv add 'best-sandbox[dsh]'
uv run python -m best_sandbox.dsh
```

用 `uv run python -m best_sandbox.dsh --plugin-config` 可生成包含当前解释器绝对路径的 DSH 插件配置，或者在 Python 中调用 `plugin_config(server_name="best")` 获取同样的字典。

`uv run python -m best_sandbox.dsh` 启动标准输入输出服务，等待客户端握手。带 `--plugin-config` 时只打印配置。接入 DSH 时由其自动启动进程，可在插件列表中加入下面的配置。替换为安装了该扩展的解释器绝对路径。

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

以下两种客户端都会自行启动并关闭服务。Node 示例还需要 `pnpm add @deepseek-ai/dsh-mcp-client@0.2.2-rc.5` 和上面的插件容器依赖。仓库内的客户端默认用 uv 在隔离环境中加载本地 Python SDK。可设置环境变量 `PYTHON` 指定已经安装 `best-sandbox[dsh]` 的解释器。

::: code-group
<<< ../../examples/dsh-py/main.py{python} [MCP Python 客户端]

<<< ../../examples/dsh-mcp-ts/main.ts{ts} [DSH 官方客户端]
:::

## 自定义服务实例

默认服务使用 `Sandbox.create`。在本地 0.3.0 中，`create_server` 调用一次 `factory` 以确定工具列表，进入服务生命周期后才打开会话。在下面的工厂中给 `Sandbox.create` 加上 `runtimes=["bash", "python", "js"]`，DSH 即可发现 `mcp__best__sandbox_js`。TypeScript 插件会按会话的相同配置注册 `sandbox_js`。两种接法均需在实际执行环境中准备 [Node.js](../concepts/execution#选择运行环境)。要挂载一份只读输入，可把下面的文件保存为 `report_server.py`，将客户端的 `args` 改为这个文件的绝对路径。由 DSH 启动它，工具命名空间仍由 `serverName` 决定。

```python
from best_sandbox import MemoryVolume, Mount, Sandbox, local_backend
from best_sandbox.dsh import create_server

def make_box():
    return Sandbox.create(
        backend=local_backend(volume_mode="sync"),
        mounts=[Mount("/input", MemoryVolume({"value": "21"}))],
    )

create_server(factory=make_box, timeout=10, max_output_bytes=8192).run(transport="stdio")
```

## 验证与排错

按[示例启动说明](../testing#单独启动示例)准备依赖，然后进入相应目录。三个示例都在本地执行，预期均得到 `42`。

| 目录 | 启动命令 | 检查内容 |
|---|---|---|
| `examples/dsh-ts` | `pnpm start` | 插件装载、调用 ID 和卸载 |
| `examples/dsh-py` | `uv run --locked main.py` | Python MCP 客户端与服务端 |
| `examples/dsh-mcp-ts` | `pnpm start` | 官方客户端到 Python 服务的完整调用 |

- 插件找不到 `tools` 时，检查当前上下文是否已经加载工具服务。手动注册中途失败时，`registerSandboxTools` 会撤销本次已完成的注册。
- MCP 启动后没有工具时，先核对 `--plugin-config` 输出的解释器是否安装了 `dsh` 扩展，再检查工具名前缀。不要向 stdout 打印调试信息。
- 切换用户时停止旧服务，避免复用上一个用户的工作区。若要保留已授权成果，在关闭前由宿主[导出归档](../concepts/archive)。
