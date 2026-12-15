# Logger 日志

`logger.info(message)` 接收一行可解析的 JSON 字符串。SDK 不要求使用特定日志库。应用可以接入已有日志管道，也可以在开发阶段只打印运行状态。

## 接入现有日志器

::: code-group
```python [Python]
import logging
from best_sandbox import Sandbox

logging.basicConfig(level=logging.INFO, format="%(message)s")
box = Sandbox.create(logger=logging.getLogger("sandbox"))
async with box.spawn() as s:
    await s.bash("echo ready", call_id="startup")
await box.close()
```
```ts [TypeScript]
import { Sandbox } from "best-sandbox"
const box = Sandbox.create({ logger: { info: text => console.error(text) } })
const s = await box.spawn()
try { await s.bash("echo ready", { callId: "startup" }) }
finally { await s.close() }
await box.close()
```
:::

一条结束记录类似下面这样。后端、ID 和耗时随运行变化。

```json
{"op":"execution.end","backend":"linux","sandboxId":"demo","callId":"startup","status":"succeeded","elapsedMs":87}
```

## 选取字段

按 `op` 分类，用 `backend` 和 `status` 聚合错误。高基数的 `sandboxId`、`callId` 更适合放在日志和追踪记录里。若日志系统要求对象，在适配器里调用 `json.loads` / `JSON.parse`，或改用直接接收对象的 [Observer](./observer)。

## 日志缺失或重复

Python 默认日志级别可能忽略 INFO。使用标准输入输出通信的应用需要保留 stdout 给协议，可以像上例一样写到 stderr。避免在 `logger` 和 `plugins` 中同时向同一目标发送相同记录。

日志器运行在宿主同步调用路径上。把耗时写入交给有容量限制的队列，在应用退出时冲刷。不要把凭据、真实文件路径或用户输入放入自定义调用 ID。
