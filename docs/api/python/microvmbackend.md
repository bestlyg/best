---
title: MicroVMBackend · Python API
pageClass: api-reference api-detail
---

# MicroVMBackend {#microvmbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `MicroVMBackend`](../typescript/microvmbackend)

通过 [OpenSSH](../../backend/microvm) 连接已配置的 Linux 来宾机。默认同步，支持选择密钥文件、端口和 SSH 可执行文件。实例本身的创建与销毁归基础设施管理。

<!-- api:MicroVMBackend -->

类 · `from best_sandbox import MicroVMBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py#L283)

## 成员与类型

| [`MicroVMBackend`](#microvmbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-supports-network" data-path="supports_network" href="#microvmbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="microvmbackend-shared-sync-input" data-path="shared_sync_input" href="#microvmbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="microvmbackend-read-only-fuse" data-path="read_only_fuse" href="#microvmbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="microvmbackend-name" data-path="name" href="#microvmbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'microvm'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="microvmbackend-supports-process" data-path="supports_process" href="#microvmbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="microvmbackend-supports-commands" data-path="supports_commands" href="#microvmbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="microvmbackend-supports-incremental" data-path="supports_incremental" href="#microvmbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="microvmbackend-host" data-path="host" href="#microvmbackend-host"><code>host</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | 预先配置的 SSH 目标，例如 user@host。应用负责虚拟机的创建与回收。 |
| <a class="api-member" id="microvmbackend-volume-mode" data-path="volume_mode" href="#microvmbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |

## `__init__`

| [`MicroVMBackend`](#microvmbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-init" data-path="__init__" href="#microvmbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./microvmbackend">MicroVMBackend</a></code><br><small>构造</small> | 通过 SSH 连接已经运行的 Linux 虚拟机。 |
| <a class="api-member" id="microvmbackend-init-host" data-path="__init__.host" href="#microvmbackend-init-host"><code>host</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 预先配置的 SSH 目标，例如 user@host。应用负责虚拟机的创建与回收。 |
| <a class="api-member" id="microvmbackend-init-identity-file" data-path="__init__.identity_file" href="#microvmbackend-init-identity-file"><code>identity_file</code></a><br><code class="api-type">str &#124; Path &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | SSH 私钥文件路径。省略时使用客户端默认的身份配置。 |
| <a class="api-member" id="microvmbackend-init-port" data-path="__init__.port" href="#microvmbackend-init-port"><code>port</code></a><br><code class="api-type">int &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | SSH 端口，1 到 65535 之间的整数。省略时由 SSH 客户端决定。 |
| <a class="api-member" id="microvmbackend-init-ssh" data-path="__init__.ssh" href="#microvmbackend-init-ssh"><code>ssh</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'ssh'` · 调用约定</small> | SSH 客户端可执行文件名或路径，默认 ssh。 |
| <a class="api-member" id="microvmbackend-init-volume-mode" data-path="__init__.volume_mode" href="#microvmbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |

## `close`

| [`MicroVMBackend`](#microvmbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-close" data-path="close" href="#microvmbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`MicroVMBackend`](#microvmbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-open" data-path="open" href="#microvmbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="microvmbackend-open-scope" data-path="open.scope" href="#microvmbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```python
class MicroVMBackend(SandboxBackend):
    """Connect to an already provisioned Linux guest over SSH. The caller owns the VM lifecycle."""
    name = 'microvm'
    supports_process = True
    supports_commands = True
    supports_incremental = True

    def __init__(
        self, host, *, identity_file=None, port=None, ssh="ssh", volume_mode="sync"
    ): ...

    async def open(self, scope: SessionScope) -> BackendExecution: ...
```

<!-- /api -->
