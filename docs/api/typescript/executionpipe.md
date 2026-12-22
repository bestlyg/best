---
title: backend.ExecutionPipe · TypeScript API
pageClass: api-reference api-detail
---

# backend.ExecutionPipe {#executionpipe}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `ExecutionPipe`](../python/executionpipe)

[逐行 JSON](../../concepts/protocol) 通道，继承 [BackendExecution](./backendexecution)。仅传入宿主选定的受信任程序和参数。默认每次运行创建新进程，持久模式只适用于支持连续请求的程序。并发调用会被拒绝，失败后不会重放请求。

<!-- api:backend.ExecutionPipe -->

类 · `import { ExecutionPipe } from "best-sandbox/backend"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/transport.mts#L63)

**方法索引**　[`constructor`](#executionpipe-constructor) · [`create`](#executionpipe-create) · [`close`](#executionpipe-close) · [`run`](#executionpipe-run)

## 成员与类型

| [`backend.ExecutionPipe`](#executionpipe) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionpipe-instanceid" data-path="instanceId" href="#executionpipe-instanceid"><code>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>只读 · 属性 · 可选 · 来自 [BackendExecution](./backendexecution)</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |

## `constructor`

| [`backend.ExecutionPipe`](#executionpipe) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionpipe-constructor" data-path="constructor" href="#executionpipe-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./executionpipe">ExecutionPipe</a></code><br><small>构造</small> | 指定可信的协议程序。首次运行时启动，关闭后释放子进程。 |
| <a class="api-member" id="executionpipe-constructor-argv" data-path="constructor.argv" href="#executionpipe-constructor-argv"><code>argv</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填</small> | 由宿主选定的受信程序及独立参数。程序必须实现逐行 JSON 协议，脚本通过标准输入传递。 |
| <a class="api-member" id="executionpipe-constructor-options" data-path="constructor.options" href="#executionpipe-constructor-options"><code>options</code></a><br><code class="api-type">{ persistent?: boolean; stopOnEof?: boolean; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 是否保留进程以及如何通知进程退出。 |
| <a class="api-member" id="executionpipe-constructor-options-persistent" data-path="constructor.options.persistent" href="#executionpipe-constructor-options-persistent"><code>options.<wbr>persistent</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 是否允许在本会话内连续复用同一进程。默认每次调用新建进程。 |
| <a class="api-member" id="executionpipe-constructor-options-stoponeof" data-path="constructor.options.stopOnEof" href="#executionpipe-constructor-options-stoponeof"><code>options.<wbr>stopOnEof</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 关闭时先结束标准输入，让支持 EOF 的传输自行退出。超时仍会强制结束。 |

## `create`

| [`backend.ExecutionPipe`](#executionpipe) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionpipe-create" data-path="create" href="#executionpipe-create"><code>create()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>静态 · 方法返回 · 来自 [BackendExecution](./backendexecution)</small> | 用异步函数创建会话句柄。重复关闭只触发一次释放，关闭后不可再运行。 |
| <a class="api-member" id="executionpipe-create-options" data-path="create.options" href="#executionpipe-create-options"><code>options</code></a><br><code class="api-type">{ instanceId?: string; run: <a href="./backendexecution">BackendExecution</a>&#91;"run"&#93;; close?: <a href="./backendexecution">BackendExecution</a>&#91;"close"&#93;; }</code><br><small>参数 · 必填 · 来自 [BackendExecution](./backendexecution)</small> | 会话实例标识、运行函数和可选的清理函数。 |
| <a class="api-member" id="executionpipe-create-options-instanceid" data-path="create.options.instanceId" href="#executionpipe-create-options-instanceid"><code>options.<wbr>instanceId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [BackendExecution](./backendexecution)</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="executionpipe-create-options-run" data-path="create.options.run" href="#executionpipe-create-options-run"><code>options.<wbr>run</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a>&#91;"run"&#93;</code><br><small>字段 · 必填 · 来自 [BackendExecution](./backendexecution)</small> | 接收执行帧、回调和取消信号的异步执行函数。 |
| <a class="api-member" id="executionpipe-create-options-close" data-path="create.options.close" href="#executionpipe-create-options-close"><code>options.<wbr>close</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a>&#91;"close"&#93;</code><br><small>字段 · 可选 · 来自 [BackendExecution](./backendexecution)</small> | 异步释放此会话资源的函数。 |

## `close`

| [`backend.ExecutionPipe`](#executionpipe) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionpipe-close" data-path="close" href="#executionpipe-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 停止进程并等待退出。持久进程异常退出时报告回收失败。 |

## `run`

| [`backend.ExecutionPipe`](#executionpipe) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionpipe-run" data-path="run" href="#executionpipe-run"><code>run()</code></a><br><code class="api-type">Promise&lt;<a href="./backendreply">BackendReply</a>&gt;</code><br><small>方法返回</small> | 发送一个请求并处理回调，等待完整结果。同一管道拒绝并发调用。 |
| <a class="api-member" id="executionpipe-run-t" data-path="run.T" href="#executionpipe-run-t"><code>T</code></a><br><code class="api-type"><a href="./backendframe">BackendFrame</a></code><br><small>泛型约束</small> | 在通用请求字段上可加入受信任的后端专用参数。 |
| <a class="api-member" id="executionpipe-run-frame" data-path="run.frame" href="#executionpipe-run-frame"><code>frame</code></a><br><code class="api-type">T</code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="executionpipe-run-dispatch" data-path="run.dispatch" href="#executionpipe-run-dispatch"><code>dispatch</code></a><br><code class="api-type"><a href="./backenddispatch">BackendDispatch</a></code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |
| <a class="api-member" id="executionpipe-run-signal" data-path="run.signal" href="#executionpipe-run-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 收到取消信号后应终止当前调用并等待清理完成。 |

## 定义与源码注释

```ts
/** A single serialized execution channel. Broken requests are never replayed. */
export declare class ExecutionPipe extends BackendExecution {
  constructor(
    argv: readonly string[],
    options?: {
      persistent?: boolean;
      stopOnEof?: boolean;
    },
  );
  close(): Promise<void>;
  run<T extends BackendFrame>(
    frame: T,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<BackendReply>;
}
```

<!-- /api -->
