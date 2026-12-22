---
title: backends.ExecutionPipe · Python API
pageClass: api-reference api-detail
---

# backends.ExecutionPipe {#executionpipe}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `ExecutionPipe`](../typescript/executionpipe)

[逐行 JSON](../../concepts/protocol) 通道，继承 [BackendExecution](./backendexecution)。仅传入宿主选定的受信任程序和参数。默认每次运行创建新进程，持久模式只适用于支持连续请求的程序。并发调用会被拒绝，失败后不会重放请求。

<!-- api:backends.ExecutionPipe -->

类 · `from best_sandbox.backends import ExecutionPipe` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/_transport.py#L186)

**方法索引**　[`__init__`](#executionpipe-init) · [`create`](#executionpipe-create) · [`run`](#executionpipe-run) · [`close`](#executionpipe-close)

## 成员与类型

| [`backends.ExecutionPipe`](#executionpipe) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionpipe-instance-id" data-path="instance_id" href="#executionpipe-instance-id"><code>instance_id</code></a><br><code class="api-type">str &#124; None</code><br><small>属性 · 调用约定 · 来自 [BackendExecution](./backendexecution)</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |

## `__init__`

| [`backends.ExecutionPipe`](#executionpipe) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionpipe-init" data-path="__init__" href="#executionpipe-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./executionpipe">ExecutionPipe</a></code><br><small>构造</small> | 指定可信的协议程序。首次运行时启动，关闭后释放子进程。 |
| <a class="api-member" id="executionpipe-init-argv" data-path="__init__.argv" href="#executionpipe-init-argv"><code>argv</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>参数 · 必填</small> | 由宿主选定的受信程序及独立参数。程序必须实现逐行 JSON 协议，脚本通过标准输入传递。 |
| <a class="api-member" id="executionpipe-init-persistent" data-path="__init__.persistent" href="#executionpipe-init-persistent"><code>persistent</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 是否允许在本会话内连续复用同一进程。默认每次调用新建进程。 |
| <a class="api-member" id="executionpipe-init-stop-on-eof" data-path="__init__.stop_on_eof" href="#executionpipe-init-stop-on-eof"><code>stop_on_eof</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 关闭时先结束标准输入，让支持 EOF 的传输自行退出。超时仍会强制结束。 |

## `create`

| [`backends.ExecutionPipe`](#executionpipe) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionpipe-create" data-path="create" href="#executionpipe-create"><code>create()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>类方法 · 方法返回 · 来自 [BackendExecution](./backendexecution)</small> | 用异步函数创建会话句柄。重复关闭只触发一次释放，关闭后不可再运行。 |
| <a class="api-member" id="executionpipe-create-run" data-path="create.run" href="#executionpipe-create-run"><code>run</code></a><br><code class="api-type">Callable&#91;&#91;dict, Callable&#91;&#91;dict&#93;, Awaitable&#91;Any&#93;&#93;&#93;, Awaitable&#91;dict&#93;&#93;</code><br><small>参数 · 必填 · 来自 [BackendExecution](./backendexecution)</small> | 每次运行接收执行帧和宿主回调，返回完整结果。 |
| <a class="api-member" id="executionpipe-create-instance-id" data-path="create.instance_id" href="#executionpipe-create-instance-id"><code>instance_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 来自 [BackendExecution](./backendexecution)</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="executionpipe-create-close" data-path="create.close" href="#executionpipe-create-close"><code>close</code></a><br><code class="api-type">Callable&#91;&#91;&#93;, Awaitable&#91;None&#93;&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 来自 [BackendExecution](./backendexecution)</small> | 异步释放此会话的资源。无须回收时可省略。 |

## `run`

| [`backends.ExecutionPipe`](#executionpipe) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionpipe-run" data-path="run" href="#executionpipe-run"><code>run()</code></a><br><code class="api-type">dict</code><br><small>async · 方法返回</small> | 发送一个请求并处理回调，等待完整结果。同一管道拒绝并发调用。 |
| <a class="api-member" id="executionpipe-run-frame" data-path="run.frame" href="#executionpipe-run-frame"><code>frame</code></a><br><code class="api-type">dict&#91;str, Any&#93;</code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="executionpipe-run-dispatch" data-path="run.dispatch" href="#executionpipe-run-dispatch"><code>dispatch</code></a><br><code class="api-type">Callable&#91;&#91;dict&#93;, Awaitable&#91;Any&#93;&#93;</code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |

## `close`

| [`backends.ExecutionPipe`](#executionpipe) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionpipe-close" data-path="close" href="#executionpipe-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 停止进程并等待退出。持久进程异常退出时报告回收失败。 |

## 定义与源码注释

```python
class ExecutionPipe(BackendExecution):
    """One serialized pipe per handle. A broken exchange is never retried."""
    def __init__(
        self,
        argv: Sequence[str],
        *,
        persistent: bool = False,
        stop_on_eof: bool = False,
    ): ...

    async def run(
        self, frame: dict[str, Any], dispatch: Callable[[dict], Awaitable[Any]]
    ) -> dict:
        """Exchange one frame. Overlapping calls on the same pipe are rejected."""
        ...

    async def close(self) -> None:
        """Stop the child and check that persistent execution shut down cleanly."""
        ...
```

<!-- /api -->
