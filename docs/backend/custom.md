# CustomBackend 自定义后端

已有计算平台时，应用可以把创建会话的工厂交给 `CustomBackend`。宿主 SDK 负责队列、挂载和可见路径，执行平台负责运行边界和资源释放。先用回显实现验证接线，再替换成真实的计算平台。

## 优势与限制

- **优势**　适合已有作业队列、内部计算平台或专用传输协议的应用。通过执行句柄接入后，应用可保留会话、文件 API 和工具调用方式。
- **限制**　实现方必须落实脚本隔离、权限与资源限制，处理协议错误、取消和实例回收。声明支持命令回调或网络策略时，还要验证实际执行环境能兑现这些能力。
- **如何选择**　若只是把远端数据映射到目录，实现[自定义卷](../volumes/custom)即可。若只想跨进程共用现有实例配额，优先使用[独立管理器](./pool#manager)。

## 实现最小句柄

::: code-group
```python [Python]
from best_sandbox import CustomBackend, Sandbox

class Handle:
    async def run(self, frame, dispatch):
        return {"stdout": frame["kind"], "stderr": "", "exitCode": 0}

    async def close(self):
        pass

async def open_session(scope):
    return Handle()

box = Sandbox.create(backend=CustomBackend(open_session, supports_commands=False))
```
```ts [TypeScript]
import { CustomBackend, Sandbox } from "best-sandbox"

const backend = new CustomBackend(async (scope, signal) => ({
  instanceId: scope.sandboxId,
  async run(frame, dispatch, signal) {
    signal.throwIfAborted()
    return { stdout: frame.kind, stderr: "", exitCode: 0 }
  },
  async close() {}
}), false)
const box = Sandbox.create({ backend })
```
:::

所有请求使用 `frame.protocol = 7`。`kind` 指定 `bash`、`python`、`js` 或 `ts`。内联脚本在 `code` 中传入源码。按文件执行时，`entry` 指向授权卷中的脚本，`code` 为空字符串。请校验协议，并拒绝尚未实现的请求。`trees` 按挂载名保存文件快照，文件内容采用 Base64，目录为 null。`writable` 标识可提交更改的卷。成功结果中的 `trees` 应包含相应卷的完整更新视图，未返回的卷保持原样。内置的 `CustomBackend` 包装器默认使用同步卷。支持命令回调时，通过 `dispatch` 请求宿主执行已注册命令。每次调用完成后释放子进程与临时文件，关闭句柄时回收后端资源。

## 从回显切换到计算平台

| 阶段 | 实现责任 | 建议验证 |
|---|---|---|
| `open` | 用 Scope 选择受信资源，创建句柄，提供可选的实例 ID | 分配中断后是否释放已创建的资源 |
| `run` | 执行请求并返回结果，需要时通过 `dispatch` 回调 | 非零退出、超时和通信失败的处理 |
| `close` | 停止后台工作，释放临时文件、连接和实例 | 关闭后是否还有活动资源 |

TypeScript 将 `AbortSignal` 传给 `open` 和 `run`，Python 通过异步任务取消。若不支持命令，显式关闭 `supports_commands` 或把 Node 构造器第二个参数设为 `false`。只在底层能落实策略时声明网络能力。

## 验证协议

将上面的 `box` 传给应用，用 `s.bash("echo hi")` 验证回显结果为 `bash`。实现真实执行时逐项检查[运行协议](../concepts/protocol)，再加入失败回写、越权和并发关闭测试。不能把模型生成的脚本直接交给未隔离的宿主进程。
