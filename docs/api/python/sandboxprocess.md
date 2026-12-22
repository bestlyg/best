---
title: SandboxProcess · Python API
pageClass: api-reference api-detail
---

# SandboxProcess {#sandboxprocess}

[Python API](../python) · [入口与会话](../python#入口与会话) · [TypeScript 的 `SandboxProcess`](../typescript/sandboxprocess)

进程运行期间保持挂载和隔离策略。发送完输入后结束写入，持续消费输出，最后等待执行结果。

<!-- api:SandboxProcess -->

类 · `from best_sandbox import SandboxProcess` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/session.py#L60)

**方法索引**　[`__init__`](#sandboxprocess-init) · [`write`](#sandboxprocess-write) · [`end`](#sandboxprocess-end) · [`read`](#sandboxprocess-read) · [`wait`](#sandboxprocess-wait) · [`kill`](#sandboxprocess-kill)

## `__init__`

| [`SandboxProcess`](#sandboxprocess) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxprocess-init" data-path="__init__" href="#sandboxprocess-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./sandboxprocess">SandboxProcess</a></code><br><small>构造</small> | 由会话创建和回收进程。 |
| <a class="api-member" id="sandboxprocess-init-session" data-path="__init__.session" href="#sandboxprocess-init-session"><code>session</code></a><br><code class="api-type"><a href="./sandboxsession">SandboxSession</a></code><br><small>参数 · 必填 · 调用约定</small> | 所属会话。 |
| <a class="api-member" id="sandboxprocess-init-args" data-path="__init__.args" href="#sandboxprocess-init-args"><code>args</code></a><br><code class="api-type">tuple</code><br><small>参数 · 必填 · 调用约定</small> | 已经拆开的内部调用参数。 |

## `write`

| [`SandboxProcess`](#sandboxprocess) · `write` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxprocess-write" data-path="write" href="#sandboxprocess-write"><code>write()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 向进程标准输入写入二进制块。 |
| <a class="api-member" id="sandboxprocess-write-data" data-path="write.data" href="#sandboxprocess-write-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 单块最多 256 KiB。 |

## `end`

| [`SandboxProcess`](#sandboxprocess) · `end` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxprocess-end" data-path="end" href="#sandboxprocess-end"><code>end()</code></a><br><code class="api-type">None</code><br><small>方法返回</small> | 发送输入结束标记。 |

## `read`

| [`SandboxProcess`](#sandboxprocess) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxprocess-read" data-path="read" href="#sandboxprocess-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取下一块二进制标准输出。空字节表示结束。 |
| <a class="api-member" id="sandboxprocess-read-length" data-path="read.length" href="#sandboxprocess-read-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 可选 · 默认 `65536`</small> | 读取字节上限，最多 256 KiB。 |

## `wait`

| [`SandboxProcess`](#sandboxprocess) · `wait` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxprocess-wait" data-path="wait" href="#sandboxprocess-wait"><code>wait()</code></a><br><code class="api-type"><a href="./sandboxresult">SandboxResult</a></code><br><small>async · 方法返回</small> | 等待退出并取得结果。 |

## `kill`

| [`SandboxProcess`](#sandboxprocess) · `kill` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxprocess-kill" data-path="kill" href="#sandboxprocess-kill"><code>kill()</code></a><br><code class="api-type">None</code><br><small>方法返回</small> | 请求取消执行。 |

## 定义与源码注释

```python
class SandboxProcess:
    """Bounded binary stdin/stdout for a process running under the session policy."""
    def __init__(self, session, args): ...

    async def write(self, data: bytes) -> None: ...

    def end(self) -> None: ...

    async def read(self, length: int = 65536) -> bytes: ...

    async def wait(self) -> SandboxResult: ...

    def kill(self) -> None: ...
```

<!-- /api -->
