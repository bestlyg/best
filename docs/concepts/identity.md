# SandboxIdentity 隔离键

`identity` 决定两个任务能否使用相同的[存储根键](./storage)，也决定启用[云端实例池](../backend/pool)后哪些任务可以复用空闲实例。单次执行、临时脚本和普通工具调用直接用 `Sandbox.create()` 即可。每个新 Sandbox 默认获得独立的随机键。

## 选择稳定字段

<div class="choice-table">

| 隔离键 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| 默认随机键 | 省略 `identity`，为每个新 Sandbox 分配独立的命名空间，适合单次评测 | 同一个 Sandbox 的多个会话仍共享根键。新建 Sandbox 后无法靠默认键找回旧命名空间 |
| 固定键 | 用字符串或 `SandboxIdentity` 提供稳定的 `key`，适合在同一授权范围内复用存储根和池中的空闲实例 | 宿主必须验证归属，不能让模型自行选择键。相同键也不会自动保存工作区 |
| 带版本的键 | 授权变化时递增 `version` 并创建新 Sandbox，让后续任务切换到新的命名空间 | 历史文件需要按原键管理。切换版本不会自动迁移或清理旧数据 |

</div>

下例中 `a` 与 `b` 的存储根键一致。`c` 使用新版本，后续任务将从新的命名空间开始。三个对象各自创建的后端有独立的实例池。

::: code-group
```python [Python]
from best_sandbox import Sandbox, SandboxIdentity

a = Sandbox.create(identity="build")
b = Sandbox.create(identity=SandboxIdentity(key="build"))
c = Sandbox.create(identity=SandboxIdentity(key="build", version=2))
assert a.identity == b.identity
assert c.identity.version == 2
```

```ts [TypeScript]
import { Sandbox, type SandboxIdentity } from "best-sandbox"

const identity: SandboxIdentity = { key: "build" }
const a = Sandbox.create({ identity: "build" })
const b = Sandbox.create({ identity })
const c = Sandbox.create({ identity: { key: "build", version: 2 } })
console.log(a.identity.key === b.identity.key, c.identity.version) // true 2
```
:::

- `key` 是非空白字符串。字符串简写等价于传入相同的 `key` 和 `version = 1`。SDK 保留大小写、首尾空格和 Unicode 原始拼写。
- `version` 默认为 1，范围为 1 到 2⁵³ − 1。宿主回调始终能从 `scope.identity` 读取 `key` 和 `version`。
- 宿主决定隔离范围。多个系统共用存储时，建议为每个授权范围分配独立且稳定的 ID，避免直接用分隔符拼接来源不定的值。业务属性留在宿主，按隔离键查询或通过受信回调闭包传递。

## 什么时候更换身份

| 希望改变的内容 | 要调整的字段 |
|---|---|
| 存储根和空闲实例的复用范围 | `identity.key` 或 `identity.version` |
| 相同范围下另一组任务的工作区键 | `session_id` / `sessionId` |
| 同一工作区下另一次运行的快照键 | `execution_id` / `executionId` |

更换隔离键不会删除旧文件、撤销已打开的句柄或清理旧实例。变更授权时，先停止向旧对象分发任务，关闭旧会话和后端，重新核准挂载、服务与权限。

## 验证隔离

只有宿主能选择隔离键，不能直接采用脚本、模型或外部请求声明的值。键相同不会自动挂载文件，键不同也无法隔离由宿主显式共享的可写目录。可通过 [SandboxStorage](./storage) 检查目标路径，再逐一确认实际挂载和权限。
