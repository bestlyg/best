---
title: Logger · TypeScript API
pageClass: api-reference api-detail
---

# Logger {#logger}

[TypeScript API](../typescript) · [宿主接口](../typescript#宿主接口) · [Python 的 `Logger`](../python/logger)

`info` 接收包含事件元数据的 JSON 文本。与 [Observer](../../plugins/observer) 不同，日志器接收序列化后的字符串。建议交给有容量限制的队列处理慢速写入。

<!-- api:Logger -->

接口 · `import type { Logger } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L116)

## `info`

| [`Logger`](#logger) · `info` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="logger-info" data-path="info" href="#logger-info"><code>info()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 记录一次事件。日志写入失败不会中断调用。 |
| <a class="api-member" id="logger-info-message" data-path="info.message" href="#logger-info-message"><code>message</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已序列化的 JSON 事件，内容与 Observer.record 接收的元数据一致。 |

## 定义与源码注释

```ts
/** Accept a JSON event string. Do not put secrets in application-supplied IDs. */
export interface Logger {
  info(message: string): void;
}
```

<!-- /api -->
