# CustomBackend 自定义后端

已有计算平台时，应用可以把创建会话的工厂交给 `CustomBackend`。宿主 SDK 负责队列、挂载和可见路径，执行平台负责运行边界和资源释放。先用回显实现验证接线，再替换成真实的计算平台。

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

内联 Bash 与 Python 使用 `frame.protocol = 1`。启用 JavaScript 时要支持 `protocol = 2` 与 `kind = "js"` 的组合。内联 TypeScript 使用协议 3。按文件运行时四种语言统一使用协议 4，`entry` 指向已授权挂载中的入口文件，`code` 为空字符串。请校验协议，并拒绝尚未实现的请求。`trees` 按挂载名保存文件快照，文件内容采用 Base64，目录为 null。`writable` 标识可提交更改的卷。成功结果中的 `trees` 应包含相应卷的完整更新视图，未返回的卷保持原样。通过 `dispatch` 发起已注册命令与实时文件请求。每次调用完成后释放子进程与临时文件，关闭句柄时回收后端资源。

## 从回显切换到计算平台

| 阶段 | 实现责任 | 建议验证 |
|---|---|---|
| `open` | 用 Scope 选择受信资源，创建句柄，提供可选的实例 ID | 分配中断后是否释放已创建的资源 |
| `run` | 执行请求并返回结果，需要时通过 `dispatch` 回调 | 非零退出、超时和通信失败的处理 |
| `close` | 停止后台工作，释放临时文件、连接和实例 | 关闭后是否还有活动资源 |

TypeScript 将 `AbortSignal` 传给 `open` 和 `run`，Python 通过异步任务取消。若不支持命令，显式关闭 `supports_commands` 或把 Node 构造器第二个参数设为 `false`。只在底层能落实策略时声明网络能力。

## 验证协议

将上面的 `box` 传给应用，用 `s.bash("echo hi")` 验证回显结果为 `bash`。实现真实执行时逐项检查[运行协议](../concepts/protocol)，再加入失败回写、越权和并发关闭测试。不能把模型生成的脚本直接交给未隔离的宿主进程。
