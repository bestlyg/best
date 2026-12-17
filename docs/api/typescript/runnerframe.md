---
title: RunnerFrame · TypeScript API
pageClass: api-reference api-detail
---

# RunnerFrame {#runnerframe}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议)

单次执行请求。`timeout` 以秒计，`maxOutput` 以字节计。`mounts` 使用不带斜线的挂载名，每条记录通过 `mode` 区分同步、直挂和实时访问。详见[请求帧](../../concepts/protocol#请求帧)。

<!-- api:RunnerFrame -->

类型 · `import type { RunnerFrame } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L225)

## 成员与类型

| [`RunnerFrame`](#runnerframe) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runnerframe-protocol" data-path="protocol" href="#runnerframe-protocol"><code>protocol</code></a><br><code class="api-type">9</code><br><small>字段 · 必填</small> | SDK 和 Runner 使用的协议版本，固定为 9。 |
| <a class="api-member" id="runnerframe-workspacepath" data-path="workspacePath" href="#runnerframe-workspacepath"><code>workspacePath</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="runnerframe-temppath" data-path="tempPath" href="#runnerframe-temppath"><code>tempPath</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |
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
| <a class="api-member" id="runnerframe-mounts" data-path="mounts" href="#runnerframe-mounts"><code>mounts</code></a><br><code class="api-type">Record&lt;string, { mode: "sync"; files: <a href="./runnerfiletree">RunnerFileTree</a>; writable: boolean; } &#124; { mode: "bind"; source: string; writable: boolean; } &#124; { mode: "fuse" &#124; "webdav" &#124; "projfs"; writable: boolean; }&gt;</code><br><small>字段 · 必填</small> | 每个挂载名对应一条记录，名称不带开头斜线。每次请求独立校验。 |
| <a class="api-member" id="runnerframe-denywrite" data-path="denyWrite" href="#runnerframe-denywrite"><code>denyWrite</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 禁止修改的逻辑路径及其子树。包括读拒绝和显式写拒绝两部分。 |
| <a class="api-member" id="runnerframe-mounts-key-mode" data-path="mounts.&#91;key&#93;.mode" href="#runnerframe-mounts-key-mode"><code>mounts.<wbr>&#91;key&#93;.<wbr>mode</code></a><br><code class="api-type">"sync" &#124; "bind" &#124; "fuse" &#124; "webdav" &#124; "projfs"</code><br><small>字段 · 必填 · 调用约定</small> | sync 使用暂存文件，bind 直挂受信本地目录，fuse、webdav 和 projfs 按需回调宿主。 |
| <a class="api-member" id="runnerframe-mounts-key-writable" data-path="mounts.&#91;key&#93;.writable" href="#runnerframe-mounts-key-writable"><code>mounts.<wbr>&#91;key&#93;.<wbr>writable</code></a><br><code class="api-type">boolean</code><br><small>字段 · 必填 · 调用约定</small> | 是否允许写入。同步卷回写还需通过路径和版本校验，webdav 与 projfs 必须为 false。 |
| <a class="api-member" id="runnerframe-mounts-key-files" data-path="mounts.&#91;key&#93;.files" href="#runnerframe-mounts-key-files"><code>mounts.<wbr>&#91;key&#93;.<wbr>files</code></a><br><code class="api-type"><a href="./runnerfiletree">RunnerFileTree</a></code><br><small>字段 · 可选 · 调用约定</small> | 仅 sync 必填。相对路径映射到 Base64 文件内容或代表目录的 null。增量工作区使用大小和摘要。 |
| <a class="api-member" id="runnerframe-mounts-key-source" data-path="mounts.&#91;key&#93;.source" href="#runnerframe-mounts-key-source"><code>mounts.<wbr>&#91;key&#93;.<wbr>source</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | 仅 bind 必填。受信宿主目录绝对路径，只允许本机 Linux 和 Docker，禁止远程转发。 |

## 定义与源码注释

```ts
/** A single Runner protocol for inline source and mounted scripts. */
export type RunnerFrame = {
  protocol: 9;
  workspacePath?: string;
  tempPath?: string;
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
  /** One descriptor per mount name without the leading slash. Bind sources are local only. */
  mounts: Record<
    string,
    | {
        mode: "sync";
        files: RunnerFileTree;
        writable: boolean;
      }
    | {
        mode: "bind";
        source: string;
        writable: boolean;
      }
    | {
        mode: "fuse" | "webdav" | "projfs";
        writable: boolean;
      }
  >;
  denyWrite: string[];
};
```

<!-- /api -->
