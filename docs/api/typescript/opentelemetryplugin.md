---
title: openTelemetryPlugin · TypeScript API
pageClass: api-reference api-detail
---

# openTelemetryPlugin {#opentelemetryplugin}

[TypeScript API](../typescript) · [生命周期插件](../typescript#生命周期插件) · [Python 的 `opentelemetry_plugin`](../python/opentelemetry-plugin)


由应用配置采样和导出器。见 [OpenTelemetry 插件](../../plugins/opentelemetry)。

<!-- api:openTelemetryPlugin -->

函数 · `import { openTelemetryPlugin } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/telemetry.mts#L5)

## 参数与返回值

| [`openTelemetryPlugin`](#opentelemetryplugin) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opentelemetryplugin-return" data-path="return" href="#opentelemetryplugin-return"><code>返回值</code></a><br><code class="api-type"><a href="./sandboxplugin">SandboxPlugin</a></code><br><small>返回</small> | 复用宿主 OpenTelemetry 提供方，记录执行跨度、时长和工作区传输字节。 |

## 定义与源码注释

```ts
/** Use the host's OpenTelemetry providers without configuring an exporter. */
export declare function openTelemetryPlugin(): SandboxPlugin;
```

<!-- /api -->
