---
title: ExecutionResources · Python API
pageClass: api-reference api-detail
---

# ExecutionResources {#executionresources}

[Python API](../python) · [TypeScript 的 `ExecutionResources`](../typescript/executionresources)

执行前重新加载只读卷、命令和脚本变量。准备失败会阻止本次执行。不能覆盖固定挂载和已注册的命令。

<!-- api:ExecutionResources -->

类 · `from best_sandbox import ExecutionResources` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/plugins.py#L17)

## 成员与类型

| [`ExecutionResources`](#executionresources) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionresources-mounts" data-path="mounts" href="#executionresources-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a></code><br><small>只读 · 字段 · 默认 `dict()`</small> | 仅本次调用可见的只读挂载。与已有挂载冲突时拒绝执行。 |
| <a class="api-member" id="executionresources-env" data-path="env" href="#executionresources-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93;</code><br><small>只读 · 字段 · 默认 `dict()`</small> | 仅本次调用及其命令可见的变量。按插件顺序合并，后者优先。 |
| <a class="api-member" id="executionresources-commands" data-path="commands" href="#executionresources-commands"><code>commands</code></a><br><code class="api-type">Sequence&#91;<a href="./command">Command</a>&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 仅本次调用有效的命令，名称不得重复。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutionResources:
    """Read-only inputs, commands and script-visible variables for one invocation."""
    mounts: VolumeMounts = field(default_factory=dict)
    env: Mapping[str, str] = field(default_factory=dict)
    commands: Sequence[Command] = ()
```

<!-- /api -->
