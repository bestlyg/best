---
title: SandboxRunOptions · TypeScript API
pageClass: api-reference api-detail
---

# SandboxRunOptions {#sandboxrunoptions}

[TypeScript API](../typescript) · [签名依赖](../typescript#签名依赖)

`bash`、`python`、`ts`、`js` 和 `run` 的选项。默认超时 30 秒，最大 3600 秒。默认输出上限 1 MiB，最大 32 MiB。取消信号来自调用方。`env` 只覆盖本次执行和本次命令回调。

<!-- api:SandboxRunOptions -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/session.mts#L57)

## 成员与类型

| [`SandboxRunOptions`](#sandboxrunoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxrunoptions-argv" data-path="argv" href="#sandboxrunoptions-argv"><code>argv</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选</small> | 逐项传给脚本的参数。最多 256 项，每项不超过 8192 字节，合计最多 64 KiB。 |
| <a class="api-member" id="sandboxrunoptions-cwd" data-path="cwd" href="#sandboxrunoptions-cwd"><code>cwd</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 逻辑绝对路径。可传已授权的挂载目录，传 / 或省略时从视图根目录启动，无需创建工作卷。 |
| <a class="api-member" id="sandboxrunoptions-stdin" data-path="stdin" href="#sandboxrunoptions-stdin"><code>stdin</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 单独写入标准输入的 UTF-8 文本，最多 8 MiB。 |
| <a class="api-member" id="sandboxrunoptions-env" data-path="env" href="#sandboxrunoptions-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |
| <a class="api-member" id="sandboxrunoptions-timeout" data-path="timeout" href="#sandboxrunoptions-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxrunoptions-maxoutputbytes" data-path="maxOutputBytes" href="#sandboxrunoptions-maxoutputbytes"><code>maxOutputBytes</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置执行模块超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxrunoptions-callid" data-path="callId" href="#sandboxrunoptions-callid"><code>callId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |
| <a class="api-member" id="sandboxrunoptions-signal" data-path="signal" href="#sandboxrunoptions-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>字段 · 可选</small> | 可选取消信号。请求取消后仍应等待原调用结束，再使用同一份文件。 |

## 定义与源码注释

```ts
type SandboxRunOptions = {
  argv?: readonly string[];
  cwd?: string;
  stdin?: string;
  /** Override session variables only for this call and its command callbacks. */
  env?: Readonly<Record<string, string>>;
  timeout?: number;
  maxOutputBytes?: number;
  callId?: string;
  signal?: AbortSignal;
};
```

<!-- /api -->
