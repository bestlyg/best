---
title: Command · Python API
pageClass: api-reference api-detail
---

# Command {#command}

[Python API](../python) · [宿主接口](../python#宿主接口) · [TypeScript 的 `Command`](../typescript/command)

脚本可以按名称调用[宿主命令](../../plugins/command)。SDK 使用 `argparse` 解析命名选项，由 Pydantic v2 校验输入和输出。类型参数 `_Input`、`_Output` 分别是两个 `BaseModel` 子类。处理器接收输入模型实例并返回输出模型实例。宿主也可以向 `invoke` 传入字典或输入模型实例。

<!-- api:Command -->

类 · `from best_sandbox import Command` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L179)

## 成员与类型

| [`Command`](#command) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="command-name" data-path="name" href="#command-name"><code>name</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 脚本使用的可执行名称。小写字母开头，后续允许小写字母、数字、短横线和下划线，最长 64 字符，不能使用保留名。 |
| <a class="api-member" id="command-input" data-path="input" href="#command-input"><code>input</code></a><br><code class="api-type">type&#91;_Input&#93;</code><br><small>只读 · 字段 · 必填</small> | 输入模型。顶层对象的字段决定命名选项、布尔开关和可重复的数组选项。解析后执行模型校验。 |
| <a class="api-member" id="command-output" data-path="output" href="#command-output"><code>output</code></a><br><code class="api-type">type&#91;_Output&#93;</code><br><small>只读 · 字段 · 必填</small> | 输出模型。处理器完成后执行校验和转换。字符串原样输出，其他可序列化的值按单行 JSON 输出。 |
| <a class="api-member" id="command-handler" data-path="handler" href="#command-handler"><code>handler</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./sessionscope.html">SessionScope</a>, _Input&#93;, _Output &#124; Awaitable&#91;_Output&#93;&#93;</code><br><small>只读 · 字段 · 必填</small> | 宿主处理器。接收本次调用的作用域和校验后的输入，可同步或异步返回。 |
| <a class="api-member" id="command-positionals" data-path="positionals" href="#command-positionals"><code>positionals</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 按顺序接收位置参数的字段名。最后一项可用字符串数组收集剩余参数，其余项只能用非布尔标量，不可与同名选项重复。 |
| <a class="api-member" id="command-file-input" data-path="file_input" href="#command-file-input"><code>file_input</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 表示输入文件的字符串选项名。执行端读取最多 2 MiB 的 UTF-8 文件，用内容填充该模型字段。 |
| <a class="api-member" id="command-file-output" data-path="file_output" href="#command-file-output"><code>file_output</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 使用 streams 模式时指定目标路径选项。来宾用 file 字段原子替换文件，最多 8 MiB。 |
| <a class="api-member" id="command-result-mode" data-path="result_mode" href="#command-result-mode"><code>result_mode</code></a><br><code class="api-type">Literal&#91;'value', 'streams'&#93;</code><br><small>只读 · 字段 · 默认 `'value'`</small> | value 输出校验后的字符串或 JSON。streams 分别返回标准输出、标准错误、退出码和可选文件正文。 |
| <a class="api-member" id="command-handler-scope" data-path="handler.scope" href="#command-handler-scope"><code>handler.<wbr>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 宿主提供的上下文，包含调用身份和本次执行合并后的环境变量。处理器应据此检查访问权。 |
| <a class="api-member" id="command-handler-input" data-path="handler.input" href="#command-handler-input"><code>handler.<wbr>input</code></a><br><code class="api-type">_Input</code><br><small>参数 · 必填 · 调用约定</small> | 输入模型校验和转换后的值。未通过输入校验时不会调用处理器。 |
| <a class="api-member" id="command-handler-return" data-path="handler.return" href="#command-handler-return"><code>handler.<wbr>return</code></a><br><code class="api-type">_Output &#124; Awaitable&#91;_Output&#93;</code><br><small>返回 · 调用约定</small> | 交给输出模型校验的业务结果。输出校验失败时标准输出为空，退出码为 1。 |

## `invoke`

| [`Command`](#command) · `invoke` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="command-invoke" data-path="invoke" href="#command-invoke"><code>invoke()</code></a><br><code class="api-type"><a href="./commandresult.html">CommandResult</a></code><br><small>async · 方法返回</small> | 从宿主直接传入结构化数据，执行输入校验、调用处理器、校验输出，返回命令结果。 |
| <a class="api-member" id="command-invoke-scope" data-path="invoke.scope" href="#command-invoke-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 用于本次调用的受信作用域，例如已打开会话的 scope。 |
| <a class="api-member" id="command-invoke-input" data-path="invoke.input" href="#command-invoke-input"><code>input</code></a><br><code class="api-type">_Input &#124; dict&#91;str, object&#93;</code><br><small>参数 · 必填</small> | 输入模型接受的结构化数据。直接调用会跳过命令行解析，仍需通过模型校验。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class Command(Generic[_Input, _Output]):
    """Expose a host callback with Pydantic input and output models."""
    name: str
    input: type[_Input]
    output: type[_Output]
    handler: Callable[[SessionScope, _Input], _Output | Awaitable[_Output]]
    positionals: Sequence[str] = ()
    file_input: str | None = None
    file_output: str | None = None
    result_mode: Literal['value', 'streams'] = 'value'

    async def invoke(
        self, scope: SessionScope, input: _Input | dict[str, object]
    ) -> CommandResult:
        """Validate a structured request, run the handler and emit the checked output."""
        ...
```

<!-- /api -->
