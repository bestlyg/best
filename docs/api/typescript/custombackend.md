---
title: CustomBackend · TypeScript API
pageClass: api-reference api-detail
---

# CustomBackend {#custombackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `CustomBackend`](../python/custombackend)

将受信任的异步工厂包装为[自定义后端](../../backend/custom)。工厂负责分配资源，句柄负责执行、取消和释放。默认允许命令回调并拒绝脚本联网。

<!-- api:CustomBackend -->

类 · `import { CustomBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L219)

## 成员与类型

| [`CustomBackend`](#custombackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-open" data-path="open" href="#custombackend-open"><code>open</code></a><br><code class="api-type"><a href="./sandboxbackend.html">SandboxBackend</a>&#91;"open"&#93;</code><br><small>只读 · 属性</small> | 异步工厂。收到上下文和取消信号后返回实现 BackendExecution 的句柄。 |
| <a class="api-member" id="custombackend-supportscommands" data-path="supportsCommands" href="#custombackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="custombackend-supportsnetwork" data-path="supportsNetwork" href="#custombackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="custombackend-name" data-path="name" href="#custombackend-name"><code>name</code></a><br><code class="api-type">"custom"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

## `constructor`

| [`CustomBackend`](#custombackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-constructor" data-path="constructor" href="#custombackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./custombackend.html">CustomBackend</a></code><br><small>构造</small> | 将已有执行工厂适配成后端。默认允许命令回调并拒绝联网。 |
| <a class="api-member" id="custombackend-constructor-open" data-path="constructor.open" href="#custombackend-constructor-open"><code>open</code></a><br><code class="api-type"><a href="./sandboxbackend.html">SandboxBackend</a>&#91;"open"&#93;</code><br><small>参数 · 必填</small> | 异步工厂。收到上下文和取消信号后返回实现 BackendExecution 的句柄。 |
| <a class="api-member" id="custombackend-constructor-supportscommands" data-path="constructor.supportsCommands" href="#custombackend-constructor-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>参数 · 可选 · 默认 `true`</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="custombackend-constructor-supportsnetwork" data-path="constructor.supportsNetwork" href="#custombackend-constructor-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>参数 · 可选 · 默认 `false`</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |

## 定义与源码注释

```ts
/** Wrap a trusted execution factory. The provider must enforce the capabilities it advertises. */
export declare class CustomBackend implements SandboxBackend {
  readonly open: SandboxBackend["open"];
  readonly supportsCommands: boolean;
  readonly supportsNetwork: boolean;
  readonly name = "custom";
  constructor(
    open: SandboxBackend["open"],
    supportsCommands?: boolean,
    supportsNetwork?: boolean,
  );
}
```

<!-- /api -->
