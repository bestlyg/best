---
title: SessionScope · TypeScript API
pageClass: api-reference api-detail
---

# SessionScope {#sessionscope}

[TypeScript API](../typescript) · [身份与上下文](../typescript#身份与上下文) · [Python 的 `SessionScope`](../python/sessionscope)

[环境变量](../../concepts/environment)通过只读的 `scope.env` 提供。命令回调读取当前调用的有效值，宿主服务读取会话默认值。脚本内的 `export` 不会回写宿主。

传给宿主回调和后端的[上下文](../../concepts/scope)。`identity` 提供隔离键与版本，`storage` 提供存储键，`permissions` 提供本次有效策略。逻辑会话编号可跨运行复用，每次打开都会生成新的 `sandboxId`。

<!-- api:SessionScope -->

类型 · `import type { SessionScope } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L40)

## 成员与类型

| [`SessionScope`](#sessionscope) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sessionscope-identity" data-path="identity" href="#sessionscope-identity"><code>identity</code></a><br><code class="api-type">Required&lt;<a href="./sandboxidentity.html">SandboxIdentity</a>&gt;</code><br><small>只读 · 字段 · 必填</small> | 包含版本的已解析身份，决定存储与云实例的隔离范围。 |
| <a class="api-member" id="sessionscope-env" data-path="env" href="#sessionscope-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>只读 · 字段 · 必填</small> | 只读变量表。宿主服务读取会话默认值，命令回调会看到本次脚本的覆盖值。 |
| <a class="api-member" id="sessionscope-sessionid" data-path="sessionId" href="#sessionscope-sessionid"><code>sessionId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 逻辑会话分组编号。两个独立句柄可以共享此值。 |
| <a class="api-member" id="sessionscope-executionid" data-path="executionId" href="#sessionscope-executionid"><code>executionId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 当前轮次编号，命令回调可据此关联任务与快照。 |
| <a class="api-member" id="sessionscope-storage" data-path="storage" href="#sessionscope-storage"><code>storage</code></a><br><code class="api-type"><a href="./sandboxstorage.html">SandboxStorage</a></code><br><small>只读 · 字段 · 必填</small> | 按当前身份和编号派生的根键、共享键、会话、工作区和快照路径。 |
| <a class="api-member" id="sessionscope-permissions" data-path="permissions" href="#sessionscope-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpermissions.html">SandboxPermissions</a></code><br><small>只读 · 字段 · 必填</small> | 管理员、Sandbox 和会话限制合并后的实际策略。授权还受卷能力限制。 |
| <a class="api-member" id="sessionscope-limits" data-path="limits" href="#sessionscope-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits.html">ResourceLimits</a></code><br><small>只读 · 字段 · 必填</small> | 宿主设置的资源上限。streams 回调按输出预算检查两路文本，文件正文另计。 |
| <a class="api-member" id="sessionscope-sandboxid" data-path="sandboxId" href="#sessionscope-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 当前活动句柄的唯一编号，用于关联观测事件和查询状态。 |

## 定义与源码注释

```ts
/** Per-session identity, storage keys and effective policy passed to trusted callbacks. */
export type SessionScope = Readonly<{
  identity: Required<SandboxIdentity>;
  /** Trusted call variables in commands and session defaults in services. */
  env: Readonly<Record<string, string>>;
  sessionId: string;
  executionId: string;
  storage: SandboxStorage;
  permissions: SandboxPermissions;
  limits: ResourceLimits;
  sandboxId: string;
}>;
```

<!-- /api -->
