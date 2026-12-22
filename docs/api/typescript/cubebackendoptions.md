---
title: CubeBackendOptions · TypeScript API
pageClass: api-reference api-detail
---

# CubeBackendOptions {#cubebackendoptions}

[TypeScript API](../typescript) · [签名依赖](../typescript#签名依赖)

在 CloudBackendOptions 上扩展控制面与来宾地址。

<!-- api:CubeBackendOptions -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/cloud.mts#L83)

## 成员与类型

| [`CubeBackendOptions`](#cubebackendoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubebackendoptions-template" data-path="template" href="#cubebackendoptions-template"><code>template</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CloudBackendOptions](./cloudbackendoptions)</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="cubebackendoptions-apikey" data-path="apiKey" href="#cubebackendoptions-apikey"><code>apiKey</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CloudBackendOptions](./cloudbackendoptions)</small> | 控制面鉴权使用的非空密钥。由宿主保管，不放入脚本环境。TOML 配置改用 api_key_file 指定密钥文件的绝对路径。 |
| <a class="api-member" id="cubebackendoptions-volumemode" data-path="volumeMode" href="#cubebackendoptions-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选 · 来自 [CloudBackendOptions](./cloudbackendoptions)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="cubebackendoptions-idleseconds" data-path="idleSeconds" href="#cubebackendoptions-idleseconds"><code>idleSeconds</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 来自 [CloudBackendOptions](./cloudbackendoptions)</small> | 关闭会话后允许复用空闲实例的秒数。取 0 到 600 的整数，默认 0 立即回收。复用按身份与版本隔离。 |
| <a class="api-member" id="cubebackendoptions-failureretentionseconds" data-path="failureRetentionSeconds" href="#cubebackendoptions-failureretentionseconds"><code>failureRetentionSeconds</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 来自 [CloudBackendOptions](./cloudbackendoptions)</small> | 直接云后端在最后一次命令明确失败后隔离保留实例的秒数，范围 0 到 600。默认关闭。 |
| <a class="api-member" id="cubebackendoptions-maxinstances" data-path="maxInstances" href="#cubebackendoptions-maxinstances"><code>maxInstances</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 来自 [CloudBackendOptions](./cloudbackendoptions)</small> | 本后端同时占用的实例数上限，取 1 到 128 的整数，默认 4。全部在用时新申请会失败。 |
| <a class="api-member" id="cubebackendoptions-provider" data-path="provider" href="#cubebackendoptions-provider"><code>provider</code></a><br><code class="api-type">(opts: Record&lt;string, unknown&gt;) =&gt; Promise&lt;<a href="./cloudvm">CloudVM</a>&gt;</code><br><small>字段 · 可选 · 来自 [CloudBackendOptions](./cloudbackendoptions)</small> | 自定义的异步实例工厂。默认使用云 SDK。工厂收到的配置含凭证，只能交给受信代码。 |
| <a class="api-member" id="cubebackendoptions-provider-opts" data-path="provider.opts" href="#cubebackendoptions-provider-opts"><code>provider.<wbr>opts</code></a><br><code class="api-type">Record&lt;string, unknown&gt;</code><br><small>参数 · 必填 · 来自 [CloudBackendOptions](./cloudbackendoptions)</small> | 创建时的云配置，包括模板、鉴权、超时和网络限制。 |
| <a class="api-member" id="cubebackendoptions-provider-return" data-path="provider.return" href="#cubebackendoptions-provider-return"><code>provider.<wbr>return</code></a><br><code class="api-type">Promise&lt;<a href="./cloudvm">CloudVM</a>&gt;</code><br><small>返回 · 来自 [CloudBackendOptions](./cloudbackendoptions)</small> | 已就绪并实现 CloudVM 操作的实例，后续由后端管理生命周期。 |
| <a class="api-member" id="cubebackendoptions-endpoint" data-path="endpoint" href="#cubebackendoptions-endpoint"><code>endpoint</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 必填的控制面 HTTP(S) 地址，用于申请和管理实例。不能包含用户名、密码、查询串或片段。 |
| <a class="api-member" id="cubebackendoptions-sandboxurl" data-path="sandboxUrl" href="#cubebackendoptions-sandboxurl"><code>sandboxUrl</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 来宾服务地址，必填。使用独立的来宾入口和访问令牌，不能带查询串或片段。 |

## 定义与源码注释

```ts
type CubeBackendOptions = CloudBackendOptions & {
  endpoint: string;
  sandboxUrl: string;
};
```

<!-- /api -->
