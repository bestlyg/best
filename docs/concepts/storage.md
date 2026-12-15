# SandboxStorage 存储键

应用需要在两种语言间找到同一份会话文件时，可以用 `SandboxStorage` 计算一致的键。键只描述存放位置，SDK 不会自动创建云端目录、上传归档或恢复上一次对话。

## 键的层次

| 属性 | 生成规则 | 适合放什么 |
|---|---|---|
| `root` | `sandboxes/` 加身份摘要 | 授权主体的命名空间 |
| `shared` | `root/shared` | 主体内部可共享的输入 |
| `conversation` | `root/conversations/` 加对话 ID 摘要 | 一段对话的数据 |
| `workspace` | `conversation/workspace` | 可继续修改的成果 |
| `snapshots` | `conversation/snapshots/` 加执行 ID 摘要 | 每轮独立归档 |

所有摘要使用 SHA-256 十六进制。身份按租户、用户、项目、版本的顺序编码为紧凑 JSON，缺省租户和项目为 `null`。两端对非 ASCII 字符采用一致的转义。建议直接使用 SDK，避免手动拼接时改变字段顺序。

## 验证跨轮次行为

::: code-group
```python [Python]
from best_sandbox import SandboxIdentity, SandboxStorage
user = SandboxIdentity(user_id="user", project_id="project")
a = SandboxStorage(user, "sales", "run-1")
b = SandboxStorage(user, "sales", "run-2")
assert a.workspace == b.workspace
assert a.snapshots != b.snapshots
print(a.root)
```
```ts [TypeScript]
import { SandboxStorage } from "best-sandbox"
const user = { userId: "user", projectId: "project" }
const a = new SandboxStorage(user, "sales", "run-1")
const b = new SandboxStorage(user, "sales", "run-2")
console.log(a.workspace === b.workspace, a.snapshots !== b.snapshots)
console.log(a.root)
```
:::

两端的根键都以 `sandboxes/378e0b62` 开头。可以用仓库的 `contracts/identity.json` 核对更多样本。

## 接入持久存储

打开会话后从 `s.scope.storage` 取键。需要提前选择存储时，像上例一样在 `spawn` 前构造键，随后传入相同的身份与对话编号。应用应先验证访问权，再选择[目录卷](../volumes/directory)或[自定义卷](../volumes/custom)。摘要可预测，不能作为访问凭据。
