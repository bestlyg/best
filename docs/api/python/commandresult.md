---
title: CommandResult · Python API
pageClass: api-reference api-detail
---

# CommandResult {#commandresult}

[Python API](../python) · [宿主接口](../python#宿主接口) · [TypeScript 的 `CommandResult`](../typescript/commandresult)

回调成功时可以只返回字符串。需指定退出状态时构造该数据类，`stdout` 和 `stderr` 默认为空字符串，`exit_code` 默认为 0。

<!-- api:CommandResult -->

类 · `from best_sandbox import CommandResult` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L179)

## 成员与类型

| [`CommandResult`](#commandresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="commandresult-stdout" data-path="stdout" href="#commandresult-stdout"><code>stdout</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 标准输出文本。命令回调可直接返回字符串，脚本结果保留原始换行。 |
| <a class="api-member" id="commandresult-stderr" data-path="stderr" href="#commandresult-stderr"><code>stderr</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 标准错误文本。命令回调未提供时使用空字符串。非空也可能正常退出。 |
| <a class="api-member" id="commandresult-exit-code" data-path="exit_code" href="#commandresult-exit-code"><code>exit_code</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 默认 `0`</small> | 退出状态。0 表示成功，非零值要检查标准错误。命令回调省略时按 0 处理。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class CommandResult:
    """Output of a host command. A nonzero exit status indicates a command failure."""
    stdout: str = ''
    stderr: str = ''
    exit_code: int = 0
```

<!-- /api -->
