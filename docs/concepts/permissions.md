# SandboxPermissions 权限

文件操作需要同时满足挂载存在、卷允许该操作、会话策略未拒绝三项条件。管理员限制、应用默认权限和单次请求的额外限制可以叠加。拒绝规则按路径段匹配。

## 验证一次权限收紧

::: code-group
```python [Python]
from best_sandbox import SandboxPermissions
base = SandboxPermissions(deny_read=("/workspace/private",))
policy = base.intersect(SandboxPermissions(deny_write=("/workspace/final",)))
assert policy.denies("/workspace/private/a.txt", True)
assert not policy.denies("/workspace/private-copy")
assert not policy.denies("/workspace/final")
assert policy.denies("/workspace/final", True)
```
```ts [TypeScript]
import { SandboxPermissions } from "best-sandbox"
const base = new SandboxPermissions({ denyRead: ["/workspace/private"] })
const policy = base.intersect({ denyWrite: ["/workspace/final"] })
console.log(policy.denies("/workspace/private/a.txt", true))
console.log(policy.denies("/workspace/private-copy"))
console.log(policy.denies("/workspace/final"), policy.denies("/workspace/final", true))
```
:::

读拒绝同时阻止写入。写拒绝仍允许读取。`private-copy` 与 `private` 是不同路径段。将策略传入 `Sandbox.create(permissions=policy)` 或 `Sandbox.create({ permissions: policy })`，再在 `spawn` 追加更窄的限制。规则引用不存在的挂载会使打开会话失败。

## 网络策略的交集

| 应用策略 | 附加策略 | 结果 |
|---|---|---|
| `deny` | 任意 | `deny` |
| `allow` | `allowlist` | 保留附加域名列表 |
| 两个 `allowlist` | 域名有交集 | 保留相同条目 |
| 两个 `allowlist` | 域名无交集 | `deny` |

`allowed_domains` / `allowedDomains` 仅与非空 `allowlist` 一起使用。内置后端只接受最终策略为 `deny` 的任务。需要其他网络行为时，由明确支持它的[自定义后端](../backend/custom)落实过滤规则。

## 权限在哪个阶段生效

宿主文件 API 立即检查权限。同步视图构建前过滤不可读内容，写回时再次核对差异。脚本能在临时目录中创建文件，不代表提交时一定被接受。命令与服务回调运行在宿主中，外部资源要另做鉴权。参见[配置分层](../configuration)和[隔离边界](./isolation)。
