---
title: BackendReply · TypeScript API
pageClass: api-reference api-detail
---

# BackendReply {#backendreply}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议)

执行句柄直接返回的结果。SDK 按 UTF-8 字节核对输出，按[提交策略](../../concepts/workspace#传输与提交)处理同步卷。每个返回的卷都要提供完整最终视图，省略整个卷表示保持原样。

<!-- api:BackendReply -->

类型 · `import type { BackendReply } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/contracts.mts#L254)

## 成员与类型

| [`BackendReply`](#backendreply) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendreply-exitcode" data-path="exitCode" href="#backendreply-exitcode"><code>exitCode</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 执行模块报告的退出状态，0 代表成功。不能省略该字段。 |
| <a class="api-member" id="backendreply-stdout" data-path="stdout" href="#backendreply-stdout"><code>stdout</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 脚本标准输出。省略时使用空字符串，按 UTF-8 字节计数。 |
| <a class="api-member" id="backendreply-stderr" data-path="stderr" href="#backendreply-stderr"><code>stderr</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 脚本标准错误。省略时使用空字符串，默认和标准输出共用限额。 |
| <a class="api-member" id="backendreply-timedout" data-path="timedOut" href="#backendreply-timedout"><code>timedOut</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 是否因超时结束，默认假。内置运行时超时返回 124，脚本主动退出 124 时该标记仍为假。 |
| <a class="api-member" id="backendreply-outputlimited" data-path="outputLimited" href="#backendreply-outputlimited"><code>outputLimited</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 执行因输出超限而终止时为真，默认假。此时退出码非零，任何提交策略都不会发布此次暂存修改。 |
| <a class="api-member" id="backendreply-trees" data-path="trees" href="#backendreply-trees"><code>trees</code></a><br><code class="api-type">Record&lt;string, <a href="./backendfiletree">BackendFileTree</a>&gt;</code><br><small>字段 · 可选</small> | 按挂载名返回允许提交的可写同步卷的完整文件树。缺项表示不更新该卷，空树可能删除其中的原有文件。 |

## 定义与源码注释

```ts
/** A successful staged update returns a complete tree for each changed mount. */
export type BackendReply = {
  exitCode: number;
  stdout?: string;
  stderr?: string;
  timedOut?: boolean;
  outputLimited?: boolean;
  trees?: Record<string, BackendFileTree>;
};
```

<!-- /api -->
