---
title: backend.GuestExchange · TypeScript API
pageClass: api-reference api-detail
---

# backend.GuestExchange {#guestexchange}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端)

[prepareGuest](./prepareguest) 使用的受信传输函数。在同一目标账户下运行给定命令，将载荷写入标准输入并返回标准输出。应传递取消信号，避免记录载荷。

<!-- api:backend.GuestExchange -->

类型 · `import type { GuestExchange } from "best-sandbox/backend"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/guest.mts#L6)

## 成员与类型

| [`backend.GuestExchange`](#guestexchange) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="guestexchange-command" data-path="command" href="#guestexchange-command"><code>command</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | SDK 构造的来宾准备命令，经受信传输交给 Linux shell。 |
| <a class="api-member" id="guestexchange-payload" data-path="payload" href="#guestexchange-payload"><code>payload</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 写入命令标准输入的 ASCII 内容，探测命令传空字符串。 |
| <a class="api-member" id="guestexchange-signal" data-path="signal" href="#guestexchange-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 取消或准备超时时通知传输层停止来宾命令。 |
| <a class="api-member" id="guestexchange-return" data-path="return" href="#guestexchange-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>返回</small> | 命令返回的短状态文本。启动与传输错误应抛出异常。 |

## 定义与源码注释

```ts
/** Run a trusted setup command in the guest, writing payload to stdin. */
export type GuestExchange = (
  command: string,
  payload: string,
  signal: AbortSignal,
) => Promise<string>;
```

<!-- /api -->
