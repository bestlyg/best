---
title: SandboxResult · Python API
pageClass: api-reference api-detail
---

# SandboxResult {#sandboxresult}

[Python API](../python) · [入口与会话](../python#入口与会话) · [TypeScript 的 `SandboxResult`](../typescript/sandboxresult)

脚本结束后读取输出、退出码和调用 ID。用 `timed_out` 判断超时，用 `output_limited` 判断输出超限。脚本可以自行选择退出码或打印相同错误文本，调用方应以标志为准。通信、结果校验或回写失败会抛出异常。

<!-- api:SandboxResult -->

类 · `from best_sandbox import SandboxResult` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/models.py#L255)

## 成员与类型

| [`SandboxResult`](#sandboxresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxresult-stdout" data-path="stdout" href="#sandboxresult-stdout"><code>stdout</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 标准输出文本。命令成功时包含校验后的结果，脚本输出保留原始换行。 |
| <a class="api-member" id="sandboxresult-stderr" data-path="stderr" href="#sandboxresult-stderr"><code>stderr</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 本次执行的标准错误文本。超时或输出超限时，内置后端返回固定诊断文本。 |
| <a class="api-member" id="sandboxresult-exit-code" data-path="exit_code" href="#sandboxresult-exit-code"><code>exit_code</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 默认 `0`</small> | 脚本退出状态。0 表示成功。结合超时和输出超限标志判断失败原因。 |
| <a class="api-member" id="sandboxresult-timed-out" data-path="timed_out" href="#sandboxresult-timed-out"><code>timed_out</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 是否因超时结束，默认假。内置运行时超时返回 124，脚本主动退出 124 时该标记仍为假。 |
| <a class="api-member" id="sandboxresult-output-limited" data-path="output_limited" href="#sandboxresult-output-limited"><code>output_limited</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 执行因输出超限而终止时为真，默认假。此时退出码非零，任何提交策略都不会发布此次暂存修改。 |
| <a class="api-member" id="sandboxresult-call-id" data-path="call_id" href="#sandboxresult-call-id"><code>call_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 在该会话内唯一的调用 ID，可与 inspect 中的状态和执行事件对应。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class SandboxResult:
    """Execution output with the call ID, timeout and output limit flags."""
    stdout: str = ''
    stderr: str = ''
    exit_code: int = 0
    timed_out: bool = False
    output_limited: bool = False
    call_id: str = ''
```

<!-- /api -->
