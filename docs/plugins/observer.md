# Observer 事件观测

Observer 用同步的 `record(event)` 获取结构化事件。适合记录执行成功率、超时次数和延迟。只需要把事件写成 JSON 日志时也可直接用 [Logger](./logger)。

## 订阅一次执行

::: code-group
```python [Python]
from best_sandbox import Sandbox

class Timing:
    def record(self, event):
        if event["op"] == "execution.end":
            print(event["callId"], event["status"], event["elapsedMs"])

box = Sandbox.create(observer=Timing())
async with box.spawn() as s:
    await s.python("print(42)", call_id="check")
await box.close()
```
```ts [TypeScript]
import { Sandbox } from "best-sandbox"
const box = Sandbox.create({
  observer: {
    record(event) {
      if (event.op === "execution.end")
        console.log(event.callId, event.status, event.elapsedMs)
    }
  }
})
const s = await box.spawn()
try { await s.ts("console.log(42)", { callId: "check" }) }
finally { await s.close() }
await box.close()
```
:::

预期输出包含 `check`、`succeeded` 和毫秒数。两端的事件使用相同的字段名，Python 事件中的调用标识也叫 `callId`。

## 事件字段和顺序

每个事件都包含 `op`、`sandboxId` 和 `backend`。下表按默认延迟启动、只执行一次成功脚本的顺序排列。

| 事件 | 额外字段 | 记录时机 |
|---|---|---|
| `session.open` | 无 | 会话已登记 |
| `execution.start` | `callId`、`kind` | 脚本提交并进入队列 |
| `instance.open` | `instanceId`，可能为空或省略 | 后端句柄首次打开 |
| `execution.end` | `callId`、`status`、`elapsedMs` | 任务结束，状态可为成功、失败、超时或取消 |
| `session.close` | 无 | 会话释放 |

只调用文件 API 时可能完全没有 `instance.open`。预分配实例时，它会早于第一条 `execution.start`。第二次执行复用当前句柄时也不会再次打开实例。

## 指标口径

使用 `sandboxId` 关联一次会话，使用 `sandboxId` 与 `callId` 的组合关联一次执行。`elapsedMs` 包含在队列中等待的时间，执行超时从轮到该调用时开始。事件不携带脚本正文和标准输出。要区分退出码或记录结果大小，请在宿主拿到结果后按需统计。
