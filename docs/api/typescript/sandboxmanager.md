---
title: SandboxManager · TypeScript API
pageClass: api-reference api-detail
---

# SandboxManager {#sandboxmanager}

[TypeScript API](../typescript)

为一个受信会话创建参数管理器。宿主选择允许的 [ResourceLimits](./resourcelimits) 字段和取值范围。工具请求统一使用 TOML 的下划线命名。见[接入 sandbox_manager](../../agents/sandbox-manager)了解审批和实例切换。

<!-- api:SandboxManager -->

类 · `import { SandboxManager } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/sandbox-manager.mts#L22)

## 成员与类型

| [`SandboxManager`](#sandboxmanager) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxmanager-limits" data-path="limits" href="#sandboxmanager-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>只读 · 属性</small> | 当前已委托的设置，使用 SDK 的字段名。宿主创建新实例时合并到受信配置中，其他限制应保留。 |

## `constructor`

| [`SandboxManager`](#sandboxmanager) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxmanager-constructor" data-path="constructor" href="#sandboxmanager-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./sandboxmanager">SandboxManager</a></code><br><small>构造</small> | 创建一个独立的参数管理器。不会注册工具或分配实例。 |
| <a class="api-member" id="sandboxmanager-constructor-ceilings" data-path="constructor.ceilings" href="#sandboxmanager-constructor-ceilings"><code>ceilings</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>参数 · 必填</small> | 宿主明确委托的字段和上限，至少一项。未列出的字段不能通过此管理器更改。 |
| <a class="api-member" id="sandboxmanager-constructor-defaults" data-path="constructor.defaults" href="#sandboxmanager-constructor-defaults"><code>defaults</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 重置时使用的值。仅能指定已委托的字段，省略的字段以上限为初始值。 |
| <a class="api-member" id="sandboxmanager-constructor-minimums" data-path="constructor.minimums" href="#sandboxmanager-constructor-minimums"><code>minimums</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 每个已委托字段的下限。省略时为 1，不能大于初始值。 |

## `parameters`

| [`SandboxManager`](#sandboxmanager) · `parameters` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxmanager-parameters" data-path="parameters" href="#sandboxmanager-parameters"><code>parameters()</code></a><br><code class="api-type">Record&lt;string, unknown&gt;</code><br><small>方法返回</small> | 返回工具输入的 JSON Schema，包含字段名、上下限和各动作允许的参数。 |

## `handle`

| [`SandboxManager`](#sandboxmanager) · `handle` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxmanager-handle" data-path="handle" href="#sandboxmanager-handle"><code>handle()</code></a><br><code class="api-type">object</code><br><small>方法返回</small> | 同步校验整个请求。只有有效的 update 或 reset 会修改当前参数，审批由宿主在调用前执行。 |
| <a class="api-member" id="sandboxmanager-handle-request" data-path="handle.request" href="#sandboxmanager-handle-request"><code>request</code></a><br><code class="api-type">unknown</code><br><small>参数 · 必填</small> | 工具传入的 JSON 对象，只接收 action 和按需传入的 limits。 |
| <a class="api-member" id="sandboxmanager-handle-return-action" data-path="handle.return.action" href="#sandboxmanager-handle-return-action"><code>返回值.<wbr>action</code></a><br><code class="api-type">"inspect" &#124; "preview" &#124; "update" &#124; "reset"</code><br><small>字段 · 必填</small> | 请求的动作名。 |
| <a class="api-member" id="sandboxmanager-handle-return-changed" data-path="handle.return.changed" href="#sandboxmanager-handle-return-changed"><code>返回值.<wbr>changed</code></a><br><code class="api-type">boolean</code><br><small>字段 · 必填</small> | 候选值与调用前是否有差异。preview 返回真也不会写入。 |
| <a class="api-member" id="sandboxmanager-handle-return-limits" data-path="handle.return.limits" href="#sandboxmanager-handle-return-limits"><code>返回值.<wbr>limits</code></a><br><code class="api-type">Record&lt;string, number&gt;</code><br><small>字段 · 必填</small> | 预览时为候选参数，其他动作返回处理后的当前参数。键为 TOML 字段名。 |
| <a class="api-member" id="sandboxmanager-handle-return-defaults" data-path="handle.return.defaults" href="#sandboxmanager-handle-return-defaults"><code>返回值.<wbr>defaults</code></a><br><code class="api-type">Record&lt;string, number&gt;</code><br><small>字段 · 必填</small> | 调用 reset 时恢复的初始参数。 |
| <a class="api-member" id="sandboxmanager-handle-return-minimums" data-path="handle.return.minimums" href="#sandboxmanager-handle-return-minimums"><code>返回值.<wbr>minimums</code></a><br><code class="api-type">Record&lt;string, number&gt;</code><br><small>字段 · 必填</small> | 各参数允许的最小整数，含边界。 |
| <a class="api-member" id="sandboxmanager-handle-return-ceilings" data-path="handle.return.ceilings" href="#sandboxmanager-handle-return-ceilings"><code>返回值.<wbr>ceilings</code></a><br><code class="api-type">Record&lt;string, number&gt;</code><br><small>字段 · 必填</small> | 各参数允许的最大整数，含边界。 |
| <a class="api-member" id="sandboxmanager-handle-request-action" data-path="handle.request.action" href="#sandboxmanager-handle-request-action"><code>request.<wbr>action</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | inspect 查看，preview 试算，update 合并，reset 恢复宿主初始值。 |
| <a class="api-member" id="sandboxmanager-handle-request-limits" data-path="handle.request.limits" href="#sandboxmanager-handle-request-limits"><code>request.<wbr>limits</code></a><br><code class="api-type">Record&lt;string, number&gt;</code><br><small>字段 · 可选 · 调用约定</small> | 仅 preview 和 update 必填。使用非空的 TOML 字段名到整数的映射，越界或未知字段会拒绝整个请求。 |

## 定义与源码注释

```ts
/** One host-owned set of adjustable resource limits. Registration, authorization
 * and when to create the next sandbox remain with the calling framework. */
export declare class SandboxManager {
  constructor(
    ceilings: ResourceLimits,
    defaults?: ResourceLimits,
    minimums?: ResourceLimits,
  );
  /** Only delegated values, in SDK spelling. Merge into trusted host settings. */
  get limits(): ResourceLimits;
  /** JSON Schema for a framework's tool declaration. Wire keys follow TOML. */
  parameters(): Record<string, unknown>;
  /** Validate atomically. Preview reports the candidate without changing state. */
  handle(request: unknown): {
    action: "inspect" | "preview" | "update" | "reset";
    changed: boolean;
    limits: Record<string, number>;
    defaults: Record<string, number>;
    minimums: Record<string, number>;
    ceilings: Record<string, number>;
  };
}
```

<!-- /api -->
