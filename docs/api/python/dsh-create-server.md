---
title: dsh.create_server · Python API
pageClass: api-reference api-detail
---

# dsh.create_server {#dsh-create-server}

[Python API](../python) · [DeepSeek Harness](../python#deepseek-harness)

创建 FastMCP 对象。调用 `.run(transport="stdio")` 开始服务。`factory` 在创建服务器时构造 Sandbox 并确定工具列表，服务启动后再打开会话，一次服务进程中的工具共享一个会话。工具的 `ctx` 由 MCP 注入。

<!-- api:dsh.create_server -->

函数 · `from best_sandbox.dsh import create_server` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/dsh.py#L14)

**方法索引**　[`sandbox_bash`](#dsh-create-server-sandbox-bash) · [`sandbox_python`](#dsh-create-server-sandbox-python) · [`sandbox_js`](#dsh-create-server-sandbox-js) · [`sandbox_ts`](#dsh-create-server-sandbox-ts)

## 参数与返回值

| [`dsh.create_server`](#dsh-create-server) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-create-server-factory" data-path="factory" href="#dsh-create-server-factory"><code>factory</code></a><br><code class="api-type">Callable&#91;&#91;&#93;, <a href="./sandbox.html">Sandbox</a>&#93;</code><br><small>参数 · 可选 · 默认 `Sandbox.create`</small> | 无参同步工厂。创建服务时调用一次以确定工具列表，进入 stdio 生命周期时才打开会话。 |
| <a class="api-member" id="dsh-create-server-timeout" data-path="timeout" href="#dsh-create-server-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="dsh-create-server-max-output-bytes" data-path="max_output_bytes" href="#dsh-create-server-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |
| <a class="api-member" id="dsh-create-server-return" data-path="return" href="#dsh-create-server-return"><code>返回值</code></a><br><code class="api-type">FastMCP</code><br><small>返回</small> | 带已注册工具的 FastMCP 服务。进程退出时关闭私有会话和对应的 Sandbox。 |

## `sandbox_bash`

| [`dsh.create_server`](#dsh-create-server) · `sandbox_bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-create-server-sandbox-bash" data-path="sandbox_bash" href="#dsh-create-server-sandbox-bash"><code>sandbox_bash()</code></a><br><code class="api-type">dict&#91;str, str &#124; int &#124; bool&#93;</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Bash 脚本，返回 SandboxResult 的字段字典。 |
| <a class="api-member" id="dsh-create-server-sandbox-bash-code" data-path="sandbox_bash.code" href="#dsh-create-server-sandbox-bash-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |
| <a class="api-member" id="dsh-create-server-sandbox-bash-ctx" data-path="sandbox_bash.ctx" href="#dsh-create-server-sandbox-bash-ctx"><code>ctx</code></a><br><code class="api-type">Context</code><br><small>参数 · 必填</small> | FastMCP 注入的请求上下文，用它取得该进程的私有会话。 |

## `sandbox_python`

| [`dsh.create_server`](#dsh-create-server) · `sandbox_python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-create-server-sandbox-python" data-path="sandbox_python" href="#dsh-create-server-sandbox-python"><code>sandbox_python()</code></a><br><code class="api-type">dict&#91;str, str &#124; int &#124; bool&#93;</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Python 脚本，返回 SandboxResult 的字段字典。 |
| <a class="api-member" id="dsh-create-server-sandbox-python-code" data-path="sandbox_python.code" href="#dsh-create-server-sandbox-python-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |
| <a class="api-member" id="dsh-create-server-sandbox-python-ctx" data-path="sandbox_python.ctx" href="#dsh-create-server-sandbox-python-ctx"><code>ctx</code></a><br><code class="api-type">Context</code><br><small>参数 · 必填</small> | FastMCP 注入的请求上下文，用它取得该进程的私有会话。 |

## `sandbox_js`

| [`dsh.create_server`](#dsh-create-server) · `sandbox_js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-create-server-sandbox-js" data-path="sandbox_js" href="#dsh-create-server-sandbox-js"><code>sandbox_js()</code></a><br><code class="api-type">dict&#91;str, str &#124; int &#124; bool&#93;</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Node.js ES 模块，返回 SandboxResult 的字段字典。 |
| <a class="api-member" id="dsh-create-server-sandbox-js-code" data-path="sandbox_js.code" href="#dsh-create-server-sandbox-js-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |
| <a class="api-member" id="dsh-create-server-sandbox-js-ctx" data-path="sandbox_js.ctx" href="#dsh-create-server-sandbox-js-ctx"><code>ctx</code></a><br><code class="api-type">Context</code><br><small>参数 · 必填</small> | FastMCP 注入的请求上下文，用它取得该进程的私有会话。 |

## `sandbox_ts`

| [`dsh.create_server`](#dsh-create-server) · `sandbox_ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-create-server-sandbox-ts" data-path="sandbox_ts" href="#dsh-create-server-sandbox-ts"><code>sandbox_ts()</code></a><br><code class="api-type">dict&#91;str, str &#124; int &#124; bool&#93;</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 TypeScript 模块，返回 SandboxResult 的字段字典。 |
| <a class="api-member" id="dsh-create-server-sandbox-ts-code" data-path="sandbox_ts.code" href="#dsh-create-server-sandbox-ts-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |
| <a class="api-member" id="dsh-create-server-sandbox-ts-ctx" data-path="sandbox_ts.ctx" href="#dsh-create-server-sandbox-ts-ctx"><code>ctx</code></a><br><code class="api-type">Context</code><br><small>参数 · 必填</small> | FastMCP 注入的请求上下文，用它取得该进程的私有会话。 |

## 定义与源码注释

```python
def create_server(
    factory: Callable[[], Sandbox] = Sandbox.create,
    *,
    timeout: float = 30,
    max_output_bytes: int = 65536,
) -> FastMCP:
    """Build the sandbox once to register enabled tools. Open its session during the stdio lifespan."""

    async def sandbox_bash(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run Bash in the sandbox. Write files under workspace/ and check exit_code."""
        ...

    async def sandbox_python(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run Python in the sandbox. Use relative paths under workspace/ and check exit_code."""
        ...

    async def sandbox_js(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run a Node.js ES module in the sandbox. Use workspace/ for files and check exit_code."""
        ...

    async def sandbox_ts(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run TypeScript with erasable types on Node.js in the sandbox. Use workspace/ for files and check exit_code."""
        ...
    ...
```

<!-- /api -->
