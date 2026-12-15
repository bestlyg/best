# 取消调用

用户停止生成报告时，通常只需要取消当前脚本，保留会话中的输入和已经完成的文件。给每次执行分配一个唯一的 `call_id` / `callId`，在宿主记录它属于哪个[会话](./session)。收到取消请求时先验证该用户有权操作这个会话。

## 取消一个已登记的任务

下面使用[已打开的会话 s](../advanced#用一个最小会话运行各页示例)。脚本本来会等待 5 秒，示例在提交后立即请求取消。取消可以发生在排队阶段，因此脚本可能根本没有开始运行。

::: code-group
```python [Python]
import asyncio

job = asyncio.create_task(s.bash("sleep 5", call_id="report-1"))
# 让刚创建的协程先进入 SDK，登记这次调用
await asyncio.sleep(0)
requested = await s.cancel("report-1")
try:
    result = await job
    print("completed", result.exit_code)
except asyncio.CancelledError:
    if not requested:
        raise
    print(s.inspect()["executions"]["report-1"])
```
```ts [TypeScript]
const job = s.bash("sleep 5", { callId: "report-1" })
const requested = s.cancel("report-1")
try {
  const result = await job
  console.log("completed", result.exitCode)
} catch (error) {
  const state = s.inspect().executions["report-1"]
  if (!requested || state !== "cancelled") throw error
  console.log(state)
}
```
:::

预期输出 `cancelled`。Python 的 `cancel` 是异步方法，Node 的 `cancel` 同步返回布尔值。两端都应等待原始任务结束。如果任务先完成，按原始执行结果处理。如果返回 `false`，请核对 ID、所属会话，以及任务是否已经结束或尚未登记。

## 选择停止方式

| 场景 | 机制 | 调用方如何判断 |
|---|---|---|
| 用户停止指定任务 | `s.cancel` | 等待原任务，核对 `cancelled` 和取消异常 |
| Node 请求已经有取消信号 | `s.ts(code, { signal })` | 传递上游 `AbortSignal`，处理 Promise 拒绝 |
| 限制单次运行时长 | [执行超时](./execution#设置执行预算) | 检查 `timed_out` / `timedOut` 和退出码 124 |
| 整个任务结束 | `await s.close()` | 取消本会话未完成的工作并释放执行句柄 |

TypeScript 的排队任务收到取消信号后，要等前面的任务让出队列才能结束。执行时限从准备完毕、即将启动脚本时起算。应用若要限制整次请求的总耗时，应在调用方另设截止时间。

## 再试之前要检查什么

- 用[执行结束事件](../plugins/events)中的 `sandbox_id` / `sandboxId` 和 `call_id` / `callId` 核对最终状态。重试时使用新的调用 ID，同一会话已用过的 ID 不能再次使用。
- 检查[同步写回](../volumes/sync)是否已开始。部分文件可能已经提交，[实时卷](../volumes/fuse)和[宿主命令](../plugins/command)也可能已产生外部副作用。
- 用户只是中止一条脚本时，可以继续使用会话。若整个请求结束，先导出有权保留的成果，再关闭会话和不再需要的 Sandbox。
