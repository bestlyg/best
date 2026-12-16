# 生命周期事件

[插件](./plugin)可以选择接收全部事件，也可以只处理某个阶段。一次会话可以执行多段脚本。要把一次提交和对应的结果配对，使用会话句柄 ID 和调用 ID 的组合。

## 选择统计事件

<div class="choice-table">

| 事件 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| `session.open` | 记录进入会话生命周期的任务，适合统计创建次数 | 会话可能只读文件，预分配也可能失败。不能用它判断实例是否就绪 |
| `instance.open` | 判断哪些会话取得了执行句柄，排查延迟分配生效的时机 | 池中复用的实例也会产生该事件。不能直接据此推算新建 VM 数 |
| `execution.start` | 记录进入执行流程的调用，与结束事件配对观察端到端耗时 | 事件可能早于排队结束和实例分配，不能当作解释器启动时间 |
| `workspace.transfer` | 比较增量传输的发送和接收字节数，判断重复执行是否减少了正文传输 | 不统计协议开销。中断时可能没有事件，收到事件也不能证明已回写 |
| `execution.end` | 根据最终状态区分成功、失败、取消与超时，适合计算失败率 | 耗时包含排队和准备。事件不携带完整脚本输出，诊断仍需查看调用结果 |
| `instance.pool` | 按 `action` 分辨管理器的分配、租借、续期、归还与回收，适合核对资源使用 | 由 Python 管理器发出，客户端的会话插件收不到。没有会话句柄 ID |
| `session.close` | 与打开事件配对，检查会话是否正常走到关闭阶段 | 关闭会话后，资源仍可能在池中保留。确认销毁需要核对管理器或云平台记录 |

</div>

## 事件与钩子

每个事件都包含 `op` 和后端名称 `backend`。除管理器池事件外，还包含会话句柄 ID `sandbox_id` / `sandboxId`。下表的附加字段使用 Python 名称。

| `op` | Python 钩子 | TypeScript 钩子 | 附加字段 |
| --- | --- | --- | --- |
| `session.open` | `on_session_open` | `onSessionOpen` | 无 |
| `instance.open` | `on_instance_open` | `onInstanceOpen` | `instance_id` |
| `execution.start` | `on_execution_start` | `onExecutionStart` | `call_id`、`kind` |
| `workspace.transfer` | `on_workspace_transfer` | `onWorkspaceTransfer` | `sent_bytes`、`received_bytes` |
| `instance.pool` | `on_instance_pool` | 由 Python 管理器发出 | `instance_id`、`action`、`leases` |
| `execution.end` | `on_execution_end` | `onExecutionEnd` | `call_id`、`status`、`elapsed_ms` |
| `session.close` | `on_session_close` | `onSessionClose` | 无 |

TypeScript 和 [JSON 日志](./logger)中对应的多词字段为 `instanceId`、`callId`、`elapsedMs`、`sentBytes` 和 `receivedBytes`。后端可能不提供实例 ID，Python 此时为 `None`，TypeScript 为 `undefined`。事件中不含脚本正文、环境变量或执行输出。

## 一次会话会产生哪些事件

默认按需申请计算资源。第一次执行脚本时，提交请求会早于后端打开句柄。以下是顺序执行两次脚本时的典型事件序列。

```text
session.open
  execution.start    callId=a
  instance.open
  execution.end      callId=a
  execution.start    callId=b
  execution.end      callId=b
session.close
```

- 仅使用文件接口时，默认只有 `session.open` 和 `session.close`。
- 设置 `defer_compute=False` / `deferCompute: false` 时，`instance.open` 在会话打开后、首次提交前发出。预启动失败时只会看到会话打开和关闭。
- `instance.open` 表示会话获得了执行句柄。后端可能复用了池中的计算资源，不能用它直接统计新建的虚拟机数。
- 同时提交多个请求时，多个 `execution.start` 可以连续出现。使用调用 ID 配对，避免按相邻位置推断。
- `session.open` 发出时已可通过 `box.get` 找到会话。`session.close` 发出时，会话已经从活动列表中移除。

## 执行和排队耗时

`execution.start` 标志请求入队。`kind` 为 `bash`、`python`、`js` 或 `ts`。要按语言聚合延迟，可在开始时按句柄 ID 和调用 ID 保存 `kind`，在结束时取出并删除。

`execution.end` 的 `status` 为 `succeeded`、`failed`、`timed_out` 或 `cancelled`。`elapsed_ms` / `elapsedMs` 从开始事件分发前计到结束事件分发前，包含开始钩子、排队、按需启动实例和执行时间，不含结束钩子的时间。两个 SDK 都以整数毫秒记录。

例如一个任务等待前一个任务 800 毫秒，自身运行 200 毫秒。即使它的执行超时设为 0.5 秒，也可能成功并记录约 1000 毫秒的总耗时。判断是否超时应看 `status`，详见[取消调用](../concepts/cancellation)。

## 在通用钩子里区分类型

通用钩子收到的 `SandboxEvent` 包含当前 SDK 支持的只读事件。下面只打印失败执行的 ID 与总耗时。如果只使用结束事件，直接注册专用钩子即可省去类型判断。

::: code-group
```python [Python]
from best_sandbox import ExecutionEndEvent, SandboxEvent, SandboxPlugin

def receive(event: SandboxEvent) -> None:
    if isinstance(event, ExecutionEndEvent) and event.status == "failed":
        print(event.sandbox_id, event.call_id, event.elapsed_ms)

failures = SandboxPlugin(on_event=receive)
```
```ts [TypeScript]
import type { SandboxPlugin } from "best-sandbox"

const failures: SandboxPlugin = {
  onEvent(event) {
    if (event.op === "execution.end" && event.status === "failed") {
      console.log(event.sandboxId, event.callId, event.elapsedMs)
    }
  },
}
```
:::

各类型的定义与字段见 [Python SandboxEvent](../api/python/sandboxevent) 和 [TypeScript SandboxEvent](../api/typescript/sandboxevent)。

## 统计实际传输和实例数

启用[增量工作区](../concepts/workspace#传输与提交)后，Runner 返回终态时会在 `execution.end` 之前发出 `workspace.transfer`。两个计数分别是传给 Runner 和传回宿主的文件内容字节数。它们不含 Base64、清单、协议开销或 HTTP 流量，不能据此推断结果已提交。中断时可能收不到传输事件。

将插件传给 [InstanceManager](../backend/pool#manager) 可接收 `instance.pool`。用 `action` 区分分配（`allocate`）、获取租约（`acquire`）、归还（`release`）、续期（`renew`）、销毁（`retire`）与清理异常（`cleanup_failed`）。`leases` 是事件发生时该实例持有的租约数。
