---
title: BackendReply · TypeScript API
pageClass: api-reference api-detail
---

# BackendReply {#backendreply}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议)

执行句柄直接返回的结果。同步模式下，只在成功时处理回写。若返回某个卷，必须包含它的完整最终视图。省略整个卷表示保持原样。

<!-- api:BackendReply -->

类型 · `import type { BackendReply } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L251)

## 成员与类型

| [`BackendReply`](#backendreply) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendreply-stdout" data-path="stdout" href="#backendreply-stdout"><code>stdout</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CommandResult](./commandresult)</small> | 标准输出文本。命令成功时包含校验后的结果，脚本输出保留原始换行。 |
| <a class="api-member" id="backendreply-stderr" data-path="stderr" href="#backendreply-stderr"><code>stderr</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CommandResult](./commandresult)</small> | 返回的标准错误文本，没有内容时也应传入空字符串。 |
| <a class="api-member" id="backendreply-exitcode" data-path="exitCode" href="#backendreply-exitcode"><code>exitCode</code></a><br><code class="api-type">number</code><br><small>字段 · 必填 · 来自 [CommandResult](./commandresult)</small> | 执行模块报告的退出状态，0 代表成功。不能省略该字段。 |
| <a class="api-member" id="backendreply-timedout" data-path="timedOut" href="#backendreply-timedout"><code>timedOut</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 是否因超时结束，默认假。内置运行时超时返回 124，脚本主动退出 124 时该标记仍为假。 |
| <a class="api-member" id="backendreply-outputlimited" data-path="outputLimited" href="#backendreply-outputlimited"><code>outputLimited</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 执行因输出超限而终止，禁止提交暂存结果。 |
| <a class="api-member" id="backendreply-trees" data-path="trees" href="#backendreply-trees"><code>trees</code></a><br><code class="api-type">Record&lt;string, <a href="./backendfiletree">BackendFileTree</a>&gt;</code><br><small>字段 · 可选</small> | 成功执行后按挂载名返回发生变化的完整文件树。缺项表示不更新该卷，空树可能删除其中的原有文件。 |

## 定义与源码注释

```ts
/** A successful staged update returns a complete tree for each changed mount. */
export type BackendReply = Omit<CommandResult, "file"> & {
  timedOut?: boolean;
  outputLimited?: boolean;
  trees?: Record<string, BackendFileTree>;
};
```

<!-- /api -->
