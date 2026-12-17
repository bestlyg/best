---
title: VolumeMounts · TypeScript API
pageClass: api-reference api-detail
---

# VolumeMounts {#volumemounts}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `VolumeMounts`](../python/volumemounts)

使用普通对象，例如 `{"/input": volume}`。每个键是唯一的顶层路径，每个值是一个 [Volume](./volume)。用 `Sandbox.create` 共享输入，用 `spawn` 追加任务输入或指定工作区。详见[挂载规则与示例](../../volumes/vfs#bindings)。

<!-- api:VolumeMounts -->

类型 · `import type { VolumeMounts } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L139)

## 成员与类型

| [`VolumeMounts`](#volumemounts) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumemounts-value" data-path="value" href="#volumemounts-value"><code>VolumeMounts</code></a><br><code class="api-type">Readonly&lt;Record&lt;&#96;/${string}&#96;, <a href="./volume">Volume</a>&gt;&gt;</code><br><small>类型</small> | 键是 /input 这样的单层逻辑绝对路径，值是 Volume 实例。SDK 复制路径绑定，继续使用原卷对象。只能在 spawn 时绑定 /workspace 工作区卷。/tmp 由 Runner 管理，不可挂载。 |

## 定义与源码注释

```ts
/** A top-level absolute path per volume. The SDK copies the mapping and shares the volume instances. */
export type VolumeMounts = Readonly<Record<`/${string}`, Volume>>;
```

<!-- /api -->
