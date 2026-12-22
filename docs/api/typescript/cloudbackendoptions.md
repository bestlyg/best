---
title: CloudBackendOptions · TypeScript API
pageClass: api-reference api-detail
---

# CloudBackendOptions {#cloudbackendoptions}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端)

E2B 与 Cube 共享的模板、凭据、卷模式和池配置。`maxInstances` 为 1 到 128，`idleSeconds` 为 0 到 600 秒。`provider` 可注入实例工厂。

<!-- api:CloudBackendOptions -->

类型 · `import type { CloudBackendOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/cloud.mts#L74)

## 成员与类型

| [`CloudBackendOptions`](#cloudbackendoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cloudbackendoptions-template" data-path="template" href="#cloudbackendoptions-template"><code>template</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="cloudbackendoptions-apikey" data-path="apiKey" href="#cloudbackendoptions-apikey"><code>apiKey</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 控制面鉴权使用的非空密钥。由宿主保管，不放入脚本环境。TOML 配置改用 api_key_file 指定密钥文件的绝对路径。 |
| <a class="api-member" id="cloudbackendoptions-volumemode" data-path="volumeMode" href="#cloudbackendoptions-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="cloudbackendoptions-idleseconds" data-path="idleSeconds" href="#cloudbackendoptions-idleseconds"><code>idleSeconds</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 关闭会话后允许复用空闲实例的秒数。取 0 到 600 的整数，默认 0 立即回收。复用按身份与版本隔离。 |
| <a class="api-member" id="cloudbackendoptions-failureretentionseconds" data-path="failureRetentionSeconds" href="#cloudbackendoptions-failureretentionseconds"><code>failureRetentionSeconds</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 直接云后端在最后一次命令明确失败后隔离保留实例的秒数，范围 0 到 600。默认关闭。 |
| <a class="api-member" id="cloudbackendoptions-maxinstances" data-path="maxInstances" href="#cloudbackendoptions-maxinstances"><code>maxInstances</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 本后端同时占用的实例数上限，取 1 到 128 的整数，默认 4。全部在用时新申请会失败。 |
| <a class="api-member" id="cloudbackendoptions-provider" data-path="provider" href="#cloudbackendoptions-provider"><code>provider</code></a><br><code class="api-type">(opts: Record&lt;string, unknown&gt;) =&gt; Promise&lt;<a href="./cloudvm">CloudVM</a>&gt;</code><br><small>字段 · 可选</small> | 自定义的异步实例工厂。默认使用云 SDK。工厂收到的配置含凭证，只能交给受信代码。 |
| <a class="api-member" id="cloudbackendoptions-provider-opts" data-path="provider.opts" href="#cloudbackendoptions-provider-opts"><code>provider.<wbr>opts</code></a><br><code class="api-type">Record&lt;string, unknown&gt;</code><br><small>参数 · 必填</small> | 创建时的云配置，包括模板、鉴权、超时和网络限制。 |
| <a class="api-member" id="cloudbackendoptions-provider-return" data-path="provider.return" href="#cloudbackendoptions-provider-return"><code>provider.<wbr>return</code></a><br><code class="api-type">Promise&lt;<a href="./cloudvm">CloudVM</a>&gt;</code><br><small>返回</small> | 已就绪并实现 CloudVM 操作的实例，后续由后端管理生命周期。 |

## 定义与源码注释

```ts
export type CloudBackendOptions = {
  template: string;
  apiKey: string;
  volumeMode?: "sync" | "fuse";
  idleSeconds?: number;
  failureRetentionSeconds?: number;
  maxInstances?: number;
  provider?: (opts: Record<string, unknown>) => Promise<CloudVM>;
};
```

<!-- /api -->
