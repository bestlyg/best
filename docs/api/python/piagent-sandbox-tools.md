---
title: piagent.sandbox_tools · Python API
pageClass: api-reference api-detail
---

# piagent.sandbox_tools {#piagent-sandbox-tools}

[Python API](../python) · [Pi Agent](../python#pi-agent) · [TypeScript 的 `piagent.sandboxTools`](../typescript/piagent-sandboxtools)

为每个启用的运行时返回一个 `AgentTool` 对象，传入 Pi 的调用 ID，支持取消事件。成功时从 `details` 读取结果，非零退出抛出包含执行结果的异常。

<!-- api:piagent.sandbox_tools -->

函数 · `from best_sandbox.piagent import sandbox_tools` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/piagent.py#L20)

## 参数与返回值

| [`piagent.sandbox_tools`](#piagent-sandbox-tools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="piagent-sandbox-tools-session" data-path="session" href="#piagent-sandbox-tools-session"><code>session</code></a><br><code class="api-type"><a href="./sandboxsession.html">SandboxSession</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="piagent-sandbox-tools-timeout" data-path="timeout" href="#piagent-sandbox-tools-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="piagent-sandbox-tools-max-output-bytes" data-path="max_output_bytes" href="#piagent-sandbox-tools-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |
| <a class="api-member" id="piagent-sandbox-tools-return" data-path="return" href="#piagent-sandbox-tools-return"><code>返回值</code></a><br><code class="api-type">list&#91;AgentTool&#93;</code><br><small>返回</small> | 按语言返回 Pi 工具。输入只有 code，成功时 content 包含 JSON 文本，details 保存结构化执行结果。 |

## 定义与源码注释

```python
def sandbox_tools(
    session: SandboxSession, *, timeout: float = 30, max_output_bytes: int = 65536
) -> list[AgentTool]:
    """Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run."""
    ...
```

<!-- /api -->
