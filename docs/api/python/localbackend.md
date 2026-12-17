---
title: LocalBackend · Python API
pageClass: api-reference api-detail
---

# LocalBackend {#localbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `LocalBackend`](../typescript/local-backend-class)

[无状态后端抽象类](../../backend/custom)。实现 `name` 和 `run`，父类会在 `open` 时检查可选的宿主平台，绑定会话作用域并返回句柄。多个会话可以同时使用同一个后端。

<!-- api:LocalBackend -->

类 · `from best_sandbox import LocalBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L295)

## 成员与类型

| [`LocalBackend`](#localbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localbackend-name" data-path="name" href="#localbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="localbackend-volume-mode" data-path="volume_mode" href="#localbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse", "webdav", "projfs"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 卷进入脚本的方式。sync 暂存文件，fuse 实时转发操作。webdav 和 projfs 分别在 macOS 和 Windows 按需读取只读服务卷。 |
| <a class="api-member" id="localbackend-supports-network" data-path="supports_network" href="#localbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="localbackend-supports-commands" data-path="supports_commands" href="#localbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="localbackend-supports-incremental" data-path="supports_incremental" href="#localbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="localbackend-read-only-fuse" data-path="read_only_fuse" href="#localbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="localbackend-platform" data-path="platform" href="#localbackend-platform"><code>platform</code></a><br><code class="api-type">str &#124; None</code><br><small>属性 · 默认 `None`</small> | 可选的宿主系统名，通过 sys.platform 或 process.platform 对照。省略时不限制宿主。与事件中的后端名称独立。 |

## `close`

| [`LocalBackend`](#localbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localbackend-close" data-path="close" href="#localbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`LocalBackend`](#localbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localbackend-open" data-path="open" href="#localbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="localbackend-open-scope" data-path="open.scope" href="#localbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## `run`

| [`LocalBackend`](#localbackend) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localbackend-run" data-path="run" href="#localbackend-run"><code>run()</code></a><br><code class="api-type">dict</code><br><small>async · 方法返回</small> | 无状态后端的单次执行入口。会话句柄已由父类创建，子类只需完成本次调用。 |
| <a class="api-member" id="localbackend-run-scope" data-path="run.scope" href="#localbackend-run-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="localbackend-run-frame" data-path="run.frame" href="#localbackend-run-frame"><code>frame</code></a><br><code class="api-type">dict&#91;str, Any&#93;</code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="localbackend-run-dispatch" data-path="run.dispatch" href="#localbackend-run-dispatch"><code>dispatch</code></a><br><code class="api-type">Callable&#91;&#91;dict&#93;, Awaitable&#91;Any&#93;&#93;</code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |

## 定义与源码注释

```python
class LocalBackend(SandboxBackend):
    """Stateless execution. Supply a name and run operation, sharing the session handle lifecycle."""
    platform: str | None = None

    async def open(self, scope: SessionScope) -> BackendExecution: ...

    @abstractmethod
    async def run(
        self,
        scope: SessionScope,
        frame: dict[str, Any],
        dispatch: Callable[[dict], Awaitable[Any]],
    ) -> dict:
        """Run one call on this platform without storing per-session state on the backend."""
        ...
```

<!-- /api -->
