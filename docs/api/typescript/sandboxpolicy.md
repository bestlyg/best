---
title: SandboxPolicy · TypeScript API
pageClass: api-reference api-detail
---

# SandboxPolicy {#sandboxpolicy}

[TypeScript API](../typescript) · [配置与权限](../typescript#配置与权限)

`denyRead` 与 `denyWrite` 使用逻辑绝对路径。`allowedDomains` 仅与 `network: "allowlist"` 配合，要求域名列表非空。

<!-- api:SandboxPolicy -->

类型 · `import type { SandboxPolicy } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/policy.mts#L3)

## 成员与类型

| [`SandboxPolicy`](#sandboxpolicy) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpolicy-denyread" data-path="denyRead" href="#sandboxpolicy-denyread"><code>denyRead</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选</small> | 禁止读取的逻辑路径及其子树，同时禁止写入。按路径段匹配，默认空列表。 |
| <a class="api-member" id="sandboxpolicy-denywrite" data-path="denyWrite" href="#sandboxpolicy-denywrite"><code>denyWrite</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选</small> | 额外禁止修改的逻辑路径及其子树，仍可读取未被读规则拒绝的内容。默认空列表。 |
| <a class="api-member" id="sandboxpolicy-network" data-path="network" href="#sandboxpolicy-network"><code>network</code></a><br><code class="api-type">"deny" &#124; "allow" &#124; "allowlist"</code><br><small>字段 · 可选</small> | 默认 deny 禁止网络。allow 表示允许，allowlist 仅允许列出的域名。内置后端只接受 deny。 |
| <a class="api-member" id="sandboxpolicy-alloweddomains" data-path="allowedDomains" href="#sandboxpolicy-alloweddomains"><code>allowedDomains</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选</small> | 仅 allowlist 模式可填，且必须非空。权限合并时按完整域名求交，空交集回退为 deny。 |

## 定义与源码注释

```ts
export type SandboxPolicy = {
  denyRead?: readonly string[];
  denyWrite?: readonly string[];
  network?: "deny" | "allow" | "allowlist";
  allowedDomains?: readonly string[];
};
```

<!-- /api -->
