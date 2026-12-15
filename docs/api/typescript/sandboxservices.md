---
title: SandboxServices · TypeScript API
pageClass: api-reference api-detail
---

# SandboxServices {#sandboxservices}

[TypeScript API](../typescript) · [宿主接口](../typescript#宿主接口)

按名称组织服务回调。`session.call` 从泛型注册表推断输入和返回类型，调用者传入的数据仍需运行时校验。服务只在宿主执行。

<!-- api:SandboxServices -->

类型 · `import type { SandboxServices } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L186)

## 成员与类型

| [`SandboxServices`](#sandboxservices) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxservices-value" data-path="value" href="#sandboxservices-value"><code>SandboxServices</code></a><br><code class="api-type">Record&lt;string, (scope: <a href="./sessionscope.html">SessionScope</a>, input: any) =&gt; any&gt;</code><br><small>类型</small> | 以服务名为键的映射。函数接收当前会话作用域与业务输入，返回值可同步或异步。 |
| <a class="api-member" id="sandboxservices-handler-scope" data-path="handler.scope" href="#sandboxservices-handler-scope"><code>handler.<wbr>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | SDK 注入的会话作用域，含默认的会话环境。 |
| <a class="api-member" id="sandboxservices-handler-input" data-path="handler.input" href="#sandboxservices-handler-input"><code>handler.<wbr>input</code></a><br><code class="api-type">any</code><br><small>参数 · 必填 · 调用约定</small> | 由调用者传给 call 的业务数据。宿主负责校验。 |
| <a class="api-member" id="sandboxservices-handler-return" data-path="handler.return" href="#sandboxservices-handler-return"><code>handler.<wbr>return</code></a><br><code class="api-type">any</code><br><small>返回 · 调用约定</small> | 可返回普通值或可等待的结果。call 会等待并保留具体服务的返回类型。 |

## 定义与源码注释

```ts
/** Host-only functions callable through the session API. Script access requires an explicit Command. */
export type SandboxServices = Record<
  string,
  (scope: SessionScope, input: any) => any
>;
```

<!-- /api -->
