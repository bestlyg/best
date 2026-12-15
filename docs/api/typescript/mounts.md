---
title: Mounts · TypeScript API
pageClass: api-reference api-detail
---

# Mounts {#mounts}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `Mounts`](../python/mounts)

使用普通对象，例如 `{"/input": volume}`。每个键是唯一的顶层路径，每个值是一个 [Volume](./volume)。用 `Sandbox.create` 共享输入，用 `spawn` 追加任务输入或指定工作区。详见[挂载规则与示例](../../volumes/vfs#bindings)。

<!-- api:Mounts -->

类型 · `import type { Mounts } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L116)

## 成员与类型

| [`Mounts`](#mounts) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="mounts-value" data-path="value" href="#mounts-value"><code>Mounts</code></a><br><code class="api-type">Readonly&lt;Record&lt;&#96;/${string}&#96;, <a href="./volume.html">Volume</a>&gt;&gt;</code><br><small>类型</small> | 键是 /input 这样的单层逻辑绝对路径，值是 Volume 实例。SDK 复制路径绑定，继续使用原卷对象。/workspace 只能在 spawn 时交给沙箱。 |

## 定义与源码注释

```ts
/** A top-level absolute path per volume. The SDK copies the mapping and shares the volume instances. */
export type Mounts = Readonly<Record<`/${string}`, Volume>>;
```

<!-- /api -->
