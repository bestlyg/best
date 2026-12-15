---
title: SharedSandboxOptions · TypeScript API
pageClass: api-reference api-detail
---

# SharedSandboxOptions {#sharedsandboxoptions}

[TypeScript API](../typescript) · [签名依赖](../typescript#签名依赖)

SandboxOptions 和 SandboxSpawnOptions 的公共字段。`env` 按名称合并并在 SDK 内保存只读副本。

<!-- api:SharedSandboxOptions -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L59)

## 成员与类型

| [`SharedSandboxOptions`](#sharedsandboxoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sharedsandboxoptions-t" data-path="T" href="#sharedsandboxoptions-t"><code>T</code></a><br><code class="api-type"><a href="./sandboxservices.html">SandboxServices</a></code><br><small>泛型约束</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sharedsandboxoptions-env" data-path="env" href="#sharedsandboxoptions-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sharedsandboxoptions-mounts" data-path="mounts" href="#sharedsandboxoptions-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts.html">VolumeMounts</a></code><br><small>字段 · 可选</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sharedsandboxoptions-vfs" data-path="vfs" href="#sharedsandboxoptions-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem.html">VirtualFileSystem</a></code><br><small>字段 · 可选</small> | 复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。含 /workspace 的视图只能传给 spawn。 |
| <a class="api-member" id="sharedsandboxoptions-commands" data-path="commands" href="#sharedsandboxoptions-commands"><code>commands</code></a><br><code class="api-type"><a href="./command.html">Command</a>&#91;&#93;</code><br><small>字段 · 可选</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sharedsandboxoptions-services" data-path="services" href="#sharedsandboxoptions-services"><code>services</code></a><br><code class="api-type">T &amp; <a href="./sandboxservices.html">SandboxServices</a></code><br><small>字段 · 可选</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sharedsandboxoptions-permissions" data-path="permissions" href="#sharedsandboxoptions-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpolicy.html">SandboxPolicy</a></code><br><small>字段 · 可选</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |

## 定义与源码注释

```ts
type SharedSandboxOptions<T extends SandboxServices> = {
  /** Explicit, script-readable variables. Never pass host credentials. */
  env?: Readonly<Record<string, string>>;
  /** Bind shared inputs at creation and a private /workspace at spawn. */
  mounts?: VolumeMounts;
  vfs?: VirtualFileSystem;
  commands?: Command[];
  services?: T & SandboxServices;
  permissions?: SandboxPolicy;
};
```

<!-- /api -->
