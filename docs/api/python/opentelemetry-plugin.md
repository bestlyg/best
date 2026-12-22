---
title: opentelemetry_plugin · Python API
pageClass: api-reference api-detail
---

# opentelemetry_plugin {#opentelemetry-plugin}

[Python API](../python) · [生命周期插件](../python#生命周期插件) · [TypeScript 的 `openTelemetryPlugin`](../typescript/opentelemetryplugin)


由应用配置采样和导出器。见 [OpenTelemetry 插件](../../plugins/opentelemetry)。

<!-- api:opentelemetry_plugin -->

函数 · `from best_sandbox import opentelemetry_plugin` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/plugins.py#L222)

## 参数与返回值

| [`opentelemetry_plugin`](#opentelemetry-plugin) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opentelemetry-plugin-return" data-path="return" href="#opentelemetry-plugin-return"><code>返回值</code></a><br><code class="api-type"><a href="./sandboxplugin">SandboxPlugin</a></code><br><small>返回</small> | 复用宿主 OpenTelemetry 提供方，记录执行跨度、时长和工作区传输字节。 |

## 定义与源码注释

```python
def opentelemetry_plugin() -> SandboxPlugin:
    """Record execution spans, duration and workspace bytes with the host's OpenTelemetry providers."""
    ...
```

<!-- /api -->
