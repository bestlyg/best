---
title: VolumeCapabilities · TypeScript API
pageClass: api-reference api-detail
---

# VolumeCapabilities {#volumecapabilities}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `VolumeCapabilities`](../python/volumecapabilities)

声明卷允许的[八种操作](../../volumes/capabilities)。默认只允许读和列目录。创建、覆盖、删除、改名及目录操作分别授权，允许覆盖已有文件不会自动允许创建。 `readOnly()` 与 `readWrite()` 是常用预设。

<!-- api:VolumeCapabilities -->

类 · `import { VolumeCapabilities } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L49)

## 成员与类型

| [`VolumeCapabilities`](#volumecapabilities) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-read" data-path="read" href="#volumecapabilities-read"><code>read</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 读取已有文件的内容。默认开启。 |
| <a class="api-member" id="volumecapabilities-listdir" data-path="listDir" href="#volumecapabilities-listdir"><code>listDir</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 列举目录的直接子项。默认开启，关闭后也会影响同步快照的生成。 |
| <a class="api-member" id="volumecapabilities-write" data-path="write" href="#volumecapabilities-write"><code>write</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 覆盖已有文件，提交时需提供读取时的版本。默认关闭。 |
| <a class="api-member" id="volumecapabilities-create" data-path="create" href="#volumecapabilities-create"><code>create</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 新建文件。与覆盖已有文件的权限分开，默认关闭。 |
| <a class="api-member" id="volumecapabilities-delete" data-path="delete" href="#volumecapabilities-delete"><code>delete</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 删除已有文件。移除目录需要单独的 rmdir 权限，默认关闭。 |
| <a class="api-member" id="volumecapabilities-mkdir" data-path="mkdir" href="#volumecapabilities-mkdir"><code>mkdir</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 在已有目录下创建子目录，默认关闭。 |
| <a class="api-member" id="volumecapabilities-rmdir" data-path="rmdir" href="#volumecapabilities-rmdir"><code>rmdir</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 移除空目录，默认关闭。 |
| <a class="api-member" id="volumecapabilities-rename" data-path="rename" href="#volumecapabilities-rename"><code>rename</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 在同一个卷内更改路径。不能跨挂载移动，默认关闭。 |
| <a class="api-member" id="volumecapabilities-writable" data-path="writable" href="#volumecapabilities-writable"><code>writable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 六种修改权限中任意一种为真就返回真。不能据此推断某个具体操作已获准。 |

## `constructor`

| [`VolumeCapabilities`](#volumecapabilities) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-constructor" data-path="constructor" href="#volumecapabilities-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./volumecapabilities.html">VolumeCapabilities</a></code><br><small>构造</small> | 在默认只读能力上逐项启用或关闭操作。 |
| <a class="api-member" id="volumecapabilities-constructor-options" data-path="constructor.options" href="#volumecapabilities-constructor-options"><code>options</code></a><br><code class="api-type">Partial&lt;Record&lt;<a href="./volumecapability.html">VolumeCapability</a>, boolean&gt;&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 按操作名称传入布尔值，只覆盖提供的项。未知名称和非布尔值会被拒绝。 |

## `readOnly`

| [`VolumeCapabilities`](#volumecapabilities) · `readOnly` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-readonly" data-path="readOnly" href="#volumecapabilities-readonly"><code>readOnly()</code></a><br><code class="api-type"><a href="./volumecapabilities.html">VolumeCapabilities</a></code><br><small>静态 · 方法返回</small> | 生成只允许读取与列目录的能力对象。 |

## `readWrite`

| [`VolumeCapabilities`](#volumecapabilities) · `readWrite` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-readwrite" data-path="readWrite" href="#volumecapabilities-readwrite"><code>readWrite()</code></a><br><code class="api-type"><a href="./volumecapabilities.html">VolumeCapabilities</a></code><br><small>静态 · 方法返回</small> | 生成八项操作全部开启的能力对象。 |

## 定义与源码注释

```ts
/** Operations the volume permits before session restrictions. The default permits only reading and listing. */
export declare class VolumeCapabilities {
  readonly read: boolean;
  readonly listDir: boolean;
  readonly write: boolean;
  readonly create: boolean;
  readonly delete: boolean;
  readonly mkdir: boolean;
  readonly rmdir: boolean;
  readonly rename: boolean;
  constructor(options?: Partial<Record<VolumeCapability, boolean>>);
  static readOnly(): VolumeCapabilities;
  static readWrite(): VolumeCapabilities;
  get writable(): boolean;
}
```

<!-- /api -->
