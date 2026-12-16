# SandboxStorage 存储键

需要在不同执行之间找到同一份文件时，宿主可以用 `SandboxStorage` 计算路径。相同输入在 Python 和 TypeScript 里得到相同的键。`SandboxStorage` 只派生路径。宿主决定保存位置和归属，再调用[工作区快照与恢复](./archive)读写 ZIP。

## 键的层次

| 属性 | 生成规则 | 用途 |
|---|---|---|
| `root` | `sandboxes/` 加隔离键与版本的摘要 | 存储命名空间和空闲实例复用范围 |
| `shared` | `root/shared` | 允许该范围内共享的输入 |
| `session` | `root/sessions/` 加会话 ID 摘要 | 关联同一逻辑任务的多次运行 |
| `workspace` | `session/workspace` | 跨执行保留的工作区 |
| `snapshots` | `session/snapshots/` 加执行 ID 摘要 | 单次运行的归档 |

摘要使用 SHA-256 小写十六进制。根键的输入是 `[key,version]` 的紧凑 JSON，使用 UTF-8 编码，直接保留非 ASCII 字符。会话和执行的摘要分别取原始 ID 的 UTF-8 字节。不要使用摘要作为访问凭据。

## 验证跨轮次行为

同一个构建任务运行两次，工作区路径保持不变，每次运行各有一个快照路径。修改版本后，所有路径都会改变。

::: code-group
```python [Python]
from best_sandbox import SandboxIdentity, SandboxStorage

a = SandboxStorage("build", "job", "run-1")
b = SandboxStorage("build", "job", "run-2")
c = SandboxStorage(SandboxIdentity(key="build", version=2), "job", "run-1")
assert a.workspace == b.workspace
assert a.snapshots != b.snapshots
assert a.root != c.root
print(a.root)
```

```ts [TypeScript]
import { SandboxStorage } from "best-sandbox"

const a = new SandboxStorage("build", "job", "run-1")
const b = new SandboxStorage("build", "job", "run-2")
const c = new SandboxStorage({ key: "build", version: 2 }, "job", "run-1")
console.log(a.workspace === b.workspace, a.snapshots !== b.snapshots, a.root !== c.root)
console.log(a.root)
```
:::

两端的根键都以 `sandboxes/861a021b` 开头。仓库的 `contracts/identity.json` 提供了包含中文、表情、控制字符和版本上限的样本。

## 接入持久存储

存储键只提供命名规则。选择[工作区卷](./workspace)可以让下一轮继续改同一份项目。给[快照](./archive#comparison)分配独立的键可以保存某个时间点的副本。需要比较版本时，用专用宿主卷存放 `WorkspaceHistory` 的清单和数据块。三种方式的保留期限与清理都由应用决定。

打开会话后从 `s.scope.storage` 取键。需要提前选择挂载位置时，先构造 `SandboxStorage`，随后用相同的隔离键、会话 ID 和执行 ID 创建会话。应用应验证访问权，再选择[目录卷](../volumes/directory)或[自定义卷](../volumes/custom)。多个任务同时写入同一路径时，请在宿主管理并发。
