---
title: SandboxStorage · Python API
pageClass: api-reference api-detail
---

# SandboxStorage {#sandboxstorage}

[Python API](../python) · [身份与上下文](../python#身份与上下文) · [TypeScript 的 `SandboxStorage`](../typescript/sandboxstorage)

生成跨语言一致的 [SHA-256 存储键](../../concepts/storage)。`root` 与 `shared` 取决于隔离键和版本，`session` 与 `workspace` 再按逻辑会话分组，`snapshots` 进一步区分每次执行。保存与恢复由应用实现。

<!-- api:SandboxStorage -->

类 · `from best_sandbox import SandboxStorage` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L82)

## 成员与类型

| [`SandboxStorage`](#sandboxstorage) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxstorage-identity" data-path="identity" href="#sandboxstorage-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity">SandboxIdentity</a></code><br><small>只读 · 属性</small> | 规范化后的隔离键和版本。 |
| <a class="api-member" id="sandboxstorage-session-id" data-path="session_id" href="#sandboxstorage-session-id"><code>session_id</code></a><br><code class="api-type">str</code><br><small>只读 · 属性</small> | 用于派生会话路径的原始逻辑编号。 |
| <a class="api-member" id="sandboxstorage-execution-id" data-path="execution_id" href="#sandboxstorage-execution-id"><code>execution_id</code></a><br><code class="api-type">str</code><br><small>只读 · 属性</small> | 用于派生快照路径的原始执行编号。 |
| <a class="api-member" id="sandboxstorage-root" data-path="root" href="#sandboxstorage-root"><code>root</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 隔离根键。sandboxes/ 后接身份键与版本组成的 JSON 数组的 SHA-256 摘要。 |
| <a class="api-member" id="sandboxstorage-shared" data-path="shared" href="#sandboxstorage-shared"><code>shared</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 根键下的 shared 前缀，适合显式共享给同一身份的多个会话。 |
| <a class="api-member" id="sandboxstorage-session" data-path="session" href="#sandboxstorage-session"><code>session</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 根键下的 sessions/ 与逻辑会话编号摘要。相同身份与逻辑编号会得到相同的前缀。 |
| <a class="api-member" id="sandboxstorage-workspace" data-path="workspace" href="#sandboxstorage-workspace"><code>workspace</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 会话键下的 workspace 前缀。需由应用将它映射到持久卷。 |
| <a class="api-member" id="sandboxstorage-snapshots" data-path="snapshots" href="#sandboxstorage-snapshots"><code>snapshots</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 会话键下的 snapshots/ 与执行编号摘要，可按轮次保存独立快照。 |

## `__init__`

| [`SandboxStorage`](#sandboxstorage) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxstorage-init" data-path="__init__" href="#sandboxstorage-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./sandboxstorage">SandboxStorage</a></code><br><small>构造</small> | 根据身份与两级编号派生可移植的存储路径。不会创建实际目录。 |
| <a class="api-member" id="sandboxstorage-init-identity" data-path="__init__.identity" href="#sandboxstorage-init-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity">SandboxIdentity</a> &#124; str</code><br><small>参数 · 必填</small> | 宿主身份对象或稳定字符串。字符串按版本 1 处理。 |
| <a class="api-member" id="sandboxstorage-init-session-id" data-path="__init__.session_id" href="#sandboxstorage-init-session-id"><code>session_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 用于派生会话存储键的非空编号。 |
| <a class="api-member" id="sandboxstorage-init-execution-id" data-path="__init__.execution_id" href="#sandboxstorage-init-execution-id"><code>execution_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 用于区分快照的非空执行编号。 |

## 定义与源码注释

```python
@dataclass(frozen=True, init=False)
class SandboxStorage:
    """Derive portable storage keys. A session ID groups workspaces across runs without persisting files."""
    identity: SandboxIdentity
    session_id: str
    execution_id: str

    def __init__(
        self, identity: SandboxIdentity | str, session_id: str, execution_id: str
    ): ...

    @property
    def root(self): ...

    @property
    def shared(self): ...

    @property
    def session(self): ...

    @property
    def workspace(self): ...

    @property
    def snapshots(self): ...
```

<!-- /api -->
