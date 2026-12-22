---
title: BackendDispatch · TypeScript API
pageClass: api-reference api-detail
---

# BackendDispatch {#backenddispatch}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议)

运行期间向宿主分派 `command` 或 `volume` 请求。返回值的实际结构取决于操作，调用者需检查响应或处理拒绝。

<!-- api:BackendDispatch -->

类型 · `import type { BackendDispatch } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/contracts.mts#L263)

## 成员与类型

| [`BackendDispatch`](#backenddispatch) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backenddispatch-frame" data-path="frame" href="#backenddispatch-frame"><code>frame</code></a><br><code class="api-type">Record&lt;string, any&gt;</code><br><small>参数 · 必填</small> | 来自执行模块的回调请求。按 op 选择字段，增量工作区启用后才支持 workspace 和 phase。 |
| <a class="api-member" id="backenddispatch-return" data-path="return" href="#backenddispatch-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;unknown&gt;</code><br><small>返回</small> | 异步返回命令结果、文件数据、卷操作结果或阶段确认。未知操作、未授权命令或不可用的卷会使调用失败。 |
| <a class="api-member" id="backenddispatch-frame-op" data-path="frame.op" href="#backenddispatch-frame-op"><code>frame.<wbr>op</code></a><br><code class="api-type">"command" &#124; "commandChunk" &#124; "volume" &#124; "workspace" &#124; "phase"</code><br><small>字段 · 必填 · 调用约定</small> | 选择命令、命令结果分块、实时卷、增量工作区或阶段通知。 |
| <a class="api-member" id="backenddispatch-frame-stage" data-path="frame.stage" href="#backenddispatch-frame-stage"><code>frame.<wbr>stage</code></a><br><code class="api-type">"execute" &#124; "collect"</code><br><small>字段 · 可选 · 调用约定</small> | 增量工作区的阶段通知。execute 开始计算脚本时间，collect 开始计算回收时间。 |
| <a class="api-member" id="backenddispatch-frame-details" data-path="frame.details" href="#backenddispatch-frame-details"><code>frame.<wbr>details</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选 · 调用约定</small> | 列目录时是否尝试补齐文件元数据。 |
| <a class="api-member" id="backenddispatch-frame-file" data-path="frame.file" href="#backenddispatch-frame-file"><code>frame.<wbr>file</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | 命令输入文件的 Base64 内容，解码后最多 2 MiB，必须是 UTF-8 文本。 |
| <a class="api-member" id="backenddispatch-frame-name" data-path="frame.name" href="#backenddispatch-frame-name"><code>frame.<wbr>name</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | command 请求必须指定已注册的命令名称。 |
| <a class="api-member" id="backenddispatch-frame-args" data-path="frame.args" href="#backenddispatch-frame-args"><code>frame.<wbr>args</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 执行模块传来的命令行参数，最多 256 项，每项最多 8192 个字符。SDK 解析并校验后才调用处理器。 |
| <a class="api-member" id="backenddispatch-frame-path" data-path="frame.path" href="#backenddispatch-frame-path"><code>frame.<wbr>path</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | volume 请求使用卷内文件的逻辑绝对路径，workspace 请求使用含卷名的相对路径，如 output/report.txt。 |
| <a class="api-member" id="backenddispatch-frame-method" data-path="frame.method" href="#backenddispatch-frame-method"><code>frame.<wbr>method</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | volume 操作包括 list、stat、read 等。workspace 使用 get 或 put 传输增量块。 |
| <a class="api-member" id="backenddispatch-frame-offset" data-path="frame.offset" href="#backenddispatch-frame-offset"><code>frame.<wbr>offset</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | 目录请求中的条目偏移，或数据传输中的字节偏移。从 0 开始。 |
| <a class="api-member" id="backenddispatch-frame-length" data-path="frame.length" href="#backenddispatch-frame-length"><code>frame.<wbr>length</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | 分段读取希望获得的最大字节数。 |
| <a class="api-member" id="backenddispatch-frame-size" data-path="frame.size" href="#backenddispatch-frame-size"><code>frame.<wbr>size</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | truncate 操作指定的目标文件字节数。 |
| <a class="api-member" id="backenddispatch-frame-to" data-path="frame.to" href="#backenddispatch-frame-to"><code>frame.<wbr>to</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | rename 操作的目标逻辑路径。必须在同一挂载内。 |
| <a class="api-member" id="backenddispatch-frame-data" data-path="frame.data" href="#backenddispatch-frame-data"><code>frame.<wbr>data</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | write 或 put 操作要写入的 Base64 字节内容。 |

## 定义与源码注释

```ts
/** Handle an execution worker callback for a host command or live volume operation. */
export type BackendDispatch = (
  frame: Record<string, any>,
) => Promise<unknown>;
```

<!-- /api -->
