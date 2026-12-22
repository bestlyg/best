---
title: BackendExecution · Python API
pageClass: api-reference api-detail
---

# BackendExecution {#backendexecution}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `BackendExecution`](../typescript/backendexecution)

继承此抽象类并实现 `run`，或用 `BackendExecution.create` 绑定函数。在 `close` 释放分配给本会话的资源。取消时须等待底层任务停止。见[实现自己的后端](../../backend/custom)。

<!-- api:BackendExecution -->

类 · `from best_sandbox import BackendExecution` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/_transport.py#L38)

**方法索引**　[`__init__`](#backendexecution-init) · [`run`](#backendexecution-run) · [`close`](#backendexecution-close) · [`create`](#backendexecution-create)

## 成员与类型

| [`BackendExecution`](#backendexecution) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-instance-id" data-path="instance_id" href="#backendexecution-instance-id"><code>instance_id</code></a><br><code class="api-type">str &#124; None</code><br><small>属性 · 调用约定</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |

## `__init__`

| [`BackendExecution`](#backendexecution) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-init" data-path="__init__" href="#backendexecution-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>构造</small> | 在句柄子类中设置可选的实例标识。 |
| <a class="api-member" id="backendexecution-init-instance-id" data-path="__init__.instance_id" href="#backendexecution-init-instance-id"><code>instance_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |

## `run`

| [`BackendExecution`](#backendexecution) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-run" data-path="run" href="#backendexecution-run"><code>run()</code></a><br><code class="api-type">dict</code><br><small>async · 方法返回</small> | 运行一次脚本，返回完整的执行结果。取消时等待底层工作停止。 |
| <a class="api-member" id="backendexecution-run-frame" data-path="run.frame" href="#backendexecution-run-frame"><code>frame</code></a><br><code class="api-type">dict&#91;str, Any&#93;</code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="backendexecution-run-dispatch" data-path="run.dispatch" href="#backendexecution-run-dispatch"><code>dispatch</code></a><br><code class="api-type">Callable&#91;&#91;dict&#93;, Awaitable&#91;Any&#93;&#93;</code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |

## `close`

| [`BackendExecution`](#backendexecution) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-close" data-path="close" href="#backendexecution-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 释放此会话独占的资源。没有保留资源的实现可以沿用默认空操作。 |

## `create`

| [`BackendExecution`](#backendexecution) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendexecution-create" data-path="create" href="#backendexecution-create"><code>create()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>类方法 · 方法返回</small> | 用异步函数创建会话句柄。重复关闭只触发一次释放，关闭后不可再运行。 |
| <a class="api-member" id="backendexecution-create-run" data-path="create.run" href="#backendexecution-create-run"><code>run</code></a><br><code class="api-type">Callable&#91;&#91;dict, Callable&#91;&#91;dict&#93;, Awaitable&#91;Any&#93;&#93;&#93;, Awaitable&#91;dict&#93;&#93;</code><br><small>参数 · 必填</small> | 每次运行接收执行帧和宿主回调，返回完整结果。 |
| <a class="api-member" id="backendexecution-create-instance-id" data-path="create.instance_id" href="#backendexecution-create-instance-id"><code>instance_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="backendexecution-create-close" data-path="create.close" href="#backendexecution-create-close"><code>close</code></a><br><code class="api-type">Callable&#91;&#91;&#93;, Awaitable&#91;None&#93;&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 异步释放此会话的资源。无须回收时可省略。 |

## 定义与源码注释

```python
class BackendExecution(ABC):
    """Execution handle for one session. Override run and release owned resources in close."""
    def __init__(self, instance_id: str | None = None): ...

    @abstractmethod
    async def run(
        self, frame: dict[str, Any], dispatch: Callable[[dict], Awaitable[Any]]
    ) -> dict:
        """Run a frame, propagating cancellation to the provider and awaiting cleanup."""
        ...

    async def close(self) -> None:
        """Release this session's resources. Stateless handles need no cleanup."""
        ...

    @staticmethod
    def create(
        run: Callable[[dict, Callable[[dict], Awaitable[Any]]], Awaitable[dict]],
        *,
        instance_id: str | None = None,
        close: Callable[[], Awaitable[None]] | None = None,
    ) -> BackendExecution:
        """Bind an async operation and optional release callback to a session."""
        ...
```

<!-- /api -->
