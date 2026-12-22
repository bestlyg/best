---
title: SyncRequest · TypeScript API
pageClass: api-reference api-detail
---

# SyncRequest {#syncrequest}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `SyncRequest`](../python/syncrequest)

[同步适配器](../../backend/sync)收到的调用参数。按绝对路径读取文件，环境变量取自本次调用的 scope。

<!-- api:SyncRequest -->

类型 · `import type { SyncRequest } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/sync.mts#L19)

## 成员与类型

| [`SyncRequest`](#syncrequest) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncrequest-scope" data-path="scope" href="#syncrequest-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>只读 · 字段 · 必填</small> | 本次会话标识、最终环境变量、权限与资源上限。只交给受信适配器。 |
| <a class="api-member" id="syncrequest-kind" data-path="kind" href="#syncrequest-kind"><code>kind</code></a><br><code class="api-type"><a href="./runtimekind">RuntimeKind</a></code><br><small>只读 · 字段 · 必填</small> | 宿主允许的脚本语言。服务未实现时必须拒绝。 |
| <a class="api-member" id="syncrequest-code" data-path="code" href="#syncrequest-code"><code>code</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 内联源码。按文件运行时为空字符串。 |
| <a class="api-member" id="syncrequest-entry" data-path="entry" href="#syncrequest-entry"><code>entry</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 可选</small> | 按文件运行时的逻辑绝对路径，在 files 中查找脚本。 |
| <a class="api-member" id="syncrequest-argv" data-path="argv" href="#syncrequest-argv"><code>argv</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 字段 · 必填</small> | 按原顺序传给脚本的参数，不做 shell 拼接。 |
| <a class="api-member" id="syncrequest-cwd" data-path="cwd" href="#syncrequest-cwd"><code>cwd</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 可选</small> | 指定时用作脚本工作目录的逻辑绝对路径。 |
| <a class="api-member" id="syncrequest-stdin" data-path="stdin" href="#syncrequest-stdin"><code>stdin</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 可选</small> | 传给脚本的标准输入文本。 |
| <a class="api-member" id="syncrequest-timeout" data-path="timeout" href="#syncrequest-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 必填</small> | 脚本执行时限，单位为秒。服务负责按时终止进程。 |
| <a class="api-member" id="syncrequest-maxoutputbytes" data-path="maxOutputBytes" href="#syncrequest-maxoutputbytes"><code>maxOutputBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 必填</small> | 输出字节上限。默认两路共享，配置了独立错误流上限时仅限制标准输出。 |
| <a class="api-member" id="syncrequest-files" data-path="files" href="#syncrequest-files"><code>files</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, Uint8Array &#124; null&gt;&gt;</code><br><small>只读 · 字段 · 必填</small> | 本次可见文件的绝对路径到原始字节映射。目录与挂载根为 None 或 null，零字节文件仍是字节数组。 |
| <a class="api-member" id="syncrequest-writablemounts" data-path="writableMounts" href="#syncrequest-writablemounts"><code>writableMounts</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 字段 · 必填</small> | 允许写入的挂载根。写入具体路径仍须满足权限和卷能力。 |

## 定义与源码注释

```ts
/** One authorized file snapshot and invocation for a trusted execution service. */
export type SyncRequest = Readonly<{
  scope: SessionScope;
  kind: RuntimeKind;
  code: string;
  entry?: string;
  argv: readonly string[];
  cwd?: string;
  stdin?: string;
  timeout: number;
  maxOutputBytes: number;
  files: Readonly<Record<string, Uint8Array | null>>;
  writableMounts: readonly string[];
}>;
```

<!-- /api -->
