# Pi Agent 工具接入

在应用现有的 `AgentTool.execute` 中，把 `params.command` 交给会话绑定的执行函数。工具名称、标签、描述和参数结构仍由应用决定。示例从空 Agent 开始，应用自行提供一个 `bash`。已有工具列表时，在原工具定义里接入即可，无需重新设置列表或在任务结束时卸载工具。

## 优势与限制

- **优势**　同一次执行可以把简短文本交给模型，把退出状态等结构化信息留给应用，调用编号也可用于追踪。
- **限制**　框架和 SDK 的结果结构需要由应用转换。错误和取消若被当成成功文本，模型可能误以为任务已完成。
- **如何选择**　已有 `AgentTool` 时保留原有返回协议，只替换执行函数。需要核对状态时从 `details` 取值，避免从模型文本反推退出码。

::: code-group
```sh [Python 安装]
uv add best-sandbox pi-agent-core==0.1.1
```
```sh [TypeScript 安装]
pnpm add best-sandbox @earendil-works/pi-agent-core@^1.10.0 @earendil-works/pi-schema@^1.10.0
```
:::

## 执行和返回值

::: code-group
<<< ../../examples/piagent-py/main.py{python} [Python]

<<< ../../examples/piagent-ts/main.ts{ts} [TypeScript]
:::

- 调用编号来自 Pi，传入 `call_id` / `callId` 后可通过 `session.inspect()` 查看状态。一次会话内不要重复使用同一编号。
- Python 把 `cancel_event` 传入执行器，TypeScript 转发 `signal`。取消会中断执行，避免在异常处理里重新运行命令。
- `content` 是模型看到的文本，`details` 保存应用要读取的状态。示例在 Python 端对非零退出码抛出异常，在 TypeScript 端设置 `isError`。已有工具可以保留自己的错误格式。

## 在本地验证

按[示例环境说明](../testing#单独启动示例)准备依赖，从仓库根目录运行。

```sh
(cd examples/piagent-py && uv run --locked python main.py)
(cd examples/piagent-ts && pnpm start)
```

两端都输出 `Pi Agent 42`。测试还会检查工具名列表只有 `bash`，第二次调用 ID 为 `two`，第一次写入的文件能从会话读取。
