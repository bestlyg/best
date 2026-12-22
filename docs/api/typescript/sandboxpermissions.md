---
title: SandboxPermissions · TypeScript API
pageClass: api-reference api-detail
---

# SandboxPermissions {#sandboxpermissions}

[TypeScript API](../typescript) · [配置与权限](../typescript#配置与权限) · [Python 的 `SandboxPermissions`](../python/sandboxpermissions)

[权限策略](../../concepts/permissions)按路径段匹配。`denies` 可检查读或写，拒绝读取也禁止写入。`intersect` 返回收紧后的策略。内置后端只接受最终网络策略为 `deny` 的任务。

<!-- api:SandboxPermissions -->

类 · `import { SandboxPermissions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/policy.mts#L16)

## 成员与类型

| [`SandboxPermissions`](#sandboxpermissions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-denyread" data-path="denyRead" href="#sandboxpermissions-denyread"><code>denyRead</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 属性</small> | 禁止读取的逻辑路径及其子树，同时禁止写入。按路径段匹配，默认空列表。 |
| <a class="api-member" id="sandboxpermissions-denywrite" data-path="denyWrite" href="#sandboxpermissions-denywrite"><code>denyWrite</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 属性</small> | 额外禁止修改的逻辑路径及其子树，仍可读取未被读规则拒绝的内容。默认空列表。 |
| <a class="api-member" id="sandboxpermissions-network" data-path="network" href="#sandboxpermissions-network"><code>network</code></a><br><code class="api-type">NonNullable&lt;<a href="./sandboxpolicy">SandboxPolicy</a>&#91;"network"&#93;&gt;</code><br><small>只读 · 属性</small> | 默认 deny 禁止网络。allow 表示允许，allowlist 仅允许列出的域名。内置后端只接受 deny。 |
| <a class="api-member" id="sandboxpermissions-alloweddomains" data-path="allowedDomains" href="#sandboxpermissions-alloweddomains"><code>allowedDomains</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 属性</small> | 仅 allowlist 模式可填，且必须非空。权限合并时按完整域名求交，空交集回退为 deny。 |

## `constructor`

| [`SandboxPermissions`](#sandboxpermissions) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-constructor" data-path="constructor" href="#sandboxpermissions-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a></code><br><small>构造</small> | 校验路径、网络模式和域名组合，生成只读策略。 |
| <a class="api-member" id="sandboxpermissions-constructor-options" data-path="constructor.options" href="#sandboxpermissions-constructor-options"><code>options</code></a><br><code class="api-type"><a href="./sandboxpolicy">SandboxPolicy</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 部分策略配置。缺省为禁止网络且无额外文件拒绝规则。 |

## `intersect`

| [`SandboxPermissions`](#sandboxpermissions) · `intersect` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-intersect" data-path="intersect" href="#sandboxpermissions-intersect"><code>intersect()</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a></code><br><small>方法返回</small> | 合并拒绝路径，网络取更严格的模式。两份白名单没有交集时禁止网络。 |
| <a class="api-member" id="sandboxpermissions-intersect-policy" data-path="intersect.policy" href="#sandboxpermissions-intersect-policy"><code>policy</code></a><br><code class="api-type"><a href="./sandboxpolicy">SandboxPolicy</a></code><br><small>参数 · 可选</small> | 追加限制。省略时返回当前策略，显式传空对象会采用默认的 deny 网络模式。 |

## `denies`

| [`SandboxPermissions`](#sandboxpermissions) · `denies` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-denies" data-path="denies" href="#sandboxpermissions-denies"><code>denies()</code></a><br><code class="api-type">boolean</code><br><small>方法返回</small> | 判断指定路径是否被策略拒绝。返回假时仍需核对挂载和卷能力。 |
| <a class="api-member" id="sandboxpermissions-denies-path" data-path="denies.path" href="#sandboxpermissions-denies-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 要检查的逻辑绝对路径。拒绝父目录也会拒绝其后代。 |
| <a class="api-member" id="sandboxpermissions-denies-write" data-path="denies.write" href="#sandboxpermissions-denies-write"><code>write</code></a><br><code class="api-type">boolean</code><br><small>参数 · 可选 · 默认 `false`</small> | 默认按读操作检查。设为真时同时检查读拒绝和写拒绝规则。 |

## 定义与源码注释

```ts
/** Deny paths by path segment. A denied read also prevents changes at that path. */
export declare class SandboxPermissions {
  readonly denyRead: readonly string[];
  readonly denyWrite: readonly string[];
  readonly network: NonNullable<SandboxPolicy["network"]>;
  readonly allowedDomains: readonly string[];
  constructor(options?: SandboxPolicy);
  intersect(policy?: SandboxPolicy): SandboxPermissions;
  denies(path: string, write?: boolean): boolean;
}
```

<!-- /api -->
