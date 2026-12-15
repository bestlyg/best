---
title: Frame · TypeScript API
pageClass: api-reference api-detail
---

# Frame {#frame}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议)

单次执行请求。`timeout` 以秒计，`maxOutput` 以字节计。`trees` 使用不带斜线的挂载名，`live` 指定实时访问的卷。

<!-- api:Frame -->

类型 · `import type { Frame } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L73)

## 成员与类型

| [`Frame`](#frame) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="frame-protocol" data-path="protocol" href="#frame-protocol"><code>protocol</code></a><br><code class="api-type">1 &#124; 2 &#124; 3 &#124; 4</code><br><small>字段 · 必填</small> | 协议版本与 kind 必须配对。1 用于 Bash 和 Python，2 用于 JavaScript，3 用于 TypeScript，4 用于按路径运行文件。 |
| <a class="api-member" id="frame-kind" data-path="kind" href="#frame-kind"><code>kind</code></a><br><code class="api-type">"bash" &#124; "python" &#124; "js" &#124; "ts"</code><br><small>字段 · 必填</small> | 文件模式由后缀选择 bash、python、js 或 ts。内联脚本使用协议 1 至 3。 |
| <a class="api-member" id="frame-entry" data-path="entry" href="#frame-entry"><code>entry</code></a><br><code class="api-type">string</code><br><small>字段 · 仅协议 4 必填</small> | 仅协议 4 要求此字段。必须是本次挂载中可读的脚本逻辑绝对路径。 |
| <a class="api-member" id="frame-env" data-path="env" href="#frame-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选</small> | 合并后的显式环境映射。省略时不额外注入变量。 |
| <a class="api-member" id="frame-code" data-path="code" href="#frame-code"><code>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 内联脚本的源码。协议 4 要求传空字符串。 |
| <a class="api-member" id="frame-timeout" data-path="timeout" href="#frame-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 本次执行的超时秒数。运行器应在超时后结束本次任务。 |
| <a class="api-member" id="frame-maxoutput" data-path="maxOutput" href="#frame-maxoutput"><code>maxOutput</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 标准输出和标准错误合计允许返回的字节上限。 |
| <a class="api-member" id="frame-commands" data-path="commands" href="#frame-commands"><code>commands</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 脚本可使用的宿主命令名列表。具体处理函数留在宿主。 |
| <a class="api-member" id="frame-trees" data-path="trees" href="#frame-trees"><code>trees</code></a><br><code class="api-type">Record&lt;string, <a href="./tree.html">Tree</a>&gt;</code><br><small>字段 · 必填</small> | 以不带开头斜线的挂载名为键，值为该卷过滤后的完整暂存树。 |
| <a class="api-member" id="frame-live" data-path="live" href="#frame-live"><code>live</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 按需访问的服务卷名列表，不带开头斜线。通过 Dispatch 请求宿主读取。 |
| <a class="api-member" id="frame-writable" data-path="writable" href="#frame-writable"><code>writable</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 本次允许回写的暂存卷名列表。每项修改仍须通过权限与版本校验。 |
| <a class="api-member" id="frame-denywrite" data-path="denyWrite" href="#frame-denywrite"><code>denyWrite</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 禁止修改的逻辑路径及其子树。包括读拒绝和显式写拒绝两部分。 |

## 定义与源码注释

```ts
/** Use v1 for Bash/Python, v2 for JavaScript v3 for TypeScript and v4 for files. Trees contain Base64 files and null directories. */
export type Frame = (
  | {
      protocol: 1;
      kind: "bash" | "python";
    }
  | {
      protocol: 2;
      kind: "js";
    }
  | {
      protocol: 3;
      kind: "ts";
    }
  | {
      protocol: 4;
      kind: "bash" | "python" | "js" | "ts";
      entry: string;
    }
) & {
  /** Explicit guest overrides. Missing means no additional variables. */
  env?: Readonly<Record<string, string>>;
  code: string;
  timeout: number;
  maxOutput: number;
  commands: string[];
  trees: Record<string, Tree>;
  live: string[];
  writable: string[];
  denyWrite: string[];
};
```

<!-- /api -->
