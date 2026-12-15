---
title: langchain.sandbox_tools · Python API
pageClass: api-reference api-detail
---

# langchain.sandbox_tools {#langchain-sandbox-tools}

[Python API](../python) · [LangChain](../python#langchain) · [TypeScript 的 `langchain.sandboxTools`](../typescript/langchain-sandboxtools)

按会话启用的运行时返回异步工具，启用 TypeScript 或 JavaScript 时分别包含 `sandbox_ts` 或 `sandbox_js`。按 `{"code": "..."}` 传参，返回包含 `exit_code` 的 JSON 字符串。内部的工具函数由工厂返回，不能从模块直接导入。

<!-- api:langchain.sandbox_tools -->

函数 · `from best_sandbox.langchain import sandbox_tools` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/langchain.py#L13)

**方法索引**　[`sandbox_bash`](#langchain-sandbox-tools-sandbox-bash) · [`sandbox_python`](#langchain-sandbox-tools-sandbox-python) · [`sandbox_js`](#langchain-sandbox-tools-sandbox-js) · [`sandbox_ts`](#langchain-sandbox-tools-sandbox-ts)

## 参数与返回值

| [`langchain.sandbox_tools`](#langchain-sandbox-tools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandbox-tools-session" data-path="session" href="#langchain-sandbox-tools-session"><code>session</code></a><br><code class="api-type"><a href="./sandboxsession.html">SandboxSession</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="langchain-sandbox-tools-timeout" data-path="timeout" href="#langchain-sandbox-tools-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="langchain-sandbox-tools-max-output-bytes" data-path="max_output_bytes" href="#langchain-sandbox-tools-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |
| <a class="api-member" id="langchain-sandbox-tools-return" data-path="return" href="#langchain-sandbox-tools-return"><code>返回值</code></a><br><code class="api-type">list&#91;BaseTool&#93;</code><br><small>返回</small> | 按语言返回绑定到会话的 LangChain 工具。模型提交 code，调用结果为含执行状态的 JSON 文本。 |

## `sandbox_bash`

| [`langchain.sandbox_tools`](#langchain-sandbox-tools) · `sandbox_bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-bash" data-path="sandbox_bash" href="#langchain-sandbox-tools-sandbox-bash"><code>sandbox_bash()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Bash 脚本，返回 SandboxResult 的 JSON 文本。 |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-bash-code" data-path="sandbox_bash.code" href="#langchain-sandbox-tools-sandbox-bash-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

## `sandbox_python`

| [`langchain.sandbox_tools`](#langchain-sandbox-tools) · `sandbox_python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-python" data-path="sandbox_python" href="#langchain-sandbox-tools-sandbox-python"><code>sandbox_python()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Python 脚本，返回 SandboxResult 的 JSON 文本。 |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-python-code" data-path="sandbox_python.code" href="#langchain-sandbox-tools-sandbox-python-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

## `sandbox_js`

| [`langchain.sandbox_tools`](#langchain-sandbox-tools) · `sandbox_js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-js" data-path="sandbox_js" href="#langchain-sandbox-tools-sandbox-js"><code>sandbox_js()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Node.js ES 模块，返回 SandboxResult 的 JSON 文本。 |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-js-code" data-path="sandbox_js.code" href="#langchain-sandbox-tools-sandbox-js-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

## `sandbox_ts`

| [`langchain.sandbox_tools`](#langchain-sandbox-tools) · `sandbox_ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-ts" data-path="sandbox_ts" href="#langchain-sandbox-tools-sandbox-ts"><code>sandbox_ts()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 TypeScript 模块，返回 SandboxResult 的 JSON 文本。 |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-ts-code" data-path="sandbox_ts.code" href="#langchain-sandbox-tools-sandbox-ts-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

## 定义与源码注释

```python
def sandbox_tools(
    session: SandboxSession, *, timeout: float = 30, max_output_bytes: int = 65536
) -> list[BaseTool]:
    """Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run."""

    @tool
    async def sandbox_bash(code: str) -> str:
        """Run Bash in the sandbox. Write files under workspace/ and check exit_code."""
        ...

    @tool
    async def sandbox_python(code: str) -> str:
        """Run Python in the sandbox. Use relative paths under workspace/ and check exit_code."""
        ...

    @tool
    async def sandbox_js(code: str) -> str:
        """Run a Node.js ES module in the sandbox. Use workspace/ for files and check exit_code."""
        ...

    @tool
    async def sandbox_ts(code: str) -> str:
        """Run TypeScript with erasable types on Node.js in the sandbox. Use workspace/ for files and check exit_code."""
        ...
    ...
```

<!-- /api -->
