---
title: SandboxSpawnOptions · TypeScript API
pageClass: api-reference api-detail
---

# SandboxSpawnOptions {#sandboxspawnoptions}

[TypeScript API](../typescript) · [入口与会话](../typescript#入口与会话)

`spawn` 的会话级选项。默认随机生成逻辑会话编号和执行编号。`deferCompute` 默认开启，设为 `false` 会在打开会话时分配计算资源。本次会话可追加挂载、命令和服务，并收紧权限。

<!-- api:SandboxSpawnOptions -->

类型 · `import type { SandboxSpawnOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L83)

## 成员与类型

| [`SandboxSpawnOptions`](#sandboxspawnoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxspawnoptions-env" data-path="env" href="#sandboxspawnoptions-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandboxspawnoptions-mounts" data-path="mounts" href="#sandboxspawnoptions-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts.html">VolumeMounts</a></code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 本轮追加的路径到卷的映射。可在此指定 /workspace，省略时自动创建独立可写内存卷。 |
| <a class="api-member" id="sandboxspawnoptions-vfs" data-path="vfs" href="#sandboxspawnoptions-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem.html">VirtualFileSystem</a></code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。含 /workspace 的视图只能传给 spawn。 |
| <a class="api-member" id="sandboxspawnoptions-commands" data-path="commands" href="#sandboxspawnoptions-commands"><code>commands</code></a><br><code class="api-type"><a href="./command.html">Command</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 追加本轮命令，不能与已有命令重名。关闭会话时失效。 |
| <a class="api-member" id="sandboxspawnoptions-services" data-path="services" href="#sandboxspawnoptions-services"><code>services</code></a><br><code class="api-type">T &amp; <a href="./sandboxservices.html">SandboxServices</a></code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 本轮可调用的宿主服务。同名项覆盖 Sandbox 上的默认服务。 |
| <a class="api-member" id="sandboxspawnoptions-permissions" data-path="permissions" href="#sandboxspawnoptions-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpolicy.html">SandboxPolicy</a></code><br><small>字段 · 可选 · 来自 [SharedSandboxOptions](./sharedsandboxoptions)</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |
| <a class="api-member" id="sandboxspawnoptions-t" data-path="T" href="#sandboxspawnoptions-t"><code>T</code></a><br><code class="api-type"><a href="./sandboxservices.html">SandboxServices</a></code><br><small>泛型约束 · 默认 `SandboxServices`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandboxspawnoptions-sessionid" data-path="sessionId" href="#sandboxspawnoptions-sessionid"><code>sessionId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 逻辑会话编号，省略时自动生成。复用编号只会复用存储路径，不会共享默认内存卷。 |
| <a class="api-member" id="sandboxspawnoptions-executionid" data-path="executionId" href="#sandboxspawnoptions-executionid"><code>executionId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 本轮执行编号，省略时自动生成。它参与快照路径计算，与单次脚本调用 ID 分开。 |
| <a class="api-member" id="sandboxspawnoptions-defercompute" data-path="deferCompute" href="#sandboxspawnoptions-defercompute"><code>deferCompute</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 默认延迟到首次脚本调用才分配计算资源。关闭延迟时，打开会话就会连接后端。 |

## 定义与源码注释

```ts
/** Additional capabilities and restrictions scoped to a single execution session. */
export type SandboxSpawnOptions<
  T extends SandboxServices = SandboxServices,
> = SharedSandboxOptions<T> & {
  /** Group storage across runs. Each spawn still opens a fresh handle and default workspace. */
  sessionId?: string;
  executionId?: string;
  deferCompute?: boolean;
};
```

<!-- /api -->
