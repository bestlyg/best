---
title: langchain.SandboxMiddleware · Python API
pageClass: api-reference api-detail
---

# langchain.SandboxMiddleware {#langchain-sandboxmiddleware}

[Python API](../python) · [LangChain](../python#langchain)

把已打开的会话传给中间件，再加入 `create_agent` 的 `middleware`。用 `ainvoke` 运行。中间件为当前请求补充工作区说明，调用者负责关闭会话。

<!-- api:langchain.SandboxMiddleware -->

类 · `from best_sandbox.langchain import SandboxMiddleware` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/langchain.py#L59)

## 成员与类型

| [`langchain.SandboxMiddleware`](#langchain-sandboxmiddleware) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandboxmiddleware-tools" data-path="tools" href="#langchain-sandboxmiddleware-tools"><code>tools</code></a><br><code class="api-type">list&#91;BaseTool&#93;</code><br><small>属性 · 调用约定</small> | 暴露给 Agent 的工具实例，顺序和名称取决于会话启用的语言。 |

## `__init__`

| [`langchain.SandboxMiddleware`](#langchain-sandboxmiddleware) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandboxmiddleware-init" data-path="__init__" href="#langchain-sandboxmiddleware-init"><code>__init__()</code></a><br><code class="api-type">SandboxMiddleware</code><br><small>构造</small> | 为当前会话创建一组工具，并在模型请求期间按需补充工作区指引。 |
| <a class="api-member" id="langchain-sandboxmiddleware-init-session" data-path="__init__.session" href="#langchain-sandboxmiddleware-init-session"><code>session</code></a><br><code class="api-type"><a href="./sandboxsession.html">SandboxSession</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="langchain-sandboxmiddleware-init-timeout" data-path="__init__.timeout" href="#langchain-sandboxmiddleware-init-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="langchain-sandboxmiddleware-init-max-output-bytes" data-path="__init__.max_output_bytes" href="#langchain-sandboxmiddleware-init-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |

## `awrap_model_call`

| [`langchain.SandboxMiddleware`](#langchain-sandboxmiddleware) · `awrap_model_call` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandboxmiddleware-awrap-model-call" data-path="awrap_model_call" href="#langchain-sandboxmiddleware-awrap-model-call"><code>awrap_model_call()</code></a><br><code class="api-type">ModelResponse</code><br><small>async · 方法返回 · 调用约定</small> | 本轮包含沙盒工具时保留原系统消息并追加工作区说明，返回下游模型调用结果。 |
| <a class="api-member" id="langchain-sandboxmiddleware-awrap-model-call-request" data-path="awrap_model_call.request" href="#langchain-sandboxmiddleware-awrap-model-call-request"><code>request</code></a><br><code class="api-type">ModelRequest</code><br><small>参数 · 必填</small> | 本次模型请求，包含实际开放的工具及可选系统消息。 |
| <a class="api-member" id="langchain-sandboxmiddleware-awrap-model-call-handler" data-path="awrap_model_call.handler" href="#langchain-sandboxmiddleware-awrap-model-call-handler"><code>handler</code></a><br><code class="api-type">Callable&#91;&#91;ModelRequest&#93;, Awaitable&#91;ModelResponse&#93;&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 接收处理后的请求并异步调用后续中间件或模型。 |

## 定义与源码注释

```python
class SandboxMiddleware(AgentMiddleware):
    """Provide session-bound tools and workspace guidance to a LangChain agent.

    Create one middleware per agent session. The caller owns session lifetime,
    including cleanup when graph execution is interrupted or raises.
    """
    def __init__(
        self,
        session: SandboxSession,
        *,
        timeout: float = 30,
        max_output_bytes: int = 65536,
    ): ...

    async def awrap_model_call(self, request: ModelRequest, handler):
        """Keep existing instructions and append guidance only for this model request."""
        ...
```

<!-- /api -->
