---
title: SandboxOptions · TypeScript API
pageClass: api-reference api-detail
---

# SandboxOptions {#sandboxoptions}

[TypeScript API](../typescript) · [入口与会话](../typescript#入口与会话)

`Sandbox.create` 的参数。`T` 表示[宿主服务](../../plugins/service)注册表。共享的挂载、命令、服务和权限来自 [SharedSandboxOptions](./sharedsandboxoptions)。通过 `plugins` 注册[生命周期插件](../../plugins/plugin)，接收只读事件。

<!-- api:SandboxOptions -->

类型 · `import type { SandboxOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L82)

## 成员与类型

| [`SandboxOptions`](#sandboxoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxoptions-env" data-path="env" href="#sandboxoptions-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandboxoptions-mounts" data-path="mounts" href="#sandboxoptions-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a></code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandboxoptions-vfs" data-path="vfs" href="#sandboxoptions-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a></code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。含工作区卷的视图只能传给 spawn。 |
| <a class="api-member" id="sandboxoptions-commands" data-path="commands" href="#sandboxoptions-commands"><code>commands</code></a><br><code class="api-type"><a href="./command">Command</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandboxoptions-services" data-path="services" href="#sandboxoptions-services"><code>services</code></a><br><code class="api-type">T &amp; <a href="./sandboxservices">SandboxServices</a></code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sandboxoptions-permissions" data-path="permissions" href="#sandboxoptions-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpolicy">SandboxPolicy</a></code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |
| <a class="api-member" id="sandboxoptions-t" data-path="T" href="#sandboxoptions-t"><code>T</code></a><br><code class="api-type"><a href="./sandboxservices">SandboxServices</a></code><br><small>泛型约束 · 默认 `SandboxServices`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandboxoptions-runtimes" data-path="runtimes" href="#sandboxoptions-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="./runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>字段 · 可选</small> | 按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。 |
| <a class="api-member" id="sandboxoptions-limits" data-path="limits" href="#sandboxoptions-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>字段 · 可选</small> | 宿主指定的资源上限，调用参数只能收紧。 |
| <a class="api-member" id="sandboxoptions-lifecycle" data-path="lifecycle" href="#sandboxoptions-lifecycle"><code>lifecycle</code></a><br><code class="api-type"><a href="./sandboxlifecycle">SandboxLifecycle</a></code><br><small>字段 · 可选</small> | 会话空闲期限、最长寿命和清理间隔。默认分别为 900、3600 和 60 秒。与已加载的 lifecycle 配置互斥。 |
| <a class="api-member" id="sandboxoptions-workspacepath" data-path="workspacePath" href="#sandboxoptions-workspacepath"><code>workspacePath</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="sandboxoptions-temppath" data-path="tempPath" href="#sandboxoptions-temppath"><code>tempPath</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |
| <a class="api-member" id="sandboxoptions-workspacemode" data-path="workspaceMode" href="#sandboxoptions-workspacemode"><code>workspaceMode</code></a><br><code class="api-type">"sync" &#124; "incremental"</code><br><small>字段 · 可选</small> | 私有工作区的传输方式。默认 sync 内联，incremental 用摘要和分块传输。 |
| <a class="api-member" id="sandboxoptions-workspacecommit" data-path="workspaceCommit" href="#sandboxoptions-workspacecommit"><code>workspaceCommit</code></a><br><code class="api-type">"success" &#124; "completed" &#124; "manual"</code><br><small>字段 · 可选</small> | 暂存卷提交策略。默认 success，completed 接受完整的非零退出结果，manual 由宿主决定。 |
| <a class="api-member" id="sandboxoptions-backend" data-path="backend" href="#sandboxoptions-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>字段 · 可选</small> | 计算提供方。默认按平台选择，首次需要执行脚本时才打开句柄。 |
| <a class="api-member" id="sandboxoptions-identity" data-path="identity" href="#sandboxoptions-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity">SandboxIdentity</a> &#124; string</code><br><small>字段 · 可选</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandboxoptions-plugins" data-path="plugins" href="#sandboxoptions-plugins"><code>plugins</code></a><br><code class="api-type">readonly <a href="./sandboxplugin">SandboxPlugin</a>&#91;&#93;</code><br><small>字段 · 可选</small> | 按声明顺序接收所有会话的事件，默认空。每个插件先调用通用钩子，再调用相应的专用钩子。 |

## 定义与源码注释

```ts
/** Trusted identity, shared mounts and instrumentation for one isolation key. */
export type SandboxOptions<T extends SandboxServices = SandboxServices> =
  SharedSandboxOptions<T> & {
    /** Ordered SDK entry points. Defaults to Bash and TypeScript. */
    runtimes?: readonly RuntimeKind[];
    limits?: ResourceLimits;
    lifecycle?: SandboxLifecycle;
    workspacePath?: string;
    tempPath?: string;
    workspaceMode?: "sync" | "incremental";
    workspaceCommit?: "success" | "completed" | "manual";
    backend?: SandboxBackend;
    identity?: SandboxIdentity | string;
    plugins?: readonly SandboxPlugin[];
  };
```

<!-- /api -->
