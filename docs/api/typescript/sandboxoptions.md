---
title: SandboxOptions · TypeScript API
pageClass: api-reference api-detail
---

# SandboxOptions {#sandboxoptions}

[TypeScript API](../typescript) · [入口与会话](../typescript#入口与会话)

`Sandbox.create` 的参数。`T` 表示[宿主服务](../../plugins/service)注册表。共享的挂载、命令、服务和权限来自 [Shared](./shared)。`observer`、`plugins` 与 `logger` 只负责观测。

<!-- api:SandboxOptions -->

类型 · `import type { SandboxOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L54)

## 成员与类型

| [`SandboxOptions`](#sandboxoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxoptions-env" data-path="env" href="#sandboxoptions-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选 · 来自 [Shared](./shared)</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandboxoptions-mounts" data-path="mounts" href="#sandboxoptions-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./mounts.html">Mounts</a></code><br><small>字段 · 可选 · 来自 [Shared](./shared)</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandboxoptions-vfs" data-path="vfs" href="#sandboxoptions-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem.html">VirtualFileSystem</a></code><br><small>字段 · 可选 · 来自 [Shared](./shared)</small> | 复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。含 /workspace 的视图只能传给 spawn。 |
| <a class="api-member" id="sandboxoptions-commands" data-path="commands" href="#sandboxoptions-commands"><code>commands</code></a><br><code class="api-type"><a href="./command.html">Command</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [Shared](./shared)</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandboxoptions-services" data-path="services" href="#sandboxoptions-services"><code>services</code></a><br><code class="api-type">T &amp; <a href="./services.html">Services</a></code><br><small>字段 · 可选 · 来自 [Shared](./shared)</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sandboxoptions-permissions" data-path="permissions" href="#sandboxoptions-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./policy.html">Policy</a></code><br><small>字段 · 可选 · 来自 [Shared](./shared)</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |
| <a class="api-member" id="sandboxoptions-t" data-path="T" href="#sandboxoptions-t"><code>T</code></a><br><code class="api-type"><a href="./services.html">Services</a></code><br><small>泛型约束 · 默认 `Services`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandboxoptions-runtimes" data-path="runtimes" href="#sandboxoptions-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly (<a href="./runtimekind.html">RuntimeKind</a> &#124; <a href="./bashruntime.html">BashRuntime</a> &#124; <a href="./pythonruntime.html">PythonRuntime</a> &#124; <a href="./noderuntime.html">NodeRuntime</a>)&#91;&#93;</code><br><small>字段 · 可选</small> | 按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。 |
| <a class="api-member" id="sandboxoptions-backend" data-path="backend" href="#sandboxoptions-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend.html">SandboxBackend</a></code><br><small>字段 · 可选</small> | 计算提供方。默认按平台选择，首次需要执行脚本时才打开句柄。 |
| <a class="api-member" id="sandboxoptions-identity" data-path="identity" href="#sandboxoptions-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity.html">SandboxIdentity</a> &#124; string</code><br><small>字段 · 可选</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandboxoptions-observer" data-path="observer" href="#sandboxoptions-observer"><code>observer</code></a><br><code class="api-type"><a href="./observer.html">Observer</a></code><br><small>字段 · 可选</small> | 同步接收生命周期事件，默认不注册。处理器异常不会中断任务。 |
| <a class="api-member" id="sandboxoptions-logger" data-path="logger" href="#sandboxoptions-logger"><code>logger</code></a><br><code class="api-type"><a href="./logger.html">Logger</a></code><br><small>字段 · 可选</small> | 接收序列化的事件文本，默认关闭。避免将敏感数据放入调用编号。 |
| <a class="api-member" id="sandboxoptions-plugins" data-path="plugins" href="#sandboxoptions-plugins"><code>plugins</code></a><br><code class="api-type"><a href="./observer.html">Observer</a>&#91;&#93;</code><br><small>字段 · 可选</small> | 附加观测器列表，默认空。按传入顺序在主观测器之后执行。 |

## 定义与源码注释

```ts
/** Trusted identity, shared mounts and instrumentation for one isolation key. */
export type SandboxOptions<T extends Services = Services> = Shared<T> & {
  /** Ordered SDK entry points. Defaults to Bash and TypeScript. */
  runtimes?: readonly (
    RuntimeKind | BashRuntime | PythonRuntime | NodeRuntime
  )[];
  backend?: SandboxBackend;
  identity?: SandboxIdentity | string;
  observer?: Observer;
  logger?: Logger;
  plugins?: Observer[];
};
```

<!-- /api -->
