---
title: SandboxPlugin · Python API
pageClass: api-reference api-detail
---

# SandboxPlugin {#sandboxplugin}

[Python API](../python) · [生命周期插件](../python#生命周期插件) · [TypeScript 的 `SandboxPlugin`](../typescript/sandboxplugin)

插件只接收事件，不修改会话权限、输入或结果。注册到 `Sandbox.create` 的 `plugins` 列表时，每个插件至少要提供一个可调用的生命周期钩子。事件按注册顺序分发。详见[生命周期插件](../../plugins/plugin)。构造时使用关键字参数，例如 `SandboxPlugin(on_execution_end=count)`。

<!-- api:SandboxPlugin -->

类 · `from best_sandbox import SandboxPlugin` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/plugins.py#L130)

## 成员与类型

| [`SandboxPlugin`](#sandboxplugin) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxplugin-name" data-path="name" href="#sandboxplugin-name"><code>name</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 可选的插件名称，供宿主识别。分发顺序只取决于配置顺序。 |
| <a class="api-member" id="sandboxplugin-on-before-execute" data-path="on_before_execute" href="#sandboxplugin-on-before-execute"><code>on_before_execute</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./sessionscope">SessionScope</a>&#93;, Awaitable&#91;<a href="./executionresources">ExecutionResources</a>&#93; &#124; <a href="./executionresources">ExecutionResources</a>&#93; &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 执行队列内依次等待每个准备钩子。异常直接阻止本次运行。 |
| <a class="api-member" id="sandboxplugin-on-session-invalidated" data-path="on_session_invalidated" href="#sandboxplugin-on-session-invalidated"><code>on_session_invalidated</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./sessioninvalidatedevent">SessionInvalidatedEvent</a>&#93;, None&#93; &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 会话失效时立即通知宿主断开旧连接。 |
| <a class="api-member" id="sandboxplugin-on-event" data-path="on_event" href="#sandboxplugin-on-event"><code>on_event</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./sandboxevent">SandboxEvent</a>&#93;, None&#93; &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 接收全部事件。与专用钩子同时存在时先调用本钩子。 |
| <a class="api-member" id="sandboxplugin-on-session-open" data-path="on_session_open" href="#sandboxplugin-on-session-open"><code>on_session_open</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./sessionopenevent">SessionOpenEvent</a>&#93;, None&#93; &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 会话已登记。此时可能还没有分配计算资源。 |
| <a class="api-member" id="sandboxplugin-on-session-close" data-path="on_session_close" href="#sandboxplugin-on-session-close"><code>on_session_close</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./sessioncloseevent">SessionCloseEvent</a>&#93;, None&#93; &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 会话已从活动列表移除，包括预启动失败后的清理。 |
| <a class="api-member" id="sandboxplugin-on-instance-open" data-path="on_instance_open" href="#sandboxplugin-on-instance-open"><code>on_instance_open</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./instanceopenevent">InstanceOpenEvent</a>&#93;, None&#93; &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 首次打开后端执行句柄时调用。复用同一句柄不会再次触发。 |
| <a class="api-member" id="sandboxplugin-on-execution-start" data-path="on_execution_start" href="#sandboxplugin-on-execution-start"><code>on_execution_start</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./executionstartevent">ExecutionStartEvent</a>&#93;, None&#93; &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 一次脚本请求进入队列。此时脚本可能还未运行。 |
| <a class="api-member" id="sandboxplugin-on-workspace-transfer" data-path="on_workspace_transfer" href="#sandboxplugin-on-workspace-transfer"><code>on_workspace_transfer</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./workspacetransferevent">WorkspaceTransferEvent</a>&#93;, None&#93; &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 增量工作区收到执行终态后报告文件字节数，不包含协议封装。 |
| <a class="api-member" id="sandboxplugin-on-instance-pool" data-path="on_instance_pool" href="#sandboxplugin-on-instance-pool"><code>on_instance_pool</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./instancepoolevent">InstancePoolEvent</a>&#93;, None&#93; &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 在管理器进程报告分配、租用、续期、释放与回收。 |
| <a class="api-member" id="sandboxplugin-on-execution-end" data-path="on_execution_end" href="#sandboxplugin-on-execution-end"><code>on_execution_end</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./executionendevent">ExecutionEndEvent</a>&#93;, None&#93; &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 一次执行结束，包含成功、失败、超时和取消。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class SandboxPlugin:
    """Await preparation before each call. Lifecycle notifications are synchronous and isolated."""
    name: str | None = None
    on_before_execute: Callable[[SessionScope], Awaitable[ExecutionResources] | ExecutionResources] | None = None
    on_session_invalidated: Callable[[SessionInvalidatedEvent], None] | None = None
    on_event: Callable[[SandboxEvent], None] | None = None
    on_session_open: Callable[[SessionOpenEvent], None] | None = None
    on_session_close: Callable[[SessionCloseEvent], None] | None = None
    on_instance_open: Callable[[InstanceOpenEvent], None] | None = None
    on_execution_start: Callable[[ExecutionStartEvent], None] | None = None
    on_workspace_transfer: Callable[[WorkspaceTransferEvent], None] | None = None
    on_instance_pool: Callable[[InstancePoolEvent], None] | None = None
    on_execution_end: Callable[[ExecutionEndEvent], None] | None = None
```

<!-- /api -->
