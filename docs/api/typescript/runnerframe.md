---
title: RunnerFrame · TypeScript API
pageClass: api-reference api-detail
---

# RunnerFrame {#runnerframe}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议)

单次执行请求。`timeout` 以秒计，`maxOutput` 以字节计。`trees` 使用不带斜线的挂载名，`live` 指定实时访问的卷。

<!-- api:RunnerFrame -->

类型 · `import type { RunnerFrame } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L252)

## 成员与类型

| [`RunnerFrame`](#runnerframe) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runnerframe-protocol" data-path="protocol" href="#runnerframe-protocol"><code>protocol</code></a><br><code class="api-type">7</code><br><small>字段 · 必填</small> | SDK 和 Runner 使用的协议版本，固定为 7。 |
| <a class="api-member" id="runnerframe-limits" data-path="limits" href="#runnerframe-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>字段 · 可选</small> | 当前沙箱的资源上限，由执行端实施。 |
| <a class="api-member" id="runnerframe-workspacecache" data-path="workspaceCache" href="#runnerframe-workspacecache"><code>workspaceCache</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 每次打开会话生成的独立缓存标识。指定时工作区树使用字节数和 SHA-256 摘要。 |
| <a class="api-member" id="runnerframe-collectonfailure" data-path="collectOnFailure" href="#runnerframe-collectonfailure"><code>collectOnFailure</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 收到完整非零退出结果时仍收集文件。输出超限与传输异常除外。 |
| <a class="api-member" id="runnerframe-purgecache" data-path="purgeCache" href="#runnerframe-purgecache"><code>purgeCache</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 仅清理该会话的增量缓存，不启动脚本。 |
| <a class="api-member" id="runnerframe-kind" data-path="kind" href="#runnerframe-kind"><code>kind</code></a><br><code class="api-type"><a href="./runtimekind">RuntimeKind</a></code><br><small>字段 · 必填</small> | 选择 bash、python、js 或 ts。按文件执行时必须与文件后缀匹配。 |
| <a class="api-member" id="runnerframe-entry" data-path="entry" href="#runnerframe-entry"><code>entry</code></a><br><code class="api-type">string</code><br><small>字段 · 按文件执行时必填</small> | 按文件执行时指定脚本的逻辑绝对路径，必须在授权的挂载中可读。内联执行时省略。 |
| <a class="api-member" id="runnerframe-argv" data-path="argv" href="#runnerframe-argv"><code>argv</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选</small> | 逐项传给脚本的参数。最多 256 项，每项不超过 8192 字节，合计最多 64 KiB。 |
| <a class="api-member" id="runnerframe-cwd" data-path="cwd" href="#runnerframe-cwd"><code>cwd</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 已授权的挂载内工作目录，使用逻辑绝对路径。默认在挂载根目录执行。 |
| <a class="api-member" id="runnerframe-stdin" data-path="stdin" href="#runnerframe-stdin"><code>stdin</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 单独写入标准输入的 UTF-8 文本，最多 8 MiB。 |
| <a class="api-member" id="runnerframe-commandfiles" data-path="commandFiles" href="#runnerframe-commandfiles"><code>commandFiles</code></a><br><code class="api-type">Record&lt;string, &#91;string, string&#93;&gt;</code><br><small>字段 · 可选</small> | 按命令名记录输入、输出文件选项名。未启用的一侧为空字符串。 |
| <a class="api-member" id="runnerframe-env" data-path="env" href="#runnerframe-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选</small> | 合并后的显式环境映射。省略时不额外注入变量。 |
| <a class="api-member" id="runnerframe-code" data-path="code" href="#runnerframe-code"><code>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 内联脚本的源码。按文件执行时传空字符串。 |
| <a class="api-member" id="runnerframe-timeout" data-path="timeout" href="#runnerframe-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 本次执行的超时秒数。运行器应在超时后结束本次任务。 |
| <a class="api-member" id="runnerframe-maxoutput" data-path="maxOutput" href="#runnerframe-maxoutput"><code>maxOutput</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 标准输出和标准错误合计允许返回的字节上限。 |
| <a class="api-member" id="runnerframe-commands" data-path="commands" href="#runnerframe-commands"><code>commands</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 脚本可使用的宿主命令名列表。具体处理函数留在宿主。 |
| <a class="api-member" id="runnerframe-trees" data-path="trees" href="#runnerframe-trees"><code>trees</code></a><br><code class="api-type">Record&lt;string, <a href="./runnerfiletree">RunnerFileTree</a>&gt;</code><br><small>字段 · 必填</small> | 以不带开头斜线的挂载名为键，值为该卷过滤后的完整暂存树。 |
| <a class="api-member" id="runnerframe-binds" data-path="binds" href="#runnerframe-binds"><code>binds</code></a><br><code class="api-type">Record&lt;string, string&gt;</code><br><small>字段 · 可选</small> | 仅本地 Linux 和 Docker 可用。键为不含斜杠的挂载名，值为受信目录的绝对路径。对应 trees 项为空，不参与回写。 |
| <a class="api-member" id="runnerframe-live" data-path="live" href="#runnerframe-live"><code>live</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 按需访问的服务卷名列表，不带开头斜线。通过 RunnerDispatch 请求宿主读取。 |
| <a class="api-member" id="runnerframe-writable" data-path="writable" href="#runnerframe-writable"><code>writable</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 本次允许回写的暂存卷名列表。每项修改仍须通过权限与版本校验。 |
| <a class="api-member" id="runnerframe-denywrite" data-path="denyWrite" href="#runnerframe-denywrite"><code>denyWrite</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 禁止修改的逻辑路径及其子树。包括读拒绝和显式写拒绝两部分。 |

## 定义与源码注释

```ts
/** A single Runner protocol for inline source and mounted scripts. */
export type RunnerFrame = {
  protocol: 7;
  limits?: ResourceLimits;
  workspaceCache?: string;
  collectOnFailure?: boolean;
  purgeCache?: boolean;
  kind: RuntimeKind;
  entry?: string;
  argv?: readonly string[];
  cwd?: string;
  stdin?: string;
  commandFiles?: Record<string, [string, string]>;
  /** Explicit guest overrides. Missing means no additional variables. */
  env?: Readonly<Record<string, string>>;
  code: string;
  timeout: number;
  maxOutput: number;
  commands: string[];
  trees: Record<string, RunnerFileTree>;
  /** Trusted local DirectoryVolume roots, keyed by mount name without the slash. */
  binds?: Record<string, string>;
  live: string[];
  writable: string[];
  denyWrite: string[];
};
```

<!-- /api -->
