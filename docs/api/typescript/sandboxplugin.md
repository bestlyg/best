---
title: SandboxPlugin · TypeScript API
pageClass: api-reference api-detail
---

# SandboxPlugin {#sandboxplugin}

[TypeScript API](../typescript) · [生命周期插件](../typescript#生命周期插件) · [Python 的 `SandboxPlugin`](../python/sandboxplugin)

插件只接收事件，不修改会话权限、输入或结果。注册到 `Sandbox.create` 的 `plugins` 列表时，每个插件至少要提供一个可调用的生命周期钩子。事件按注册顺序分发。详见[生命周期插件](../../plugins/plugin)。

<!-- api:SandboxPlugin -->

接口 · `import type { SandboxPlugin } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/plugins.mts#L88)

**方法索引**　[`onBeforeExecute`](#sandboxplugin-onbeforeexecute) · [`onSessionInvalidated`](#sandboxplugin-onsessioninvalidated) · [`onEvent`](#sandboxplugin-onevent) · [`onSessionOpen`](#sandboxplugin-onsessionopen) · [`onSessionClose`](#sandboxplugin-onsessionclose) · [`onInstanceOpen`](#sandboxplugin-oninstanceopen) · [`onExecutionStart`](#sandboxplugin-onexecutionstart) · [`onWorkspaceTransfer`](#sandboxplugin-onworkspacetransfer) · [`onExecutionEnd`](#sandboxplugin-onexecutionend)

## 成员与类型

| [`SandboxPlugin`](#sandboxplugin) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-name" data-path="name" href="#sandboxplugin-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 可选</small> | 可选的插件名称，供宿主识别。分发顺序只取决于配置顺序。 |

## `onBeforeExecute`

| [`SandboxPlugin`](#sandboxplugin) · `onBeforeExecute` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-onbeforeexecute" data-path="onBeforeExecute" href="#sandboxplugin-onbeforeexecute"><code>onBeforeExecute()</code></a><br><code class="api-type"><a href="./executionresources">ExecutionResources</a> &#124; Promise&lt;<a href="./executionresources">ExecutionResources</a>&gt;</code><br><small>方法返回 · 可选</small> | 执行队列内依次等待每个准备钩子。异常直接阻止本次运行。 |
| <a class="api-member" id="sandboxplugin-onbeforeexecute-scope" data-path="onBeforeExecute.scope" href="#sandboxplugin-onbeforeexecute-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 含当前合并环境变量的只读会话上下文。 |
| <a class="api-member" id="sandboxplugin-onbeforeexecute-signal" data-path="onBeforeExecute.signal" href="#sandboxplugin-onbeforeexecute-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 执行取消或超过时限时触发。 |

## `onSessionInvalidated`

| [`SandboxPlugin`](#sandboxplugin) · `onSessionInvalidated` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-onsessioninvalidated" data-path="onSessionInvalidated" href="#sandboxplugin-onsessioninvalidated"><code>onSessionInvalidated()</code></a><br><code class="api-type">void</code><br><small>方法返回 · 可选</small> | 会话失效时立即通知宿主断开旧连接。 |
| <a class="api-member" id="sandboxplugin-onsessioninvalidated-event" data-path="onSessionInvalidated.event" href="#sandboxplugin-onsessioninvalidated-event"><code>event</code></a><br><code class="api-type"><a href="./sessioninvalidatedevent">SessionInvalidatedEvent</a></code><br><small>参数 · 必填</small> | 只读事件。会话失效时立即通知宿主断开旧连接。 |

## `onEvent`

| [`SandboxPlugin`](#sandboxplugin) · `onEvent` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-onevent" data-path="onEvent" href="#sandboxplugin-onevent"><code>onEvent()</code></a><br><code class="api-type">void</code><br><small>方法返回 · 可选</small> | 接收全部事件。与专用钩子同时存在时先调用本钩子。 |
| <a class="api-member" id="sandboxplugin-onevent-event" data-path="onEvent.event" href="#sandboxplugin-onevent-event"><code>event</code></a><br><code class="api-type"><a href="./sandboxevent">SandboxEvent</a></code><br><small>参数 · 必填</small> | 只读事件。接收全部事件。与专用钩子同时存在时先调用本钩子。 |

## `onSessionOpen`

| [`SandboxPlugin`](#sandboxplugin) · `onSessionOpen` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-onsessionopen" data-path="onSessionOpen" href="#sandboxplugin-onsessionopen"><code>onSessionOpen()</code></a><br><code class="api-type">void</code><br><small>方法返回 · 可选</small> | 会话已登记。此时可能还没有分配计算资源。 |
| <a class="api-member" id="sandboxplugin-onsessionopen-event" data-path="onSessionOpen.event" href="#sandboxplugin-onsessionopen-event"><code>event</code></a><br><code class="api-type"><a href="./sessionopenevent">SessionOpenEvent</a></code><br><small>参数 · 必填</small> | 只读事件。会话已登记。此时可能还没有分配计算资源。 |

## `onSessionClose`

| [`SandboxPlugin`](#sandboxplugin) · `onSessionClose` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-onsessionclose" data-path="onSessionClose" href="#sandboxplugin-onsessionclose"><code>onSessionClose()</code></a><br><code class="api-type">void</code><br><small>方法返回 · 可选</small> | 会话已从活动列表移除，包括预启动失败后的清理。 |
| <a class="api-member" id="sandboxplugin-onsessionclose-event" data-path="onSessionClose.event" href="#sandboxplugin-onsessionclose-event"><code>event</code></a><br><code class="api-type"><a href="./sessioncloseevent">SessionCloseEvent</a></code><br><small>参数 · 必填</small> | 只读事件。会话已从活动列表移除，包括预启动失败后的清理。 |

## `onInstanceOpen`

| [`SandboxPlugin`](#sandboxplugin) · `onInstanceOpen` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-oninstanceopen" data-path="onInstanceOpen" href="#sandboxplugin-oninstanceopen"><code>onInstanceOpen()</code></a><br><code class="api-type">void</code><br><small>方法返回 · 可选</small> | 首次打开后端执行句柄时调用。复用同一句柄不会再次触发。 |
| <a class="api-member" id="sandboxplugin-oninstanceopen-event" data-path="onInstanceOpen.event" href="#sandboxplugin-oninstanceopen-event"><code>event</code></a><br><code class="api-type"><a href="./instanceopenevent">InstanceOpenEvent</a></code><br><small>参数 · 必填</small> | 只读事件。首次打开后端执行句柄时调用。复用同一句柄不会再次触发。 |

## `onExecutionStart`

| [`SandboxPlugin`](#sandboxplugin) · `onExecutionStart` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-onexecutionstart" data-path="onExecutionStart" href="#sandboxplugin-onexecutionstart"><code>onExecutionStart()</code></a><br><code class="api-type">void</code><br><small>方法返回 · 可选</small> | 一次脚本请求进入队列。此时脚本可能还未运行。 |
| <a class="api-member" id="sandboxplugin-onexecutionstart-event" data-path="onExecutionStart.event" href="#sandboxplugin-onexecutionstart-event"><code>event</code></a><br><code class="api-type"><a href="./executionstartevent">ExecutionStartEvent</a></code><br><small>参数 · 必填</small> | 只读事件。一次脚本请求进入队列。此时脚本可能还未运行。 |

## `onWorkspaceTransfer`

| [`SandboxPlugin`](#sandboxplugin) · `onWorkspaceTransfer` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-onworkspacetransfer" data-path="onWorkspaceTransfer" href="#sandboxplugin-onworkspacetransfer"><code>onWorkspaceTransfer()</code></a><br><code class="api-type">void</code><br><small>方法返回 · 可选</small> | 增量工作区收到执行终态后报告文件字节数，不包含协议封装。 |
| <a class="api-member" id="sandboxplugin-onworkspacetransfer-event" data-path="onWorkspaceTransfer.event" href="#sandboxplugin-onworkspacetransfer-event"><code>event</code></a><br><code class="api-type"><a href="./workspacetransferevent">WorkspaceTransferEvent</a></code><br><small>参数 · 必填</small> | 只读事件。增量工作区收到执行终态后报告文件字节数，不包含协议封装。 |

## `onExecutionEnd`

| [`SandboxPlugin`](#sandboxplugin) · `onExecutionEnd` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-onexecutionend" data-path="onExecutionEnd" href="#sandboxplugin-onexecutionend"><code>onExecutionEnd()</code></a><br><code class="api-type">void</code><br><small>方法返回 · 可选</small> | 一次执行结束，包含成功、失败、超时和取消。 |
| <a class="api-member" id="sandboxplugin-onexecutionend-event" data-path="onExecutionEnd.event" href="#sandboxplugin-onexecutionend-event"><code>event</code></a><br><code class="api-type"><a href="./executionendevent">ExecutionEndEvent</a></code><br><small>参数 · 必填</small> | 只读事件。一次执行结束，包含成功、失败、超时和取消。 |

## 定义与源码注释

```ts
/** Await preparation before each call. Lifecycle notifications are synchronous and isolated. */
export interface SandboxPlugin {
  readonly name?: string;
  onBeforeExecute?(
    scope: SessionScope,
    signal: AbortSignal,
  ): ExecutionResources | Promise<ExecutionResources>;
  onSessionInvalidated?(event: SessionInvalidatedEvent): void;
  onEvent?(event: SandboxEvent): void;
  onSessionOpen?(event: SessionOpenEvent): void;
  onSessionClose?(event: SessionCloseEvent): void;
  onInstanceOpen?(event: InstanceOpenEvent): void;
  onExecutionStart?(event: ExecutionStartEvent): void;
  onWorkspaceTransfer?(event: WorkspaceTransferEvent): void;
  onExecutionEnd?(event: ExecutionEndEvent): void;
}
```

<!-- /api -->
