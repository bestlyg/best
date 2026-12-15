---
title: piagent.attachSandboxTools · TypeScript API
pageClass: api-reference api-detail
---

# piagent.attachSandboxTools {#piagent-attachsandboxtools}

[TypeScript API](../typescript) · [Pi Agent](../typescript#pi-agent) · [Python 的 `piagent.attach_sandbox_tools`](../python/piagent-attach-sandbox-tools)

向已有 Agent 注册会话工具，重名时抛错。返回的函数只撤销这次注册，调用者还需关闭会话。

<!-- api:piagent.attachSandboxTools -->

函数 · `import { attachSandboxTools } from "best-sandbox/piagent"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/piagent.mts#L31)

## 参数与返回值

| [`piagent.attachSandboxTools`](#piagent-attachsandboxtools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="piagent-attachsandboxtools-agent" data-path="agent" href="#piagent-attachsandboxtools-agent"><code>agent</code></a><br><code class="api-type">Pick&lt;Agent, "state"&gt;</code><br><small>参数 · 必填</small> | 要扩展的 Pi Agent。保留已有工具，注册前会检查同名冲突。 |
| <a class="api-member" id="piagent-attachsandboxtools-session" data-path="session" href="#piagent-attachsandboxtools-session"><code>session</code></a><br><code class="api-type"><a href="./runner.html">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="piagent-attachsandboxtools-options" data-path="options" href="#piagent-attachsandboxtools-options"><code>options</code></a><br><code class="api-type"><a href="./tooloptions.html">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="piagent-attachsandboxtools-return" data-path="return" href="#piagent-attachsandboxtools-return"><code>返回值</code></a><br><code class="api-type">() =&gt; void</code><br><small>返回</small> | 返回本次注册对应的卸载函数。Agent 后续新增的其他工具会保留。 |
| <a class="api-member" id="piagent-attachsandboxtools-return-return" data-path="return.return" href="#piagent-attachsandboxtools-return-return"><code>返回值.<wbr>return</code></a><br><code class="api-type">void</code><br><small>返回</small> | 移除本次注册的对象，保持会话打开。 |

## 定义与源码注释

```ts
/** Attach tools to an existing Pi agent. The disposer only removes this registration. */
export declare function attachSandboxTools(
  agent: Pick<Agent, "state">,
  session: Runner,
  options?: ToolOptions,
): () => void;
```

<!-- /api -->
