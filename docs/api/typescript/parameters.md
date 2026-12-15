---
title: parameters · TypeScript API
pageClass: api-reference api-detail
---

# parameters {#parameters}

[TypeScript API](../typescript) · [签名依赖](../typescript#签名依赖)

Pi 工具使用的参数 Schema，要求 `code` 是非空字符串。

<!-- api:parameters -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/piagent.mts#L6)

## 成员与类型

| [`parameters`](#parameters) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="parameters-value" data-path="value" href="#parameters-value"><code>parameters</code></a><br><code class="api-type">import("@earendil-works/pi-schema").Schema&lt;{ code: string; }&gt;</code><br><small>常量</small> | Pi 工具共用的输入校验模式。只接收 code，不允许模型指定预算或环境。 |
| <a class="api-member" id="parameters-code" data-path="code" href="#parameters-code"><code>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

## 定义与源码注释

```ts
declare const parameters: import("@earendil-works/pi-schema").Schema<{
  code: string;
}>;
```

<!-- /api -->
