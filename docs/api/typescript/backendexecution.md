---
title: BackendExecution · TypeScript API
pageClass: api-reference api-detail
---

# BackendExecution {#backendexecution}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议)

一次成功打开的句柄。`run` 接收帧、回调和取消信号。`close` 应在资源释放后完成。

<!-- api:BackendExecution -->

接口 · `import type { BackendExecution } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L196)

## 成员与类型

| [`BackendExecution`](#backendexecution) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-instanceid" data-path="instanceId" href="#backendexecution-instanceid"><code>instanceId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 可选</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |

## `run`

| [`BackendExecution`](#backendexecution) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-run" data-path="run" href="#backendexecution-run"><code>run()</code></a><br><code class="api-type">Promise&lt;<a href="./runnerreply.html">RunnerReply</a>&gt;</code><br><small>方法返回</small> | 执行一次脚本。必须在相关进程和回调完成清理后才结束，成功时返回 RunnerReply。 |
| <a class="api-member" id="backendexecution-run-frame" data-path="run.frame" href="#backendexecution-run-frame"><code>frame</code></a><br><code class="api-type"><a href="./runnerframe.html">RunnerFrame</a></code><br><small>参数 · 必填</small> | 本次语言、代码、资源预算和文件快照。 |
| <a class="api-member" id="backendexecution-run-dispatch" data-path="run.dispatch" href="#backendexecution-run-dispatch"><code>dispatch</code></a><br><code class="api-type"><a href="./runnerdispatch.html">RunnerDispatch</a></code><br><small>参数 · 必填</small> | 把需要宿主处理的命令和在线卷请求送回当前会话。 |
| <a class="api-member" id="backendexecution-run-signal" data-path="run.signal" href="#backendexecution-run-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 超时或用户取消时触发。实现方应停止本次工作并回收子进程。 |

## `close`

| [`BackendExecution`](#backendexecution) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-close" data-path="close" href="#backendexecution-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 释放此会话独占的句柄。云后端可能按配置把健康实例转为空闲状态。 |

## 定义与源码注释

```ts
/** One open handle. Observe cancellation and finish all owned work before resolving a run. */
export interface BackendExecution {
  readonly instanceId?: string;
  run(
    frame: RunnerFrame,
    dispatch: RunnerDispatch,
    signal: AbortSignal,
  ): Promise<RunnerReply>;
  close(): Promise<void>;
}
```

<!-- /api -->
