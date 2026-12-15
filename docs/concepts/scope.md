# SessionScope 调用上下文

脚本调用宿主命令时，参数只表达它想做什么。`SessionScope` 由宿主在打开会话时生成，让命令、服务和后端能根据已确认的身份与任务信息做决定。

## 区分五种标识

| 标识 | 谁提供 | 如何使用 |
|---|---|---|
| `conversationId` | 宿主指定，缺省随机 | 关联一段对话的多轮任务 |
| `executionId` | 宿主指定，缺省随机 | 区分不同轮次的快照 |
| `sandboxId` | 每次打开自动生成 | 关联同一会话的日志和事件 |
| `instanceId` | 由后端句柄提供 | 到控制面定位实际实例，可能跨会话重复 |
| `callId` | 每次执行指定或生成 | 在会话中定位和取消单次调用 |

前三个字段在 `scope` 上。后两个分别从会话句柄与[执行结果](./execution)读取。Python 属性使用下划线命名，例如 `scope.conversation_id`。事件字段在两个 SDK 中都使用驼峰命名。

## 在回调中使用上下文

让宿主服务直接读取执行编号，调用者无需额外提交用户或任务编号。

::: code-group
```python [Python]
from best_sandbox import Sandbox
box = Sandbox.create(services={"label": lambda scope, _: scope.execution_id})
async with box.spawn("sales", execution_id="run-7") as s:
    print(await s.call("label", None))
await box.close()
```
```ts [TypeScript]
import { Sandbox } from "best-sandbox"
const box = Sandbox.create({
  services: { label: (scope, _input: null) => scope.executionId }
})
const s = await box.spawn({ conversationId: "sales", executionId: "run-7" })
try { console.log(await s.call("label", null)) }
finally { await s.close() }
await box.close()
```
:::

两端都输出 `run-7`。`scope.identity` 给出主体，`scope.storage` 给出[逻辑存储键](./storage)，`scope.permissions` 给出交集后的权限。宿主服务访问外部系统时仍需执行自身鉴权。不要把完整上下文回传给模型。
