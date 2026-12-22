---
title: InstanceManager · Python API
pageClass: api-reference api-detail
---

# InstanceManager {#instancemanager}

[Python API](../python)

在独立进程管理租约、共享配额和空闲实例。

<!-- api:InstanceManager -->

类 · `from best_sandbox import InstanceManager` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/manager.py#L160)

**方法索引**　[`__init__`](#instancemanager-init) · [`status`](#instancemanager-status) · [`start`](#instancemanager-start) · [`revoke`](#instancemanager-revoke) · [`close`](#instancemanager-close)

## `__init__`

| [`InstanceManager`](#instancemanager) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="instancemanager-init" data-path="__init__" href="#instancemanager-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./instancemanager">InstanceManager</a></code><br><small>构造</small> | 创建独立实例管理器，调用 start 开始接受连接。 |
| <a class="api-member" id="instancemanager-init-backend" data-path="__init__.backend" href="#instancemanager-init-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>参数 · 必填</small> | 专用于管理器的双向执行后端。云后端应关闭自带空闲池。 |
| <a class="api-member" id="instancemanager-init-socket-path" data-path="__init__.socket_path" href="#instancemanager-init-socket-path"><code>socket_path</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 受信进程共享的套接字路径，父目录限当前用户访问。 |
| <a class="api-member" id="instancemanager-init-max-instances" data-path="__init__.max_instances" href="#instancemanager-init-max-instances"><code>max_instances</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `4`</small> | 同时保留的实例总数上限，默认 4。 |
| <a class="api-member" id="instancemanager-init-max-leases" data-path="__init__.max_leases" href="#instancemanager-init-max-leases"><code>max_leases</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `1`</small> | 每个实例可并发的同身份租约数，默认 1。 |
| <a class="api-member" id="instancemanager-init-idle-seconds" data-path="__init__.idle_seconds" href="#instancemanager-init-idle-seconds"><code>idle_seconds</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 释放最后一个租约后保留实例的秒数。默认 30，0 表示立即回收。 |
| <a class="api-member" id="instancemanager-init-lease-seconds" data-path="__init__.lease_seconds" href="#instancemanager-init-lease-seconds"><code>lease_seconds</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 连接心跳的有效秒数，默认 30，取值 3 到 600。 |
| <a class="api-member" id="instancemanager-init-plugins" data-path="__init__.plugins" href="#instancemanager-init-plugins"><code>plugins</code></a><br><code class="api-type">Sequence&#91;<a href="./sandboxplugin">SandboxPlugin</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()`</small> | 仅在管理器进程接收池事件的插件，按声明顺序回调。 |

## `status`

| [`InstanceManager`](#instancemanager) · `status` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="instancemanager-status" data-path="status" href="#instancemanager-status"><code>status()</code></a><br><code class="api-type">list&#91;dict&#93;</code><br><small>方法返回</small> | 查询实例编号、租约数量与退役状态，不返回身份键。 |

## `start`

| [`InstanceManager`](#instancemanager) · `start` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="instancemanager-start" data-path="start" href="#instancemanager-start"><code>start()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 获取进程锁，核对上次异常退出留下的云实例并开始监听。 |

## `revoke`

| [`InstanceManager`](#instancemanager) · `revoke` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="instancemanager-revoke" data-path="revoke" href="#instancemanager-revoke"><code>revoke()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 断开指定身份的当前及更早版本，后续请求需要更高版本。 |
| <a class="api-member" id="instancemanager-revoke-identity" data-path="revoke.identity" href="#instancemanager-revoke-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity">SandboxIdentity</a></code><br><small>参数 · 必填</small> | 要撤销的受信身份与授权版本。 |

## `close`

| [`InstanceManager`](#instancemanager) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="instancemanager-close" data-path="close" href="#instancemanager-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 停止接收租约，取消正在进行的调用并回收实例。 |

## 定义与源码注释

```python
class InstanceManager:
    """Own a host-wide pool for trusted workers. Use a dedicated backend and a private socket directory."""
    def __init__(
        self,
        backend: SandboxBackend,
        socket_path: str | Path,
        *,
        max_instances: int = 4,
        max_leases: int = 1,
        idle_seconds: int = 30,
        lease_seconds: int = 30,
        plugins: Sequence[SandboxPlugin] = (),
    ): ...

    def status(self) -> list[dict]:
        """Report pool state. Never include identity keys, commands or authorization headers."""
        ...

    async def start(self) -> None:
        """Acquire the single-owner lock, reconcile owned cloud instances and start listening."""
        ...

    async def revoke(self, identity: SandboxIdentity) -> None:
        """Disconnect the specified identity version and reject it until a newer version is used."""
        ...

    async def close(self) -> None:
        """Stop accepting leases, cancel active executions and release all owned instances."""
        ...
```

<!-- /api -->
