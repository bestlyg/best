---
title: VolumeCapability · TypeScript API
pageClass: api-reference api-detail
---

# VolumeCapability {#volumecapability}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件)

单项文件操作的字符串联合类型，构造 [VolumeCapabilities](./volumecapabilities) 时用作选项键名。例如 `"write"` 允许更新已有文件，创建新文件还需 `"create"`。

<!-- api:VolumeCapability -->

类型 · `import type { VolumeCapability } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/volumes.mts#L42)

## 成员与类型

| [`VolumeCapability`](#volumecapability) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapability-value" data-path="value" href="#volumecapability-value"><code>VolumeCapability</code></a><br><code class="api-type">"read" &#124; "listDir" &#124; "create" &#124; "write" &#124; "delete" &#124; "rename" &#124; "mkdir" &#124; "rmdir"</code><br><small>类型</small> | 一个卷操作的字面量名称。可用在 VolumeCapabilities 的构造选项中。 |
| <a class="api-member" id="volumecapability-read" data-path="read" href="#volumecapability-read"><code>read</code></a><br><code class="api-type">"read"</code><br><small>取值</small> | 读取已有文件的内容。默认开启。 |
| <a class="api-member" id="volumecapability-listdir" data-path="listDir" href="#volumecapability-listdir"><code>listDir</code></a><br><code class="api-type">"listDir"</code><br><small>取值</small> | 列举目录的直接子项。默认开启，关闭后也会影响同步快照的生成。 |
| <a class="api-member" id="volumecapability-create" data-path="create" href="#volumecapability-create"><code>create</code></a><br><code class="api-type">"create"</code><br><small>取值</small> | 新建文件。与覆盖已有文件的权限分开，默认关闭。 |
| <a class="api-member" id="volumecapability-write" data-path="write" href="#volumecapability-write"><code>write</code></a><br><code class="api-type">"write"</code><br><small>取值</small> | 覆盖已有文件，提交时需提供读取时的版本。默认关闭。 |
| <a class="api-member" id="volumecapability-delete" data-path="delete" href="#volumecapability-delete"><code>delete</code></a><br><code class="api-type">"delete"</code><br><small>取值</small> | 删除已有文件。移除目录需要单独的 rmdir 权限，默认关闭。 |
| <a class="api-member" id="volumecapability-rename" data-path="rename" href="#volumecapability-rename"><code>rename</code></a><br><code class="api-type">"rename"</code><br><small>取值</small> | 在同一个卷内更改路径。不能跨挂载移动，默认关闭。 |
| <a class="api-member" id="volumecapability-mkdir" data-path="mkdir" href="#volumecapability-mkdir"><code>mkdir</code></a><br><code class="api-type">"mkdir"</code><br><small>取值</small> | 在已有目录下创建子目录，默认关闭。 |
| <a class="api-member" id="volumecapability-rmdir" data-path="rmdir" href="#volumecapability-rmdir"><code>rmdir</code></a><br><code class="api-type">"rmdir"</code><br><small>取值</small> | 移除空目录，默认关闭。 |

## 定义与源码注释

```ts
/** One operation that a volume can permit or deny. */
export type VolumeCapability =
  | "read"
  | "listDir"
  | "create"
  | "write"
  | "delete"
  | "rename"
  | "mkdir"
  | "rmdir";
```

<!-- /api -->
