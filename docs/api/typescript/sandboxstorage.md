---
title: SandboxStorage · TypeScript API
pageClass: api-reference api-detail
---

# SandboxStorage {#sandboxstorage}

[TypeScript API](../typescript) · [身份与上下文](../typescript#身份与上下文) · [Python 的 `SandboxStorage`](../python/sandboxstorage)

生成跨语言一致的 [SHA-256 存储键](../../concepts/storage)。`root` 与 `shared` 取决于隔离键和版本，`session` 与 `workspace` 再按逻辑会话分组，`snapshots` 进一步区分每次执行。保存与恢复由应用实现。

<!-- api:SandboxStorage -->

类 · `import { SandboxStorage } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L16)

## 成员与类型

| [`SandboxStorage`](#sandboxstorage) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxstorage-root" data-path="root" href="#sandboxstorage-root"><code>root</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 隔离根键。sandboxes/ 后接身份键与版本组成的 JSON 数组的 SHA-256 摘要。 |
| <a class="api-member" id="sandboxstorage-session" data-path="session" href="#sandboxstorage-session"><code>session</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 根键下的 sessions/ 与逻辑会话编号摘要。相同身份与逻辑编号会得到相同的前缀。 |
| <a class="api-member" id="sandboxstorage-shared" data-path="shared" href="#sandboxstorage-shared"><code>shared</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 根键下的 shared 前缀，适合显式共享给同一身份的多个会话。 |
| <a class="api-member" id="sandboxstorage-workspace" data-path="workspace" href="#sandboxstorage-workspace"><code>workspace</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 会话键下的 workspace 前缀。需由应用将它映射到持久卷。 |
| <a class="api-member" id="sandboxstorage-snapshots" data-path="snapshots" href="#sandboxstorage-snapshots"><code>snapshots</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 会话键下的 snapshots/ 与执行编号摘要，可按轮次保存独立快照。 |

## `constructor`

| [`SandboxStorage`](#sandboxstorage) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxstorage-constructor" data-path="constructor" href="#sandboxstorage-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./sandboxstorage.html">SandboxStorage</a></code><br><small>构造</small> | 根据身份与两级编号派生可移植的存储路径。不会创建实际目录。 |
| <a class="api-member" id="sandboxstorage-constructor-identity" data-path="constructor.identity" href="#sandboxstorage-constructor-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity.html">SandboxIdentity</a> &#124; string</code><br><small>参数 · 必填</small> | 宿主身份对象或稳定字符串。字符串按版本 1 处理。 |
| <a class="api-member" id="sandboxstorage-constructor-sessionid" data-path="constructor.sessionId" href="#sandboxstorage-constructor-sessionid"><code>sessionId</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 用于派生会话存储键的非空编号。 |
| <a class="api-member" id="sandboxstorage-constructor-executionid" data-path="constructor.executionId" href="#sandboxstorage-constructor-executionid"><code>executionId</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 用于区分快照的非空执行编号。 |

## 定义与源码注释

```ts
/** Derive portable storage keys. A session ID groups workspaces across runs without persisting files. */
export declare class SandboxStorage {
  readonly root: string;
  readonly session: string;
  readonly shared: string;
  readonly workspace: string;
  readonly snapshots: string;
  constructor(
    identity: SandboxIdentity | string,
    sessionId: string,
    executionId: string,
  );
}
```

<!-- /api -->
