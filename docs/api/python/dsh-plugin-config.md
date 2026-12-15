---
title: dsh.plugin_config · Python API
pageClass: api-reference api-detail
---

# dsh.plugin_config {#dsh-plugin-config}

[Python API](../python) · [DeepSeek Harness](../python#deepseek-harness)

生成 DSH 插件配置字典。默认使用当前 Python 解释器，服务名限 1 至 32 个 ASCII 字母、数字、下划线或短横线。命令行可使用 `--plugin-config` 输出相同配置。

<!-- api:dsh.plugin_config -->

函数 · `from best_sandbox.dsh import plugin_config` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/dsh.py#L76)

## 参数与返回值

| [`dsh.plugin_config`](#dsh-plugin-config) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-plugin-config-server-name" data-path="server_name" href="#dsh-plugin-config-server-name"><code>server_name</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'best'`</small> | 服务标识，限 1 到 32 个 ASCII 字母、数字、连字符或下划线。 |
| <a class="api-member" id="dsh-plugin-config-python" data-path="python" href="#dsh-plugin-config-python"><code>python</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `sys.executable`</small> | 启动 stdio 子进程的 Python 可执行路径。解释器环境需已安装 DSH 适配所需依赖。 |
| <a class="api-member" id="dsh-plugin-config-return" data-path="return" href="#dsh-plugin-config-return"><code>返回值</code></a><br><code class="api-type">dict</code><br><small>返回</small> | 可写入 DSH 插件列表的一条配置，返回时尚未启动进程。 |
| <a class="api-member" id="dsh-plugin-config-return-id" data-path="return.id" href="#dsh-plugin-config-return-id"><code>返回值.<wbr>id</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 插件实例 ID，由 mcp- 加服务标识组成。 |
| <a class="api-member" id="dsh-plugin-config-return-name" data-path="return.name" href="#dsh-plugin-config-return-name"><code>返回值.<wbr>name</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 固定为 @deepseek-ai/dsh-mcp-client，指定 MCP 客户端插件。 |
| <a class="api-member" id="dsh-plugin-config-return-config" data-path="return.config" href="#dsh-plugin-config-return-config"><code>返回值.<wbr>config</code></a><br><code class="api-type">dict</code><br><small>字段 · 必填 · 调用约定</small> | 交给插件的服务启动配置。 |
| <a class="api-member" id="dsh-plugin-config-return-config-servername" data-path="return.config.serverName" href="#dsh-plugin-config-return-config-servername"><code>返回值.<wbr>config.<wbr>serverName</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | MCP 服务标识，取自 server_name。 |
| <a class="api-member" id="dsh-plugin-config-return-config-transport" data-path="return.config.transport" href="#dsh-plugin-config-return-config-transport"><code>返回值.<wbr>config.<wbr>transport</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 固定使用 stdio，独立进程通过标准输入输出通信。 |
| <a class="api-member" id="dsh-plugin-config-return-config-command" data-path="return.config.command" href="#dsh-plugin-config-return-config-command"><code>返回值.<wbr>config.<wbr>command</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 启动服务的 Python 解释器路径。 |
| <a class="api-member" id="dsh-plugin-config-return-config-args" data-path="return.config.args" href="#dsh-plugin-config-return-config-args"><code>返回值.<wbr>config.<wbr>args</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 固定为 -m 和 best_sandbox.dsh 两个参数。 |
| <a class="api-member" id="dsh-plugin-config-return-config-failonstartuperror" data-path="return.config.failOnStartupError" href="#dsh-plugin-config-return-config-failonstartuperror"><code>返回值.<wbr>config.<wbr>failOnStartupError</code></a><br><code class="api-type">bool</code><br><small>字段 · 必填 · 调用约定</small> | 固定为 True，服务启动失败时报告插件初始化失败。 |

## 定义与源码注释

```python
def plugin_config(*, server_name: str = "best", python: str = sys.executable) -> dict:
    """Return a DSH plugin entry for an isolated Python stdio server."""
    ...
```

<!-- /api -->
