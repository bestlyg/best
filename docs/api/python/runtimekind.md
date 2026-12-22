---
title: RuntimeKind · Python API
pageClass: api-reference api-detail
---

# RuntimeKind {#runtimekind}

[Python API](../python) · [脚本运行时](../python#脚本运行时)

统一执行入口 `session.run(kind, code)` 接受的语言标识，也是 `session.runtimes` 中的元素类型。Python 默认启用 `bash` 和 `python`，[`ts`](../../concepts/execution#typescript) 和 [`js`](../../concepts/execution#javascript) 按需开启。

<!-- api:RuntimeKind -->

类型 · `from best_sandbox import RuntimeKind` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/runtimes.py#L6)

## 成员与类型

| [`RuntimeKind`](#runtimekind) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runtimekind-value" data-path="value" href="#runtimekind-value"><code>RuntimeKind</code></a><br><code class="api-type">Literal&#91;'bash', 'python', 'js', 'ts'&#93;</code><br><small>类型</small> | 用于 runtimes 列表、run 和工具绑定的脚本语言标识。 |
| <a class="api-member" id="runtimekind-bash" data-path="bash" href="#runtimekind-bash"><code>bash</code></a><br><code class="api-type">'bash'</code><br><small>取值</small> | 非交互式 Bash 脚本。两个 SDK 默认启用。 |
| <a class="api-member" id="runtimekind-python" data-path="python" href="#runtimekind-python"><code>python</code></a><br><code class="api-type">'python'</code><br><small>取值</small> | 隔离模式下的 Python 3 脚本。Python SDK 默认启用。 |
| <a class="api-member" id="runtimekind-js" data-path="js" href="#runtimekind-js"><code>js</code></a><br><code class="api-type">'js'</code><br><small>取值</small> | Node.js JavaScript ES 模块，需显式启用。 |
| <a class="api-member" id="runtimekind-ts" data-path="ts" href="#runtimekind-ts"><code>ts</code></a><br><code class="api-type">'ts'</code><br><small>取值</small> | Node.js 原生 TypeScript 模块。Node SDK 默认启用。 |

## 定义与源码注释

```python
RuntimeKind: TypeAlias = Literal['bash', 'python', 'js', 'ts']
```

<!-- /api -->
