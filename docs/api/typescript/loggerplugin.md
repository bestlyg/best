---
title: loggerPlugin · TypeScript API
pageClass: api-reference api-detail
---

# loggerPlugin {#loggerplugin}

[TypeScript API](../typescript) · [生命周期插件](../typescript#生命周期插件) · [Python 的 `logger_plugin`](../python/logger-plugin)

把应用已有的日志对象转换成 [SandboxPlugin](./sandboxplugin)。插件通过 `info` 写入元数据，不包含脚本、环境变量和标准输出。用法见[日志插件](../../plugins/logger)。

<!-- api:loggerPlugin -->

函数 · `import { loggerPlugin } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/plugins.mts#L105)

## 参数与返回值

| [`loggerPlugin`](#loggerplugin) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="loggerplugin-logger" data-path="logger" href="#loggerplugin-logger"><code>logger</code></a><br><code class="api-type">{ info(message: string): void; }</code><br><small>参数 · 必填</small> | 应用提供的日志对象，需支持同步 info(message) 方法。 |
| <a class="api-member" id="loggerplugin-logger-info" data-path="logger.info" href="#loggerplugin-logger-info"><code>logger.<wbr>info()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 写入一条 JSON 格式的事件日志。 |
| <a class="api-member" id="loggerplugin-logger-info-message" data-path="logger.info.message" href="#loggerplugin-logger-info-message"><code>logger.<wbr>info.<wbr>message</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 单条 JSON 文本。字段统一使用 sandboxId、callId 等驼峰名称。 |
| <a class="api-member" id="loggerplugin-return" data-path="return" href="#loggerplugin-return"><code>返回值</code></a><br><code class="api-type"><a href="./sandboxplugin">SandboxPlugin</a></code><br><small>返回</small> | 只实现通用事件钩子的日志插件。将它放入 plugins 后才开始记录。 |

## 定义与源码注释

```ts
/** Send one JSON line per event to logger.info using the cross-SDK field names. */
export declare function loggerPlugin(logger: {
  info(message: string): void;
}): SandboxPlugin;
```

<!-- /api -->
