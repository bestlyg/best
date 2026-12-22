---
title: backends.execute_process · Python API
pageClass: api-reference api-detail
---

# backends.execute_process {#execute-process}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `executeProcess`](../typescript/executeprocess)

适合只处理一次[执行协议](../../concepts/protocol)请求的进程。通过标准输入输出收发帧，子进程退出后才返回。执行程序负责隔离与脚本时限。需要复用进程时选择 [ExecutionPipe](./executionpipe)。

<!-- api:backends.execute_process -->

函数 · `from best_sandbox.backends import execute_process` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/_transport.py#L290)

## 参数与返回值

| [`backends.execute_process`](#execute-process) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="execute-process-argv" data-path="argv" href="#execute-process-argv"><code>argv</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>参数 · 必填</small> | 由宿主选定的受信程序及独立参数。程序必须实现逐行 JSON 协议，脚本通过标准输入传递。 |
| <a class="api-member" id="execute-process-frame" data-path="frame" href="#execute-process-frame"><code>frame</code></a><br><code class="api-type">dict&#91;str, Any&#93;</code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="execute-process-dispatch" data-path="dispatch" href="#execute-process-dispatch"><code>dispatch</code></a><br><code class="api-type">Callable&#91;&#91;dict&#93;, Awaitable&#91;Any&#93;&#93;</code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |
| <a class="api-member" id="execute-process-stop-on-eof" data-path="stop_on_eof" href="#execute-process-stop-on-eof"><code>stop_on_eof</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 关闭时先结束标准输入，让支持 EOF 的传输自行退出。超时仍会强制结束。 |
| <a class="api-member" id="execute-process-return" data-path="return" href="#execute-process-return"><code>返回值</code></a><br><code class="api-type">dict</code><br><small>返回</small> | 协议终态中的执行结果。协议错误和异常退出会抛出错误，不会重放。 |

## 定义与源码注释

```python
async def execute_process(
    argv: Sequence[str],
    frame: dict[str, Any],
    dispatch: Callable[[dict], Awaitable[Any]],
    *,
    stop_on_eof: bool = False,
) -> dict:
    """Send a single execution frame to a trusted protocol process. Never evaluate script text here."""
    ...
```

<!-- /api -->
