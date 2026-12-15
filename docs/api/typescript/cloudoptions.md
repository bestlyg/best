---
title: CloudOptions · TypeScript API
pageClass: api-reference api-detail
---

# CloudOptions {#cloudoptions}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端)

E2B 与 Cube 共享的模板、凭据、卷模式和池配置。`maxInstances` 为 1 到 128，`idleSeconds` 为 0 到 600 秒。`provider` 可注入实例工厂。

<!-- api:CloudOptions -->

类型 · `import type { CloudOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L436)

## 成员与类型

| [`CloudOptions`](#cloudoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cloudoptions-template" data-path="template" href="#cloudoptions-template"><code>template</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="cloudoptions-apikey" data-path="apiKey" href="#cloudoptions-apikey"><code>apiKey</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 控制面鉴权使用的非空密钥。由宿主保管，不放入脚本环境。TOML 配置改用 api_key_file 指定密钥文件的绝对路径。 |
| <a class="api-member" id="cloudoptions-volumemode" data-path="volumeMode" href="#cloudoptions-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="cloudoptions-idleseconds" data-path="idleSeconds" href="#cloudoptions-idleseconds"><code>idleSeconds</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 关闭会话后允许复用空闲实例的秒数。取 0 到 600 的整数，默认 0 立即回收。复用按身份与版本隔离。 |
| <a class="api-member" id="cloudoptions-maxinstances" data-path="maxInstances" href="#cloudoptions-maxinstances"><code>maxInstances</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 本后端同时占用的实例数上限，取 1 到 128 的整数，默认 4。全部在用时新申请会失败。 |
| <a class="api-member" id="cloudoptions-provider" data-path="provider" href="#cloudoptions-provider"><code>provider</code></a><br><code class="api-type">(opts: Record&lt;string, unknown&gt;) =&gt; Promise&lt;<a href="./cloudvm.html">CloudVM</a>&gt;</code><br><small>字段 · 可选</small> | 自定义的异步实例工厂。默认使用云 SDK。工厂收到的配置含凭证，只能交给受信代码。 |
| <a class="api-member" id="cloudoptions-provider-opts" data-path="provider.opts" href="#cloudoptions-provider-opts"><code>provider.<wbr>opts</code></a><br><code class="api-type">Record&lt;string, unknown&gt;</code><br><small>参数 · 必填</small> | 创建时的云配置，包括模板、鉴权、超时和网络限制。 |
| <a class="api-member" id="cloudoptions-provider-return" data-path="provider.return" href="#cloudoptions-provider-return"><code>provider.<wbr>return</code></a><br><code class="api-type">Promise&lt;<a href="./cloudvm.html">CloudVM</a>&gt;</code><br><small>返回</small> | 已就绪并实现 CloudVM 操作的实例，后续由后端管理生命周期。 |

## 定义与源码注释

```ts
export type CloudOptions = {
  template: string;
  apiKey: string;
  volumeMode?: "sync" | "fuse";
  idleSeconds?: number;
  maxInstances?: number;
  provider?: (opts: Record<string, unknown>) => Promise<CloudVM>;
};
```

<!-- /api -->
