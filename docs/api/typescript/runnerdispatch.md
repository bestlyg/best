---
title: RunnerDispatch · TypeScript API
pageClass: api-reference api-detail
---

# RunnerDispatch {#runnerdispatch}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议)

运行期间向宿主分派 `command` 或 `volume` 请求。返回值的实际结构取决于操作，调用者需检查响应或处理拒绝。

<!-- api:RunnerDispatch -->

类型 · `import type { RunnerDispatch } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L222)

## 成员与类型

| [`RunnerDispatch`](#runnerdispatch) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runnerdispatch-frame" data-path="frame" href="#runnerdispatch-frame"><code>frame</code></a><br><code class="api-type">Record&lt;string, any&gt;</code><br><small>参数 · 必填</small> | 来自运行器的回调请求。op 为 command 时传 name、args，为 volume 时传 method、path 及读写参数。 |
| <a class="api-member" id="runnerdispatch-return" data-path="return" href="#runnerdispatch-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;unknown&gt;</code><br><small>返回</small> | 异步返回命令结果或卷操作结果。未知操作、未授权命令或不可用的卷会使调用失败。 |
| <a class="api-member" id="runnerdispatch-frame-op" data-path="frame.op" href="#runnerdispatch-frame-op"><code>frame.<wbr>op</code></a><br><code class="api-type">"command" &#124; "volume"</code><br><small>字段 · 必填 · 调用约定</small> | 选择宿主命令回调或在线卷操作，其他值会被拒绝。 |
| <a class="api-member" id="runnerdispatch-frame-name" data-path="frame.name" href="#runnerdispatch-frame-name"><code>frame.<wbr>name</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | command 请求必须指定已注册的命令名称。 |
| <a class="api-member" id="runnerdispatch-frame-args" data-path="frame.args" href="#runnerdispatch-frame-args"><code>frame.<wbr>args</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 可选 · 调用约定</small> | Runner 传来的命令行参数，最多 256 项，每项最多 8192 个字符。SDK 解析并校验后才调用处理器。 |
| <a class="api-member" id="runnerdispatch-frame-path" data-path="frame.path" href="#runnerdispatch-frame-path"><code>frame.<wbr>path</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | volume 请求要访问的逻辑绝对路径，挂载必须支持实时访问。 |
| <a class="api-member" id="runnerdispatch-frame-method" data-path="frame.method" href="#runnerdispatch-frame-method"><code>frame.<wbr>method</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | volume 请求的具体操作，例如 list、stat 或 read。每个操作单独校验权限。 |
| <a class="api-member" id="runnerdispatch-frame-offset" data-path="frame.offset" href="#runnerdispatch-frame-offset"><code>frame.<wbr>offset</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | 分段读取或写入的起始字节偏移，从 0 开始。 |
| <a class="api-member" id="runnerdispatch-frame-length" data-path="frame.length" href="#runnerdispatch-frame-length"><code>frame.<wbr>length</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | 分段读取希望获得的最大字节数。 |
| <a class="api-member" id="runnerdispatch-frame-size" data-path="frame.size" href="#runnerdispatch-frame-size"><code>frame.<wbr>size</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | truncate 操作指定的目标文件字节数。 |
| <a class="api-member" id="runnerdispatch-frame-to" data-path="frame.to" href="#runnerdispatch-frame-to"><code>frame.<wbr>to</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | rename 操作的目标逻辑路径。必须在同一挂载内。 |
| <a class="api-member" id="runnerdispatch-frame-data" data-path="frame.data" href="#runnerdispatch-frame-data"><code>frame.<wbr>data</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | write 操作要写入的 Base64 字节内容。 |

## 定义与源码注释

```ts
/** Handle a Runner callback for a host command or live volume operation. */
export type RunnerDispatch = (
  frame: Record<string, any>,
) => Promise<unknown>;
```

<!-- /api -->
