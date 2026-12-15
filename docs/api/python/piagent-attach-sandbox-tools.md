---
title: piagent.attach_sandbox_tools · Python API
pageClass: api-reference api-detail
---

# piagent.attach_sandbox_tools {#piagent-attach-sandbox-tools}

[Python API](../python) · [Pi Agent](../python#pi-agent) · [TypeScript 的 `piagent.attachSandboxTools`](../typescript/piagent-attachsandboxtools)

使用 `with` 临时把会话工具挂到已有 Agent，进入时检查重名，退出时只移除本次新增的对象。会话生命周期由宿主管理。

<!-- api:piagent.attach_sandbox_tools -->

函数 · `from best_sandbox.piagent import attach_sandbox_tools` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/piagent.py#L78)

## 参数与返回值

| [`piagent.attach_sandbox_tools`](#piagent-attach-sandbox-tools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="piagent-attach-sandbox-tools-agent" data-path="agent" href="#piagent-attach-sandbox-tools-agent"><code>agent</code></a><br><code class="api-type">Agent</code><br><small>参数 · 必填</small> | 要扩展的 Pi Agent。保留已有工具，注册前会检查同名冲突。 |
| <a class="api-member" id="piagent-attach-sandbox-tools-session" data-path="session" href="#piagent-attach-sandbox-tools-session"><code>session</code></a><br><code class="api-type"><a href="./sandboxsession.html">SandboxSession</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="piagent-attach-sandbox-tools-timeout" data-path="timeout" href="#piagent-attach-sandbox-tools-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="piagent-attach-sandbox-tools-max-output-bytes" data-path="max_output_bytes" href="#piagent-attach-sandbox-tools-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |
| <a class="api-member" id="piagent-attach-sandbox-tools-return" data-path="return" href="#piagent-attach-sandbox-tools-return"><code>返回值</code></a><br><code class="api-type">ContextManager&#91;list&#91;AgentTool&#93;&#93;</code><br><small>返回 · 调用约定</small> | 用 with 取得本次注册的工具。退出时仅移除这批工具，保留其他注册。 |

## 定义与源码注释

```python
@contextmanager
def attach_sandbox_tools(
    agent: Agent,
    session: SandboxSession,
    *,
    timeout: float = 30,
    max_output_bytes: int = 65536,
):
    """Temporarily extend a Pi agent, preserving unrelated tools on entry and exit."""
    ...
```

<!-- /api -->
