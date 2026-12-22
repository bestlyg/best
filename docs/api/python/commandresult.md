---
title: CommandResult · Python API
pageClass: api-reference api-detail
---

# CommandResult {#commandresult}

[Python API](../python) · [宿主接口](../python#宿主接口) · [TypeScript 的 `CommandResult`](../typescript/commandresult)

[Command.invoke](./command#command-invoke) 返回的命令执行结果。SDK 将校验通过的数据写入 `stdout`。失败时 `stdout` 为空，`stderr` 包含固定提示，`exit_code` 区分输入错误（2）与处理器或输出错误（1）。详见[处理结果和错误](../../plugins/command#处理结果和错误)。

<!-- api:CommandResult -->

类 · `from best_sandbox import CommandResult` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/models.py#L228)

## 成员与类型

| [`CommandResult`](#commandresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="commandresult-stdout" data-path="stdout" href="#commandresult-stdout"><code>stdout</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 标准输出文本。命令成功时包含校验后的结果，脚本输出保留原始换行。 |
| <a class="api-member" id="commandresult-stderr" data-path="stderr" href="#commandresult-stderr"><code>stderr</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 标准错误文本。命令失败时 SDK 仅给出固定提示，避免泄露宿主异常或校验详情。 |
| <a class="api-member" id="commandresult-exit-code" data-path="exit_code" href="#commandresult-exit-code"><code>exit_code</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 默认 `0`</small> | 退出状态。0 表示成功。宿主命令输入错误为 2，处理器或输出错误为 1。脚本也可自行指定退出码。 |
| <a class="api-member" id="commandresult-file" data-path="file" href="#commandresult-file"><code>file</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 可选 UTF-8 文件正文，最多 8 MiB。执行端仅在成功时写入指定文件。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class CommandResult:
    """Output of a host command. A nonzero exit status indicates a command failure."""
    stdout: str = ''
    stderr: str = ''
    exit_code: int = 0
    file: str | None = None
```

<!-- /api -->
