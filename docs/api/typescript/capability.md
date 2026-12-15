---
title: Capability · TypeScript API
pageClass: api-reference api-detail
---

# Capability {#capability}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件)

单项文件操作的字符串联合类型，构造 `VolumeCapabilities` 时用作选项键名。

<!-- api:Capability -->

类型 · `import type { Capability } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L21)

## 成员与类型

| [`Capability`](#capability) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="capability-value" data-path="value" href="#capability-value"><code>Capability</code></a><br><code class="api-type">"read" &#124; "listDir" &#124; "create" &#124; "write" &#124; "delete" &#124; "rename" &#124; "mkdir" &#124; "rmdir"</code><br><small>类型</small> | 一个卷操作的字面量名称。可用在 VolumeCapabilities 的构造选项中。 |
| <a class="api-member" id="capability-read" data-path="read" href="#capability-read"><code>read</code></a><br><code class="api-type">"read"</code><br><small>取值</small> | 读取已有文件的内容。默认开启。 |
| <a class="api-member" id="capability-listdir" data-path="listDir" href="#capability-listdir"><code>listDir</code></a><br><code class="api-type">"listDir"</code><br><small>取值</small> | 列举目录的直接子项。默认开启，关闭后也会影响同步快照的生成。 |
| <a class="api-member" id="capability-create" data-path="create" href="#capability-create"><code>create</code></a><br><code class="api-type">"create"</code><br><small>取值</small> | 新建文件。与覆盖已有文件的权限分开，默认关闭。 |
| <a class="api-member" id="capability-write" data-path="write" href="#capability-write"><code>write</code></a><br><code class="api-type">"write"</code><br><small>取值</small> | 覆盖已有文件，提交时需提供读取时的版本。默认关闭。 |
| <a class="api-member" id="capability-delete" data-path="delete" href="#capability-delete"><code>delete</code></a><br><code class="api-type">"delete"</code><br><small>取值</small> | 删除已有文件。移除目录需要单独的 rmdir 权限，默认关闭。 |
| <a class="api-member" id="capability-rename" data-path="rename" href="#capability-rename"><code>rename</code></a><br><code class="api-type">"rename"</code><br><small>取值</small> | 在同一个卷内更改路径。不能跨挂载移动，默认关闭。 |
| <a class="api-member" id="capability-mkdir" data-path="mkdir" href="#capability-mkdir"><code>mkdir</code></a><br><code class="api-type">"mkdir"</code><br><small>取值</small> | 在已有目录下创建子目录，默认关闭。 |
| <a class="api-member" id="capability-rmdir" data-path="rmdir" href="#capability-rmdir"><code>rmdir</code></a><br><code class="api-type">"rmdir"</code><br><small>取值</small> | 移除空目录，默认关闭。 |

## 定义与源码注释

```ts
export type Capability =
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
