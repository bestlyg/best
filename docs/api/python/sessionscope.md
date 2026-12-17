---
title: SessionScope · Python API
pageClass: api-reference api-detail
---

# SessionScope {#sessionscope}

[Python API](../python) · [身份与上下文](../python#身份与上下文) · [TypeScript 的 `SessionScope`](../typescript/sessionscope)

[环境变量](../../concepts/environment)通过只读的 `scope.env` 提供。命令回调读取当前调用的有效值，宿主服务读取会话默认值。脚本内的 `export` 不会回写宿主。

传给宿主回调和后端的[上下文](../../concepts/scope)。`identity` 提供隔离键与版本，`permissions` 提供本次有效策略。逻辑会话编号可跨运行复用，每次打开都会生成新的 `sandbox_id`。快照和事件字典中的对应键是 `sandboxId`。

<!-- api:SessionScope -->

类 · `from best_sandbox import SessionScope` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L90)

## 成员与类型

| [`SessionScope`](#sessionscope) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sessionscope-identity" data-path="identity" href="#sessionscope-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity">SandboxIdentity</a></code><br><small>只读 · 字段 · 必填</small> | 包含隔离键与版本的身份，用于宿主鉴权和云端实例复用。 |
| <a class="api-member" id="sessionscope-session-id" data-path="session_id" href="#sessionscope-session-id"><code>session_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 逻辑会话分组编号。两个独立句柄可以共享此值。 |
| <a class="api-member" id="sessionscope-execution-id" data-path="execution_id" href="#sessionscope-execution-id"><code>execution_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 当前轮次编号，命令回调可据此关联任务与快照。 |
| <a class="api-member" id="sessionscope-permissions" data-path="permissions" href="#sessionscope-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a></code><br><small>只读 · 字段 · 必填</small> | 管理员、Sandbox 和会话限制合并后的实际策略。授权还受卷能力限制。 |
| <a class="api-member" id="sessionscope-sandbox-id" data-path="sandbox_id" href="#sessionscope-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `_id()`</small> | 当前活动句柄的唯一编号，用于关联观测事件和查询状态。 |
| <a class="api-member" id="sessionscope-env" data-path="env" href="#sessionscope-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93;</code><br><small>只读 · 字段 · 默认 `dict()`</small> | 只读变量表。宿主服务读取会话默认值，命令回调会看到本次脚本的覆盖值。 |
| <a class="api-member" id="sessionscope-limits" data-path="limits" href="#sessionscope-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>只读 · 字段 · 默认 `ResourceLimits()`</small> | 宿主设置的资源上限。streams 回调按输出预算检查两路文本，文件正文另计。 |
| <a class="api-member" id="sessionscope-workspace-path" data-path="workspace_path" href="#sessionscope-workspace-path"><code>workspace_path</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `"/workspace"`</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="sessionscope-temp-path" data-path="temp_path" href="#sessionscope-temp-path"><code>temp_path</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `"/tmp"`</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class SessionScope:
    """Trusted context. Commands see the effective call environment, services see session defaults."""
    identity: SandboxIdentity
    session_id: str
    execution_id: str
    permissions: SandboxPermissions
    sandbox_id: str = field(default_factory=_id)
    env: Mapping[str, str] = field(default_factory=dict, repr=False, hash=False)
    limits: ResourceLimits = field(default_factory=ResourceLimits)
    workspace_path: str = _DEFAULT_WORKSPACE_PATH
    temp_path: str = _DEFAULT_TEMP_PATH
```

<!-- /api -->
