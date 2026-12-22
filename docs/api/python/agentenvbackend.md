---
title: AgentEnvBackend · Python API
pageClass: api-reference api-detail
---

# AgentEnvBackend {#agentenvbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `AgentEnvBackend`](../typescript/agentenvbackend)

通过 [AgentENV CLI](../../backend/agentenv) 按模板创建临时环境。宿主需先完成认证，只支持同步卷，不提供脚本命令回调。

<!-- api:AgentEnvBackend -->

类 · `from best_sandbox import AgentEnvBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py#L349)

## 成员与类型

| [`AgentEnvBackend`](#agentenvbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-volume-mode" data-path="volume_mode" href="#agentenvbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 只使用同步视图，在脚本成功退出后校验并应用差异。 |
| <a class="api-member" id="agentenvbackend-supports-network" data-path="supports_network" href="#agentenvbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="agentenvbackend-supports-process" data-path="supports_process" href="#agentenvbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="agentenvbackend-supports-commands" data-path="supports_commands" href="#agentenvbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="agentenvbackend-shared-sync-input" data-path="shared_sync_input" href="#agentenvbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="agentenvbackend-supports-incremental" data-path="supports_incremental" href="#agentenvbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="agentenvbackend-read-only-fuse" data-path="read_only_fuse" href="#agentenvbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="agentenvbackend-name" data-path="name" href="#agentenvbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'agentenv'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="agentenvbackend-cli" data-path="cli" href="#agentenvbackend-cli"><code>cli</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | AgentENV 可执行文件名或路径。默认从 PATH 查找 aenv。 |
| <a class="api-member" id="agentenvbackend-template" data-path="template" href="#agentenvbackend-template"><code>template</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |

## `__init__`

| [`AgentEnvBackend`](#agentenvbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-init" data-path="__init__" href="#agentenvbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./agentenvbackend">AgentEnvBackend</a></code><br><small>构造</small> | 通过 CLI 创建临时环境，使用同步卷传输，会话释放时删除环境。 |
| <a class="api-member" id="agentenvbackend-init-template" data-path="__init__.template" href="#agentenvbackend-init-template"><code>template</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="agentenvbackend-init-cli" data-path="__init__.cli" href="#agentenvbackend-init-cli"><code>cli</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'aenv'` · 调用约定</small> | AgentENV 可执行文件名或路径。默认从 PATH 查找 aenv。 |

## `close`

| [`AgentEnvBackend`](#agentenvbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-close" data-path="close" href="#agentenvbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`AgentEnvBackend`](#agentenvbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-open" data-path="open" href="#agentenvbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="agentenvbackend-open-scope" data-path="open.scope" href="#agentenvbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```python
class AgentEnvBackend(SandboxBackend):
    """Provision a temporary environment with the AgentENV CLI. Only staged volumes are supported."""
    name = 'agentenv'

    def __init__(self, template, *, cli="aenv"): ...

    async def open(self, scope: SessionScope) -> BackendExecution: ...
```

<!-- /api -->
