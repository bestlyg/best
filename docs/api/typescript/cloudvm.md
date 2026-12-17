---
title: CloudVM · TypeScript API
pageClass: api-reference api-detail
---

# CloudVM {#cloudvm}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端)

云端适配器依赖的最小实例接口。`setTimeout` 接收毫秒，`commands.run` 启动支持输入流和输出回调的后台任务，并返回等待与终止方法。自定义提供方还需支持[准备 Runner](../../concepts/protocol#guest-setup) 的固定 Shell 命令、Base64 分块输入和短文本状态输出。

<!-- api:CloudVM -->

类型 · `import type { CloudVM } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L553)

## 成员与类型

| [`CloudVM`](#cloudvm) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cloudvm-sandboxid" data-path="sandboxId" href="#cloudvm-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 云平台返回的实例编号，通常用作 BackendExecution 的 instanceId。 |
| <a class="api-member" id="cloudvm-commands" data-path="commands" href="#cloudvm-commands"><code>commands</code></a><br><code class="api-type">object</code><br><small>字段 · 必填</small> | 云平台的远程命令接口。用于检查环境、按需安装 Runner 和执行脚本。 |
| <a class="api-member" id="cloudvm-commands-run" data-path="commands.run" href="#cloudvm-commands-run"><code>commands.<wbr>run</code></a><br><code class="api-type">(cmd, opts) =&gt; Promise&lt;object&gt;</code><br><small>字段 · 必填</small> | 异步在来宾中启动准备命令或 Runner，返回可写入、等待与终止的进程句柄。 |
| <a class="api-member" id="cloudvm-commands-run-cmd" data-path="commands.run.cmd" href="#cloudvm-commands-run-cmd"><code>commands.<wbr>run.<wbr>cmd</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | SDK 生成的准备或启动命令。脚本代码随后通过标准输入传递。 |
| <a class="api-member" id="cloudvm-commands-run-opts" data-path="commands.run.opts" href="#cloudvm-commands-run-opts"><code>commands.<wbr>run.<wbr>opts</code></a><br><code class="api-type">object</code><br><small>参数 · 必填</small> | 交互式运行命令需要的后台执行、流处理、用户和超时选项。 |
| <a class="api-member" id="cloudvm-commands-run-opts-background" data-path="commands.run.opts.background" href="#cloudvm-commands-run-opts-background"><code>commands.<wbr>run.<wbr>opts.<wbr>background</code></a><br><code class="api-type">true</code><br><small>字段 · 必填</small> | 固定为 true，启动后立即获得进程句柄。 |
| <a class="api-member" id="cloudvm-commands-run-opts-stdin" data-path="commands.run.opts.stdin" href="#cloudvm-commands-run-opts-stdin"><code>commands.<wbr>run.<wbr>opts.<wbr>stdin</code></a><br><code class="api-type">true</code><br><small>字段 · 必填</small> | 固定为 true，允许发送安装数据、执行帧和回调结果。 |
| <a class="api-member" id="cloudvm-commands-run-opts-retainoutput" data-path="commands.run.opts.retainOutput" href="#cloudvm-commands-run-opts-retainoutput"><code>commands.<wbr>run.<wbr>opts.<wbr>retainOutput</code></a><br><code class="api-type">false</code><br><small>字段 · 必填</small> | 固定为 false，输出由回调消费。 |
| <a class="api-member" id="cloudvm-commands-run-opts-user" data-path="commands.run.opts.user" href="#cloudvm-commands-run-opts-user"><code>commands.<wbr>run.<wbr>opts.<wbr>user</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 运行该命令的来宾用户，内置实现传 root。 |
| <a class="api-member" id="cloudvm-commands-run-opts-timeoutms" data-path="commands.run.opts.timeoutMs" href="#cloudvm-commands-run-opts-timeoutms"><code>commands.<wbr>run.<wbr>opts.<wbr>timeoutMs</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 命令超时毫秒数。准备命令使用 120 秒，执行请求包含脚本、传输和清理时间。 |
| <a class="api-member" id="cloudvm-commands-run-opts-onstdout" data-path="commands.run.opts.onStdout" href="#cloudvm-commands-run-opts-onstdout"><code>commands.<wbr>run.<wbr>opts.<wbr>onStdout</code></a><br><code class="api-type">(s: string) =&gt; Promise&lt;void&gt;</code><br><small>字段 · 必填</small> | 准备时接收短状态文本。执行时按行组装 JSON 消息，并按需响应宿主请求。 |
| <a class="api-member" id="cloudvm-commands-run-opts-onstdout-s" data-path="commands.run.opts.onStdout.s" href="#cloudvm-commands-run-opts-onstdout-s"><code>commands.<wbr>run.<wbr>opts.<wbr>onStdout.<wbr>s</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 本次标准输出片段。一个片段可能有多条消息，也可能只有半条。 |
| <a class="api-member" id="cloudvm-commands-run-opts-onstdout-return" data-path="commands.run.opts.onStdout.return" href="#cloudvm-commands-run-opts-onstdout-return"><code>commands.<wbr>run.<wbr>opts.<wbr>onStdout.<wbr>return</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>返回</small> | 处理完片段后完成，返回值不参与协议。 |
| <a class="api-member" id="cloudvm-commands-run-return" data-path="commands.run.return" href="#cloudvm-commands-run-return"><code>commands.<wbr>run.<wbr>return</code></a><br><code class="api-type">Promise&lt;{ sendStdin(data: string): Promise&lt;void&gt;; wait(): Promise&lt;unknown&gt;; kill(): Promise&lt;boolean&gt;; }&gt;</code><br><small>返回</small> | 本次远程命令的句柄。其生命周期短于云实例本身。 |
| <a class="api-member" id="cloudvm-commands-run-return-sendstdin" data-path="commands.run.return.sendStdin" href="#cloudvm-commands-run-return-sendstdin"><code>commands.<wbr>run.<wbr>return.<wbr>sendStdin()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 把安装数据或协议数据写入远程进程的标准输入并等待写入完成。 |
| <a class="api-member" id="cloudvm-commands-run-return-sendstdin-data" data-path="commands.run.return.sendStdin.data" href="#cloudvm-commands-run-return-sendstdin-data"><code>commands.<wbr>run.<wbr>return.<wbr>sendStdin.<wbr>data</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 上传时为不超过 64 KiB 的 Base64 片段，脚本执行时为带换行符的 JSON 帧。 |
| <a class="api-member" id="cloudvm-commands-run-return-wait" data-path="commands.run.return.wait" href="#cloudvm-commands-run-return-wait"><code>commands.<wbr>run.<wbr>return.<wbr>wait()</code></a><br><code class="api-type">Promise&lt;unknown&gt;</code><br><small>方法返回</small> | 等待远程命令结束。最终执行结果来自标准输出的协议帧。 |
| <a class="api-member" id="cloudvm-commands-run-return-kill" data-path="commands.run.return.kill" href="#cloudvm-commands-run-return-kill"><code>commands.<wbr>run.<wbr>return.<wbr>kill()</code></a><br><code class="api-type">Promise&lt;boolean&gt;</code><br><small>方法返回</small> | 请求停止这条命令，布尔值由云平台返回。回收整台实例需调用外层 kill。 |

## `setTimeout`

| [`CloudVM`](#cloudvm) · `setTimeout` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cloudvm-settimeout" data-path="setTimeout" href="#cloudvm-settimeout"><code>setTimeout()</code></a><br><code class="api-type">Promise&lt;unknown&gt;</code><br><small>方法返回</small> | 续设云实例的存活时间。完成后无需使用返回值。 |
| <a class="api-member" id="cloudvm-settimeout-ms" data-path="setTimeout.ms" href="#cloudvm-settimeout-ms"><code>ms</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 新的存活时间，单位为毫秒。与脚本超时的秒数区分。 |

## `kill`

| [`CloudVM`](#cloudvm) · `kill` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cloudvm-kill" data-path="kill" href="#cloudvm-kill"><code>kill()</code></a><br><code class="api-type">Promise&lt;unknown&gt;</code><br><small>方法返回</small> | 销毁整台云实例，完成表示已向云平台执行回收。 |

## 定义与源码注释

```ts
export type CloudVM = {
  sandboxId: string;
  setTimeout(ms: number): Promise<unknown>;
  kill(): Promise<unknown>;
  commands: {
    run: (
      cmd: string,
      opts: {
        background: true;
        stdin: true;
        retainOutput: false;
        user: string;
        timeoutMs: number;
        onStdout: (s: string) => Promise<void>;
      },
    ) => Promise<{
      sendStdin(data: string): Promise<void>;
      wait(): Promise<unknown>;
      kill(): Promise<boolean>;
    }>;
  };
};
```

<!-- /api -->
