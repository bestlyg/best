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

<div class="choice-table">

| 停止方式 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [按 ID 取消](#取消一个已登记的任务) | `s.cancel` 只针对已登记的那次调用，保留会话供其他任务继续使用 | 已完成或尚未登记时可能返回 `false`。要等待原任务，核对最终状态和取消异常 |
| [上游信号](../harness) | Node 可传 `signal`，Python 的绑定执行器可接收 `cancel_event`。适合转发框架已有的停止请求 | 需要宿主把信号传到执行器并处理异常。Python 直接调用 `s.run` 时可用调用 ID 取消 |
| [执行超时](./execution#文件传输与执行时限) | 针对每次脚本自动限时，无需额外发送停止请求 | 不覆盖排队和全部文件传输。核对 `timed_out` / `timedOut`，脚本本身也能以 124 退出 |
| [关闭会话](./session#并发与关闭) | `await s.close()` 取消本会话未完成的工作并释放句柄，适合整个请求结束 | 会影响所有排队任务，关闭后无法继续读取工作区。需要保留的结果应提前取回 |

</div>

TypeScript 的排队任务收到取消信号后，要等前面的任务让出队列才能结束。执行时限从准备完毕、即将启动脚本时起算。应用若要限制整次请求的总耗时，应在调用方另设截止时间。

## 再试之前要检查什么

- 用[执行结束事件](../plugins/events)中的 `sandbox_id` / `sandboxId` 和 `call_id` / `callId` 核对最终状态。重试时使用新的调用 ID，同一会话已用过的 ID 不能再次使用。
- 检查[同步写回](../volumes/sync)是否已开始。部分文件可能已经提交，[实时卷](../volumes/fuse)和[宿主命令](../plugins/command)也可能已产生外部副作用。
- 用户只是中止一条脚本时，可以继续使用会话。若整个请求结束，先导出有权保留的成果，再关闭会话和不再需要的 Sandbox。
