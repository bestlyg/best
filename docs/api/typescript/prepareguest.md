---
title: backend.prepareGuest · TypeScript API
pageClass: api-reference api-detail
---

# backend.prepareGuest {#prepareguest}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `prepare_guest`](../python/prepare-guest)

借助应用提供的命令传输函数，校验 Linux 来宾、探测模块摘要并在缺失时上传。把返回命令交给同一受信账户运行。见[远程部署](../../concepts/protocol#guest-setup)。

<!-- api:backend.prepareGuest -->

函数 · `import { prepareGuest } from "best-sandbox/backend"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/guest.mts#L12)

## 参数与返回值

| [`backend.prepareGuest`](#prepareguest) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="prepareguest-exchange" data-path="exchange" href="#prepareguest-exchange"><code>exchange</code></a><br><code class="api-type"><a href="./guestexchange">GuestExchange</a></code><br><small>参数 · 必填</small> | 在同一受信 Linux 账户下执行准备命令，将载荷写入标准输入并返回标准输出。不记录载荷。 |
| <a class="api-member" id="prepareguest-signal" data-path="signal" href="#prepareguest-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 由调用方提供的取消信号，SDK 另设准备时限。 |
| <a class="api-member" id="prepareguest-return" data-path="return" href="#prepareguest-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>返回</small> | 本地根据模块摘要构造的来宾启动命令，在同一账户下执行。 |

## 定义与源码注释

```ts
/** Provision this SDK’s Node module. Only trusted local inputs determine the returned command. */
export declare function prepareGuest(
  exchange: GuestExchange,
  signal: AbortSignal,
): Promise<string>;
```

<!-- /api -->
