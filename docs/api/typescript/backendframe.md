---
title: BackendFrame · TypeScript API
pageClass: api-reference api-detail
---

# BackendFrame {#backendframe}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议)

单次执行请求。`timeout` 以秒计，`maxOutput` 以字节计。`mounts` 使用不带斜线的挂载名，每条记录通过 `mode` 区分同步、直挂和实时访问。详见[请求帧](../../concepts/protocol#请求帧)。

<!-- api:BackendFrame -->

类型 · `import type { BackendFrame } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/contracts.mts#L225)

## 成员与类型

| [`BackendFrame`](#backendframe) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendframe-protocol" data-path="protocol" href="#backendframe-protocol"><code>protocol</code></a><br><code class="api-type">10</code><br><small>字段 · 必填</small> | SDK 与内置后端使用的协议版本，固定为 10。 |
| <a class="api-member" id="backendframe-limits" data-path="limits" href="#backendframe-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>字段 · 可选</small> | 当前沙箱的资源上限，由执行端实施。 |
| <a class="api-member" id="backendframe-workspacecache" data-path="workspaceCache" href="#backendframe-workspacecache"><code>workspaceCache</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 每次打开会话生成的独立缓存标识。指定时所有同步卷使用字节数和 SHA-256 摘要。 |
| <a class="api-member" id="backendframe-collectonfailure" data-path="collectOnFailure" href="#backendframe-collectonfailure"><code>collectOnFailure</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 收到完整非零退出结果时仍收集文件。输出超限与传输异常除外。 |
| <a class="api-member" id="backendframe-purgecache" data-path="purgeCache" href="#backendframe-purgecache"><code>purgeCache</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 仅清理该会话的增量缓存，不启动脚本。 |
| <a class="api-member" id="backendframe-kind" data-path="kind" href="#backendframe-kind"><code>kind</code></a><br><code class="api-type"><a href="./runtimekind">RuntimeKind</a></code><br><small>字段 · 必填</small> | 选择 bash、python、js 或 ts。按文件执行时必须与文件后缀匹配。 |
| <a class="api-member" id="backendframe-entry" data-path="entry" href="#backendframe-entry"><code>entry</code></a><br><code class="api-type">string</code><br><small>字段 · 按文件执行时必填</small> | 按文件执行时指定脚本的逻辑绝对路径，必须在授权的挂载中可读。内联执行时省略。 |
| <a class="api-member" id="backendframe-argv" data-path="argv" href="#backendframe-argv"><code>argv</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选</small> | 逐项传给脚本的参数。最多 256 项，每项不超过 8192 字节，合计最多 64 KiB。 |
| <a class="api-member" id="backendframe-cwd" data-path="cwd" href="#backendframe-cwd"><code>cwd</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 逻辑绝对路径。可传已授权的挂载目录，传 / 或省略时从视图根目录启动，无需创建工作卷。 |
| <a class="api-member" id="backendframe-stdin" data-path="stdin" href="#backendframe-stdin"><code>stdin</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 单独写入标准输入的 UTF-8 文本，最多 8 MiB。 |
| <a class="api-member" id="backendframe-duplex" data-path="duplex" href="#backendframe-duplex"><code>duplex</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 使用双向 pipe 回调交换原始标准输入与输出。 |
| <a class="api-member" id="backendframe-commandfiles" data-path="commandFiles" href="#backendframe-commandfiles"><code>commandFiles</code></a><br><code class="api-type">Record&lt;string, &#91;string, string&#93;&gt;</code><br><small>字段 · 可选</small> | 按命令名记录输入、输出文件选项名。未启用的一侧为空字符串。 |
| <a class="api-member" id="backendframe-env" data-path="env" href="#backendframe-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选</small> | 合并后的显式环境映射。省略时不额外注入变量。 |
| <a class="api-member" id="backendframe-code" data-path="code" href="#backendframe-code"><code>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 内联脚本的源码。按文件执行时传空字符串。 |
| <a class="api-member" id="backendframe-timeout" data-path="timeout" href="#backendframe-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 本次执行的超时秒数。执行模块应在超时后结束本次任务。 |
| <a class="api-member" id="backendframe-maxoutput" data-path="maxOutput" href="#backendframe-maxoutput"><code>maxOutput</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 标准输出字节上限。未设置 stderrBytes 时，标准错误也计入该上限。 |
| <a class="api-member" id="backendframe-commands" data-path="commands" href="#backendframe-commands"><code>commands</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 脚本可使用的宿主命令名列表。具体处理函数留在宿主。 |
| <a class="api-member" id="backendframe-mounts" data-path="mounts" href="#backendframe-mounts"><code>mounts</code></a><br><code class="api-type">Record&lt;string, { mode: "sync"; files: <a href="./backendfiletree">BackendFileTree</a>; writable: boolean; } &#124; { mode: "bind"; source: string; writable: boolean; } &#124; { mode: "fuse" &#124; "webdav" &#124; "projfs"; writable: boolean; }&gt;</code><br><small>字段 · 必填</small> | 每个挂载名对应一条记录，名称不带开头斜线。每次请求独立校验。 |
| <a class="api-member" id="backendframe-denywrite" data-path="denyWrite" href="#backendframe-denywrite"><code>denyWrite</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 禁止修改的逻辑路径及其子树。包括读拒绝和显式写拒绝两部分。 |
| <a class="api-member" id="backendframe-mounts-key-mode" data-path="mounts.&#91;key&#93;.mode" href="#backendframe-mounts-key-mode"><code>mounts.<wbr>&#91;key&#93;.<wbr>mode</code></a><br><code class="api-type">"sync" &#124; "bind" &#124; "fuse" &#124; "webdav" &#124; "projfs"</code><br><small>字段 · 必填 · 调用约定</small> | sync 使用暂存文件，bind 直挂受信本地目录，fuse、webdav 和 projfs 按需回调宿主。 |
| <a class="api-member" id="backendframe-mounts-key-writable" data-path="mounts.&#91;key&#93;.writable" href="#backendframe-mounts-key-writable"><code>mounts.<wbr>&#91;key&#93;.<wbr>writable</code></a><br><code class="api-type">boolean</code><br><small>字段 · 必填 · 调用约定</small> | 是否允许写入。同步卷回写还需通过路径和版本校验，webdav 与 projfs 必须为 false。 |
| <a class="api-member" id="backendframe-mounts-key-files" data-path="mounts.&#91;key&#93;.files" href="#backendframe-mounts-key-files"><code>mounts.<wbr>&#91;key&#93;.<wbr>files</code></a><br><code class="api-type"><a href="./backendfiletree">BackendFileTree</a></code><br><small>字段 · 可选 · 调用约定</small> | 仅 sync 必填。相对路径映射到 Base64 文件内容或代表目录的 null。增量模式的所有同步卷使用大小和摘要。 |
| <a class="api-member" id="backendframe-mounts-key-source" data-path="mounts.&#91;key&#93;.source" href="#backendframe-mounts-key-source"><code>mounts.<wbr>&#91;key&#93;.<wbr>source</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | 仅 bind 必填。受信宿主目录绝对路径，只允许本机 Linux 和 Docker，禁止远程转发。 |

## 定义与源码注释

```ts
/** A single worker protocol for inline source and mounted scripts. */
export type BackendFrame = {
  protocol: 10;
  limits?: ResourceLimits;
  workspaceCache?: string;
  collectOnFailure?: boolean;
  purgeCache?: boolean;
  kind: RuntimeKind;
  entry?: string;
  argv?: readonly string[];
  cwd?: string;
  stdin?: string;
  duplex?: boolean;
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
        files: BackendFileTree;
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
