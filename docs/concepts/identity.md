# SandboxIdentity 身份

身份决定存储键和云端空闲实例的复用范围。假设两个团队都使用用户编号 `42`，需要让宿主同时提供租户编号，以免把两个团队的任务归到同一个命名空间。

## 选择稳定字段

| Python / TypeScript | 约束 | 示例 |
|---|---|---|
| `user_id` / `userId` | 非空字符串。省略整个身份时 SDK 为 Sandbox 生成随机身份 | `u-42` |
| `tenant_id` / `tenantId` | 可选，区分租户 | `north` |
| `project_id` / `projectId` | 可选，区分项目 | `billing` |
| `version` | 默认 1，正整数，两端支持到 2⁵³ − 1 | `2` |

::: code-group
```python [Python]
from best_sandbox import Sandbox, SandboxIdentity
identity = SandboxIdentity(user_id="u-42", tenant_id="north",
                           project_id="billing", version=2)
box = Sandbox.create(identity=identity)
```
```ts [TypeScript]
import { Sandbox, type SandboxIdentity } from "best-sandbox"
const identity: SandboxIdentity = {
  userId: "u-42", tenantId: "north", projectId: "billing", version: 2
}
const box = Sandbox.create({ identity })
```
:::

## 什么时候更换身份

- 切换登录用户或项目时，用新的身份创建 Sandbox，并重新筛选挂载和服务。
- 数据授权发生变化，需要隔离新旧数据时，可递增 `version`。旧卷、旧文件和已经打开的实例仍由宿主负责关闭、迁移或删除。
- 仅开始一次新对话时，更换 `conversationId` 即可。它不会改变身份根键。

## 验证隔离

用两个不同的租户和相同的用户编号构造 [SandboxStorage](./storage)，核对 `root` 不同。即使键不同，如果应用把同一个可写目录挂给两位用户，他们仍可看到同一批文件。宿主必须从已验证的登录信息推导身份和真实存储位置。
