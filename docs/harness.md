<script setup>
import SequenceDiagram from "./.vitepress/theme/SequenceDiagram.vue"
</script>

# 让已有工具在沙箱里执行

假设模型原来会调用 `bash({"command":"cat workspace/report.txt"})`。接入后，模型看到的工具名、描述、参数和返回格式都可以保持原样。应用在 `bash` 的处理函数里把命令交给当前会话，原有的参数校验、审批和审计仍由应用处理。

BestSandbox 不注册工具，不改系统提示，也不会自动拦截宿主上的进程调用。仅创建沙箱不会改变现有工具的执行位置。

如果搜索工具返回了文件路径，下一次 `bash` 或 Python 调用能直接打开吗？可以跟着[给 AI 一个统一的文件视图](./volumes/ai-file-view)检查搜索、授权、挂载与结果交付。

## 从一个 bash 工具开始

<SequenceDiagram
  title="一次由模型发起的 bash 工具调用"
  :actors="['模型', '工具处理器', '沙箱会话']"
  :steps="[
    [1, 2, '调用原有 bash 工具'],
    [2, 3, '校验和审批后提交脚本'],
    [3, 2, '输出、错误与退出码', 'reply'],
    [2, 1, '按原格式返回工具结果', 'reply'],
  ]"
/>

模型只调用已有工具。如果应用拒绝这次调用，处理器就不向会话提交脚本。脚本执行期间还可以反向调用宿主显式注册的 [Command](./plugins/command#定义输入、输出和处理器)，这条路径由脚本发起。

在已有的 [Session](./concepts/session) 内准备执行函数。应用负责把它交给原来的工具，示例假定这个工具接收 `command`，成功时返回标准输出，失败时抛出异常。

::: code-group
```python [Python]
execute = session.bind_runtime("bash", timeout=10, max_output_bytes=8192)

async def bash(command: str) -> str:
    result = await execute(command)
    if result.exit_code:
        raise RuntimeError(result.stderr or f"Exit {result.exit_code}")
    return result.stdout
```
```ts [TypeScript]
const execute = session.bindRuntime("bash", { timeout: 10, maxOutputBytes: 8192 })

async function bash({ command }: { command: string }) {
  const result = await execute(command)
  if (result.exitCode) throw Error(result.stderr || "Exit " + result.exitCode)
  return result.stdout
}
```
:::

已有 `bash` 时，只需要替换里面调用本机 Shell 的那一行，并按原协议处理结果。不要在已有工具旁边再注册一个同名工具。如果框架只接受完整工具对象，就在应用原有的工具构造步骤中传入 `execute`。

只需执行一次时，也可以直接调用 `await session.bash(command)`。需要把执行能力作为函数传给其他模块时，用 [Python 的 bind_runtime](./api/python/sandboxsession#sandboxsession-bind-runtime) 或 [TypeScript 的 bindRuntime](./api/typescript/sandboxsession#sandboxsession-bindruntime) 固定语言和预算。执行函数只接收脚本文本和宿主提供的调用上下文。

## 模型能看到什么

| 已有工具 | 应用选择的执行方式 | 处理结果 |
|---|---|---|
| `bash(command)` | 绑定 `bash`，把 `command` 交给执行函数 | 按原工具约定返回文本、错误或结构化结果 |
| `python(code)` | 绑定已启用的 `python`，把 `code` 交给执行函数 | 检查退出码、超时和输出 |
| `read_file(path)` | 调用 `session.read_file(path)` 或 `session.readFile(path)` | 从同一个[文件视图](./volumes/vfs)读取内容 |
| `lookup(id)` | 沿用原业务处理函数 | 由应用保持原有的授权和输出规则 |

表中是可选的接线方式。应用只有 `bash` 时，启用 Python 或 TypeScript 也不会多出工具。反过来，禁用某个运行时不会删除应用里的工具。绑定未启用的语言会立即失败，宿主应在创建 Agent 前处理配置错误。

## 按框架接入

以下都是应用侧的接入示例。按已有框架找到工具处理器，再决定会话如何传入。SDK 不会自动安装适配器。

<div class="choice-table">

| 接入方式 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [LangChain 工具](./agents/langchain#直接调用工具) | 在原来的 `@tool` 或 `tool` 回调中传入执行器，能独立测试输入和返回格式 | 直接调用工具不会覆盖完整 Agent 循环，需要另外验证审批与中间件顺序 |
| [LangChain 中间件](./agents/langchain#agent-中间件) | 在真实 Agent 循环中沿用原有审核和审计，验证模型仍只看见原工具 | 组装流程更长。共享图实例时要为每次请求正确选择会话 |
| [DSH 进程内](./agents/dsh#typescript-进程内执行) | TypeScript 的 `execute` 可直接传入调用 ID 和中止信号，适合逐次取消 | 需能替换原工具的执行依赖，并在并发请求之间隔离会话 |
| [DSH 跨进程](./agents/dsh#私有-python-进程) | TypeScript 工具能复用私有 Python 进程中的 SDK 和业务处理逻辑 | 额外维护进程和逐行 JSON 协议。示例一次处理一个请求，取消会终止整个子进程 |
| [Pi Agent](./agents/piagent) | `AgentTool.execute` 可分别返回模型可读的文本和应用需要的 `details` | 需显式映射调用 ID、取消信号和错误状态。两端示例的错误返回方式不同 |

</div>

每个示例都是[独立项目](./testing#单独启动示例)。应用只需安装所用的框架和 SDK。

## 生命周期与失败处理

1. 为一次任务打开会话，将执行函数传给本次任务的工具。不要跨用户复用绑定函数，也不要在共享 Agent 上临时替换全局执行器。
2. 宿主控制运行时、环境、挂载和限额。绑定函数默认超时 30 秒，合计输出上限 65,536 字节。直接调用会话方法的默认上限为 1 MiB。不要把模型传入的整个对象展开为 SDK 参数。
3. 调用 ID 在同一会话内必须唯一。可选的取消参数是 Python 的 `cancel_event` 和 TypeScript 的 `signal`，详见[取消调用](./concepts/cancellation)。会话仍会按顺序执行脚本。
4. 超时会返回退出码 `124`。取消、会话关闭和后端错误会中断调用。保留原工具的错误处理，禁止在失败后改用宿主 Shell 重试。
5. 等待工具结束后关闭会话，再关闭 Sandbox。绑定的函数随原会话失效。需要跨会话保留成果时，使用[工作区卷](./concepts/workspace)或[快照](./concepts/archive)。
