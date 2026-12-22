---
title: backends.prepare_guest · Python API
pageClass: api-reference api-detail
---

# backends.prepare_guest {#prepare-guest}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `prepareGuest`](../typescript/prepareguest)

借助应用提供的命令传输函数，校验 Linux 来宾、探测模块摘要并在缺失时上传。把返回命令交给同一受信账户运行。见[远程部署](../../concepts/protocol#guest-setup)。

<!-- api:backends.prepare_guest -->

函数 · `from best_sandbox.backends import prepare_guest` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/_transport.py#L301)

## 参数与返回值

| [`backends.prepare_guest`](#prepare-guest) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="prepare-guest-exchange" data-path="exchange" href="#prepare-guest-exchange"><code>exchange</code></a><br><code class="api-type">Callable&#91;&#91;str, str&#93;, Awaitable&#91;str&#93;&#93;</code><br><small>参数 · 必填</small> | 在同一受信 Linux 账户下执行准备命令，将载荷写入标准输入并返回标准输出。不记录载荷。 |
| <a class="api-member" id="prepare-guest-return" data-path="return" href="#prepare-guest-return"><code>返回值</code></a><br><code class="api-type">str</code><br><small>返回</small> | 本地根据模块摘要构造的来宾启动命令，在同一账户下执行。 |

## 定义与源码注释

```python
async def prepare_guest(exchange: Callable[[str, str], Awaitable[str]]) -> str:
    """Provision the Python module using a trusted Linux command and stdin transport."""
    ...
```

<!-- /api -->
