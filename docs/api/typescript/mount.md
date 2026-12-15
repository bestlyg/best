---
title: Mount · TypeScript API
pageClass: api-reference api-detail
---

# Mount {#mount}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `Mount`](../python/mount)

把 [Volume](../../volumes/volume) 绑定到唯一的逻辑顶层路径。`target` 例如 `/input`，`source` 是宿主卷。`writable` 只说明卷具备某种修改能力，会话策略仍会进一步限制访问。`/workspace` 只能在 `spawn` 时指定。

<!-- api:Mount -->

类 · `import { Mount } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L110)

## 成员与类型

| [`Mount`](#mount) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="mount-target" data-path="target" href="#mount-target"><code>target</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 唯一的顶层绝对路径，例如 /input。目录名以小写字母开头，不能覆盖保留的系统目录。 |
| <a class="api-member" id="mount-source" data-path="source" href="#mount-source"><code>source</code></a><br><code class="api-type"><a href="./volume.html">Volume</a></code><br><small>只读 · 属性</small> | 提供内容与操作能力的卷实例。复用同一个对象可能让多个会话看到同一批数据。 |
| <a class="api-member" id="mount-writable" data-path="writable" href="#mount-writable"><code>writable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 当源卷至少开放一种修改操作时为真。仍需核对具体操作和路径权限。 |

## `constructor`

| [`Mount`](#mount) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="mount-constructor" data-path="constructor" href="#mount-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./mount.html">Mount</a></code><br><small>构造</small> | 把卷暴露到一个逻辑根路径。 |
| <a class="api-member" id="mount-constructor-target" data-path="constructor.target" href="#mount-constructor-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 唯一的顶层绝对路径，例如 /input。目录名以小写字母开头，不能覆盖保留的系统目录。 |
| <a class="api-member" id="mount-constructor-source" data-path="constructor.source" href="#mount-constructor-source"><code>source</code></a><br><code class="api-type"><a href="./volume.html">Volume</a></code><br><small>参数 · 必填</small> | 提供内容与操作能力的卷实例。复用同一个对象可能让多个会话看到同一批数据。 |

## 定义与源码注释

```ts
/** Attach a volume at a single absolute top-level path. Bind the private workspace at spawn time. */
export declare class Mount {
  readonly target: string;
  readonly source: Volume;
  constructor(target: string, source: Volume);
  get writable(): boolean;
}
```

<!-- /api -->
