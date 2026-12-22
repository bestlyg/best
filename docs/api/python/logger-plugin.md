---
title: logger_plugin · Python API
pageClass: api-reference api-detail
---

# logger_plugin {#logger-plugin}

[Python API](../python) · [生命周期插件](../python#生命周期插件) · [TypeScript 的 `loggerPlugin`](../typescript/loggerplugin)

把应用已有的日志对象转换成 [SandboxPlugin](./sandboxplugin)。插件通过 `info` 写入元数据，不包含脚本、环境变量和标准输出。用法见[日志插件](../../plugins/logger)。

<!-- api:logger_plugin -->

函数 · `from best_sandbox import logger_plugin` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/plugins.py#L207)

## 参数与返回值

| [`logger_plugin`](#logger-plugin) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="logger-plugin-logger" data-path="logger" href="#logger-plugin-logger"><code>logger</code></a><br><code class="api-type">logging.Logger</code><br><small>参数 · 必填</small> | 应用提供的日志对象，需支持同步 info(message) 方法。 |
| <a class="api-member" id="logger-plugin-return" data-path="return" href="#logger-plugin-return"><code>返回值</code></a><br><code class="api-type"><a href="./sandboxplugin">SandboxPlugin</a></code><br><small>返回</small> | 只实现通用事件钩子的日志插件。将它放入 plugins 后才开始记录。 |

## 定义与源码注释

```python
def logger_plugin(logger: logging.Logger) -> SandboxPlugin:
    """Send one JSON line per event to logger.info, preserving the cross-SDK field names."""
    ...
```

<!-- /api -->
