---
title: BackendExecution · TypeScript API
pageClass: api-reference api-detail
---

# BackendExecution {#backendexecution}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议) · [Python 的 `BackendExecution`](../python/backendexecution)

继承此抽象类并实现 `run`，或用 `BackendExecution.create` 绑定函数。在 `close` 释放分配给本会话的资源。取消时须等待底层任务停止。见[实现自己的后端](../../backend/custom)。

<!-- api:BackendExecution -->

类 · `import { BackendExecution } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/contracts.mts#L265)

**方法索引**　[`constructor`](#backendexecution-constructor) · [`run`](#backendexecution-run) · [`close`](#backendexecution-close) · [`create`](#backendexecution-create)

## 成员与类型

| [`BackendExecution`](#backendexecution) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-instanceid" data-path="instanceId" href="#backendexecution-instanceid"><code>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>只读 · 属性 · 可选</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |

## `constructor`

| [`BackendExecution`](#backendexecution) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-constructor" data-path="constructor" href="#backendexecution-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>构造</small> | 在句柄子类中设置可选的实例标识。 |
| <a class="api-member" id="backendexecution-constructor-instanceid" data-path="constructor.instanceId" href="#backendexecution-constructor-instanceid"><code>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 可选</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |

## `run`

| [`BackendExecution`](#backendexecution) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-run" data-path="run" href="#backendexecution-run"><code>run()</code></a><br><code class="api-type">Promise&lt;<a href="./backendreply">BackendReply</a>&gt;</code><br><small>方法返回</small> | 运行一次脚本，返回完整的执行结果。取消时等待底层工作停止。 |
| <a class="api-member" id="backendexecution-run-frame" data-path="run.frame" href="#backendexecution-run-frame"><code>frame</code></a><br><code class="api-type"><a href="./backendframe">BackendFrame</a></code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="backendexecution-run-dispatch" data-path="run.dispatch" href="#backendexecution-run-dispatch"><code>dispatch</code></a><br><code class="api-type"><a href="./backenddispatch">BackendDispatch</a></code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |
| <a class="api-member" id="backendexecution-run-signal" data-path="run.signal" href="#backendexecution-run-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 收到取消信号后应终止当前调用并等待清理完成。 |

## `close`

| [`BackendExecution`](#backendexecution) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-close" data-path="close" href="#backendexecution-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 释放此会话独占的资源。没有保留资源的实现可以沿用默认空操作。 |

## `create`

| [`BackendExecution`](#backendexecution) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-create" data-path="create" href="#backendexecution-create"><code>create()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>静态 · 方法返回</small> | 用异步函数创建会话句柄。重复关闭只触发一次释放，关闭后不可再运行。 |
| <a class="api-member" id="backendexecution-create-options" data-path="create.options" href="#backendexecution-create-options"><code>options</code></a><br><code class="api-type">{ instanceId?: string; run: <a href="./backendexecution">BackendExecution</a>&#91;"run"&#93;; close?: <a href="./backendexecution">BackendExecution</a>&#91;"close"&#93;; }</code><br><small>参数 · 必填</small> | 会话实例标识、运行函数和可选的清理函数。 |
| <a class="api-member" id="backendexecution-create-options-instanceid" data-path="create.options.instanceId" href="#backendexecution-create-options-instanceid"><code>options.<wbr>instanceId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="backendexecution-create-options-run" data-path="create.options.run" href="#backendexecution-create-options-run"><code>options.<wbr>run</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a>&#91;"run"&#93;</code><br><small>字段 · 必填</small> | 接收执行帧、回调和取消信号的异步执行函数。 |
| <a class="api-member" id="backendexecution-create-options-close" data-path="create.options.close" href="#backendexecution-create-options-close"><code>options.<wbr>close</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a>&#91;"close"&#93;</code><br><small>字段 · 可选</small> | 异步释放此会话资源的函数。 |

## 定义与源码注释

```ts
/** Execution handle for one session. Override run and release owned resources in close. */
export declare abstract class BackendExecution {
  readonly instanceId?: string | undefined;
  constructor(instanceId?: string | undefined);
  abstract run(
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<BackendReply>;
  /** Stateless handles need no cleanup. */
  close(): Promise<void>;
  /** Bind an execution callback and optional release function to one session. */
  static create(options: {
    instanceId?: string;
    run: BackendExecution["run"];
    close?: BackendExecution["close"];
  }): BackendExecution;
}
```

<!-- /api -->
