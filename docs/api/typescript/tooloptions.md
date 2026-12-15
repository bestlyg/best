---
title: ToolOptions · TypeScript API
pageClass: api-reference api-detail
---

# ToolOptions {#tooloptions}

[TypeScript API](../typescript) · [签名依赖](../typescript#签名依赖)

框架调用默认超时 30 秒、输出上限 65,536 字节。宿主在注册时指定，模型只提供代码。

<!-- api:ToolOptions -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/harness.mts#L6)

## 成员与类型

| [`ToolOptions`](#tooloptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="tooloptions-timeout" data-path="timeout" href="#tooloptions-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="tooloptions-maxoutputbytes" data-path="maxOutputBytes" href="#tooloptions-maxoutputbytes"><code>maxOutputBytes</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |

## 定义与源码注释

```ts
/** Host-defined timeout in seconds and byte limit. Model arguments cannot change these bounds. */
export type ToolOptions = {
  timeout?: number;
  maxOutputBytes?: number;
};
```

<!-- /api -->
