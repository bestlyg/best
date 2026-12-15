# Plugins 插件组合

`plugins` 用来把相同的会话事件交给多个独立的观察者。例如一个接收器统计执行状态，另一个只记录已打开的实例。每项都实现 [Observer](./observer) 的同步 `record` 方法。

## 组合两个插件

::: code-group
```python [Python]
from collections import Counter
from best_sandbox import Sandbox

counts = Counter()
class Count:
    def record(self, event):
        if event["op"] == "execution.end":
            counts[event["status"]] += 1

class Instances:
    def record(self, event):
        if event["op"] == "instance.open":
            print(event.get("instanceId"))

box = Sandbox.create(plugins=[Count(), Instances()])
async with box.spawn() as s:
    await s.bash("true")
await box.close()
assert counts["succeeded"] == 1
```
```ts [TypeScript]
import { Sandbox, type Observer } from "best-sandbox"
const counts = new Map<string, number>()
const count: Observer = {
  record(e) {
    if (e.op !== "execution.end") return
    const status = String(e.status)
    counts.set(status, (counts.get(status) ?? 0) + 1)
  }
}
const instances: Observer = {
  record(e) { if (e.op === "instance.open") console.log(e.instanceId) }
}
const box = Sandbox.create({ plugins: [count, instances] })
const s = await box.spawn()
try { await s.bash("true") } finally { await s.close() }
await box.close()
console.log(counts.get("succeeded"))
```
:::

## 分发顺序和错误

宿主先调用单个 `observer`，再按数组顺序调用 `plugins`，最后调用 [Logger](./logger)。接收器同步抛错时 SDK 会继续分发。SDK 不等待异步 `record`，异步上报的失败需要由接收器自己处理。

每个接收器只读取事件。不要依赖修改一个事件来向下一个插件传值。SDK 不会自动调用插件的 `flush` 或 `close`，有后台任务的接收器应由宿主在所有会话关闭后停止并排空。

## 何时选择其他扩展

生命周期插件不参与权限决定，也不能更改脚本或结果。已有工具可在处理函数内调用[沙箱执行函数](../harness)。如果需要改变运行位置或控制实例回收，使用[自定义后端](../backend/custom)。
