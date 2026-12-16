# 日志插件

用 `logger_plugin(log)` 或 `loggerPlugin(log)` 把现有日志对象放进 `plugins`。插件对每个[生命周期事件](./events)调用一次 `log.info(message)`，传入一条 JSON 字符串。应用控制日志级别、输出位置和保留期限。

## 优势与限制

- **优势**　只需提供 `info` 方法就能记录完整的生命周期，两个 SDK 的 JSON 使用相同的驼峰字段，便于集中检索。
- **限制**　每个事件都会序列化，默认不会按状态筛选。高频任务可能产生大量日志，调用编号中也可能包含应用传入的敏感值。
- **如何选择**　排查调用先后时直接接入日志插件。只要失败指标或需要在序列化前脱敏时，使用[自定义钩子](./plugin)。

## 输出 JSON 日志

::: code-group
```python [Python]
import logging
from best_sandbox import Sandbox, logger_plugin

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("sandbox")
box = Sandbox.create(plugins=[logger_plugin(log)])
```
```ts [TypeScript]
import { Sandbox, loggerPlugin } from "best-sandbox"

const box = Sandbox.create({ plugins: [loggerPlugin(console)] })
```
:::

Python 标准日志库默认会过滤 INFO 级别的消息。上例的 `basicConfig` 适合独立应用。已有日志配置的项目应检查日志器及处理器的级别。Node 的 `console.info` 写入标准输出。如果标准输出用于 MCP 等协议，可以用 `loggerPlugin({ info: text => console.error(text) })` 改写到标准错误。

## 关联一次调用

以下两条示例日志对应同一次执行。两端日志都采用驼峰字段。没有实例编号时，`instance.open` 的 `instanceId` 可能为空或缺失。

```json
{"op":"execution.start","sandboxId":"box-1","backend":"linux","callId":"demo","kind":"bash"}
{"op":"execution.end","sandboxId":"box-1","backend":"linux","callId":"demo","status":"succeeded","elapsedMs":18}
```

日志中用 `sandboxId` 和 `callId` 关联请求与结果。指标建议只按 `backend` 和 `status` 等取值有限的字段聚合。事件不包含脚本正文和标准输出，应用传入的调用 ID 仍会原样写入，请避免放入凭据或个人信息。

## 只记录特定字段

如果已有的日志库支持结构化对象，或只关心错误，直接在 `on_execution_end` / `onExecutionEnd` 中筛选状态、构造对象并交给日志库即可。此时无需再序列化和解析 JSON。日志写入失败会按[插件的错误处理规则](./plugin#分发顺序与错误处理)隔离。需要可靠投递时，应由宿主监控队列、重试和丢弃数量。

完整示例见[组合日志和指标](./plugin#组合日志和指标)。函数签名见 [Python logger_plugin](../api/python/logger-plugin) 和 [TypeScript loggerPlugin](../api/typescript/loggerplugin)。
