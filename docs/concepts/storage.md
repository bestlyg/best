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

打开会话后从 `s.scope.storage` 取键。需要提前选择挂载位置时，先构造 `SandboxStorage`，随后用相同的隔离键、会话 ID 和执行 ID 创建会话。应用应验证访问权，再选择[目录卷](../volumes/directory)或[自定义卷](../volumes/custom)。多个任务同时写入同一路径时，请在宿主管理并发。

## 迁移旧存储 {#migration}

0.3.0 修改了公开字段和路径。若只使用默认临时工作区并且没有保存派生路径，更新调用代码即可。使用外部存储时，先保留旧版本计算出的 `root` 和新旧隔离范围的对应关系。

| 0.2.1 | 0.3.0 |
|---|---|
| Python `user_id`、`tenant_id`、`project_id` 或 TypeScript `userId`、`tenantId`、`projectId` | 由宿主为每个独立授权范围分配唯一的 `key`，保留对应的 `version` |
| `spawn(conversation_id=...)` / `spawn({ conversationId })` | `spawn(session_id=...)` / `spawn({ sessionId })` |
| `scope.conversation_id` / `scope.conversationId` | `scope.session_id` / `scope.sessionId` |
| `storage.conversation` | `storage.session` |

1. 升级前，使用 0.2.1 的 `SandboxStorage` 记录每个旧 `root`。旧摘要依赖四个字段，无法从摘要反推出原值。不要把不同租户下的同名用户合并为一个键。
2. 使用新版本计算目标根键。下面的示例只输出两组前缀，不修改文件。将 `old_root` 换成上一步记录的值，并为每个旧范围指定对应的新键和版本。

```python
from best_sandbox import SandboxStorage

old_root = "sandboxes/378e0b625ab4230ac3a9cc6d93c3bcb609cb7d9cd1c2b602f51df7c1404c1c59"
new_root = SandboxStorage("build", "job", "run-1").root
print(old_root + "/shared/", "→", new_root + "/shared/")
print(old_root + "/conversations/", "→", new_root + "/sessions/")
```

3. 暂停写入，备份旧数据。会话与执行 ID 原值不变时，其摘要不变，可以按上面的前缀复制共享文件、工作区和快照，保留其余路径。若同时更改了 ID，需要分别重新计算目标路径。
4. 对照源和目标的文件数量、校验值与访问权限，试读后再切换。新版本不会尝试读取旧路径。确认迁移完成之前保留旧数据以便回退。
