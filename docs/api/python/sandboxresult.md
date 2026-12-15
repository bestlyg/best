---
title: SandboxResult · Python API
pageClass: api-reference api-detail
---

# SandboxResult {#sandboxresult}

[Python API](../python) · [入口与会话](../python#入口与会话) · [TypeScript 的 `SandboxResult`](../typescript/sandboxresult)

继承 [CommandResult](./commandresult) 的 `stdout`、`stderr` 和 `exit_code`，再增加超时标志与调用编号。非零退出可以正常返回结果。超时检查 `timed_out` 与退出码 124。传输或提交失败可能抛出异常。

<!-- api:SandboxResult -->

类 · `from best_sandbox import SandboxResult` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L270)

## 成员与类型

| [`SandboxResult`](#sandboxresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxresult-stdout" data-path="stdout" href="#sandboxresult-stdout"><code>stdout</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''` · 来自 [CommandResult](./commandresult)</small> | 标准输出文本。命令成功时包含校验后的结果，脚本输出保留原始换行。 |
| <a class="api-member" id="sandboxresult-stderr" data-path="stderr" href="#sandboxresult-stderr"><code>stderr</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''` · 来自 [CommandResult](./commandresult)</small> | 标准错误文本。命令失败时 SDK 仅给出固定提示，避免泄露宿主异常或校验详情。 |
| <a class="api-member" id="sandboxresult-exit-code" data-path="exit_code" href="#sandboxresult-exit-code"><code>exit_code</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 默认 `0` · 来自 [CommandResult](./commandresult)</small> | 退出状态。0 表示成功。宿主命令输入错误为 2，处理器或输出错误为 1。脚本也可自行指定退出码。 |
| <a class="api-member" id="sandboxresult-timed-out" data-path="timed_out" href="#sandboxresult-timed-out"><code>timed_out</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 是否因超时结束，默认假。内置运行时超时返回 124，脚本主动退出 124 时该标记仍为假。 |
| <a class="api-member" id="sandboxresult-call-id" data-path="call_id" href="#sandboxresult-call-id"><code>call_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 在该会话内唯一的调用 ID，可与 inspect 中的状态和执行事件对应。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class SandboxResult(CommandResult):
    """Execution output with the session-local call ID and a separate timeout flag."""
    timed_out: bool = False
    call_id: str = ''
```

<!-- /api -->
