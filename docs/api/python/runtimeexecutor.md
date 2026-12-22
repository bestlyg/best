---
title: RuntimeExecutor · Python API
pageClass: api-reference api-detail
---

# RuntimeExecutor {#runtimeexecutor}

[Python API](../python) · [入口与会话](../python#入口与会话) · [TypeScript 的 `RuntimeExecutor`](../typescript/runtimeexecutor)

`RuntimeExecutor` 是描述回调签名的 `Protocol`。用 [session.bind_runtime](./sandboxsession#sandboxsession-bind-runtime) 取得异步执行函数。宿主绑定语言和资源上限，应用的 `bash(command)` 工具把 `command` 传给它，并把 [SandboxResult](./sandboxresult) 转回工具原有的格式。会话关闭后调用会报错。详见[已有工具接入](../../harness)。

<!-- api:RuntimeExecutor -->

类 · `from best_sandbox import RuntimeExecutor` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/models.py#L266)

## `__call__`

| [`RuntimeExecutor`](#runtimeexecutor) · `__call__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runtimeexecutor-call" data-path="__call__" href="#runtimeexecutor-call"><code>&#95;&#95;call&#95;&#95;()</code></a><br><code class="api-type"><a href="./sandboxresult">SandboxResult</a></code><br><small>async · 方法返回</small> | 异步调用绑定的运行时，返回完整执行结果。工具自行处理非零退出码。 |
| <a class="api-member" id="runtimeexecutor-call-code" data-path="__call__.code" href="#runtimeexecutor-call-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 应用从原工具参数中提取的非空脚本文本，例如 bash 的 command。 |
| <a class="api-member" id="runtimeexecutor-call-call-id" data-path="__call__.call_id" href="#runtimeexecutor-call-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 宿主提供的调用编号，在同一个会话中必须唯一。省略时由 SDK 生成。 |
| <a class="api-member" id="runtimeexecutor-call-cancel-event" data-path="__call__.cancel_event" href="#runtimeexecutor-call-cancel-event"><code>cancel_event</code></a><br><code class="api-type">asyncio.Event &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 事件置位时取消排队或执行中的任务。预先置位时不会入队，调用方收到 CancelledError。 |

## 定义与源码注释

```python
class RuntimeExecutor(Protocol):
    """A session-bound callable for an application-owned handler. The host fixes the runtime and limits."""
    async def __call__(
        self,
        code: str,
        *,
        call_id: str | None = None,
        cancel_event: asyncio.Event | None = None,
    ) -> SandboxResult: ...
```

<!-- /api -->
