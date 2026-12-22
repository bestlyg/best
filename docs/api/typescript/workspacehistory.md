---
title: WorkspaceHistory · TypeScript API
pageClass: api-reference api-detail
---

# WorkspaceHistory {#workspacehistory}

[TypeScript API](../typescript)

按内容保存工作区版本、比较差异并恢复单个文件。

<!-- api:WorkspaceHistory -->

类 · `import { WorkspaceHistory } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/history.mts#L26)

**方法索引**　[`constructor`](#workspacehistory-constructor) · [`capture`](#workspacehistory-capture) · [`open`](#workspacehistory-open) · [`diff`](#workspacehistory-diff) · [`read`](#workspacehistory-read) · [`restore`](#workspacehistory-restore)

## `constructor`

| [`WorkspaceHistory`](#workspacehistory) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-constructor" data-path="constructor" href="#workspacehistory-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./workspacehistory">WorkspaceHistory</a></code><br><small>构造</small> | 创建内容寻址的工作区快照存储。 |
| <a class="api-member" id="workspacehistory-constructor-store" data-path="constructor.store" href="#workspacehistory-constructor-store"><code>store</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>参数 · 必填</small> | 独立的宿主存储卷，读取时要求可读，保存时还要求允许创建对象。请按授权范围隔离。 |

## `capture`

| [`WorkspaceHistory`](#workspacehistory) · `capture` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-capture" data-path="capture" href="#workspacehistory-capture"><code>capture()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 排队保存指定卷的可见内容。相同内容复用已有分块，返回清单的 SHA-256。 |
| <a class="api-member" id="workspacehistory-capture-session" data-path="capture.session" href="#workspacehistory-capture-session"><code>session</code></a><br><code class="api-type"><a href="./sandboxsession">SandboxSession</a></code><br><small>参数 · 必填</small> | 要保存的已打开会话。 |
| <a class="api-member" id="workspacehistory-capture-mount" data-path="capture.mount" href="#workspacehistory-capture-mount"><code>mount</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 必填，要保存的源挂载点，例如 /project。 |

## `open`

| [`WorkspaceHistory`](#workspacehistory) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-open" data-path="open" href="#workspacehistory-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./volume">Volume</a>&gt;</code><br><small>方法返回</small> | 验证版本清单，返回只读文件卷。读取时只加载涉及的内容块，当前工作区保持原样。 |
| <a class="api-member" id="workspacehistory-open-version" data-path="open.version" href="#workspacehistory-open-version"><code>version</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 由 capture 返回的完整清单摘要。 |

## `diff`

| [`WorkspaceHistory`](#workspacehistory) · `diff` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-diff" data-path="diff" href="#workspacehistory-diff"><code>diff()</code></a><br><code class="api-type">Promise&lt;{ added: string&#91;&#93;; removed: string&#91;&#93;; changed: string&#91;&#93;; }&gt;</code><br><small>方法返回</small> | 只读取两份清单，返回新增、删除与变化的相对路径列表。 |
| <a class="api-member" id="workspacehistory-diff-before" data-path="diff.before" href="#workspacehistory-diff-before"><code>before</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 旧版本的清单摘要。 |
| <a class="api-member" id="workspacehistory-diff-after" data-path="diff.after" href="#workspacehistory-diff-after"><code>after</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 新版本的清单摘要。 |
| <a class="api-member" id="workspacehistory-diff-return-added" data-path="diff.return.added" href="#workspacehistory-diff-return-added"><code>返回值.<wbr>added</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 新出现的路径。 |
| <a class="api-member" id="workspacehistory-diff-return-removed" data-path="diff.return.removed" href="#workspacehistory-diff-return-removed"><code>返回值.<wbr>removed</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 删除的路径。 |
| <a class="api-member" id="workspacehistory-diff-return-changed" data-path="diff.return.changed" href="#workspacehistory-diff-return-changed"><code>返回值.<wbr>changed</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 内容或类型发生变化的路径。 |

## `read`

| [`WorkspaceHistory`](#workspacehistory) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-read" data-path="read" href="#workspacehistory-read"><code>read()</code></a><br><code class="api-type">AsyncGenerator&lt;Uint8Array&gt;</code><br><small>方法返回</small> | 逐块校验并读取指定版本的文件，无需启动计算实例。 |
| <a class="api-member" id="workspacehistory-read-version" data-path="read.version" href="#workspacehistory-read-version"><code>version</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 版本清单摘要。 |
| <a class="api-member" id="workspacehistory-read-path" data-path="read.path" href="#workspacehistory-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `restore`

| [`WorkspaceHistory`](#workspacehistory) · `restore` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-restore" data-path="restore" href="#workspacehistory-restore"><code>restore()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 恢复可见文件，支持完整版本或指定单个文件。覆盖已有文件需要显式确认。 |
| <a class="api-member" id="workspacehistory-restore-session" data-path="restore.session" href="#workspacehistory-restore-session"><code>session</code></a><br><code class="api-type"><a href="./sandboxsession">SandboxSession</a></code><br><small>参数 · 必填</small> | 接收内容的会话。 |
| <a class="api-member" id="workspacehistory-restore-version" data-path="restore.version" href="#workspacehistory-restore-version"><code>version</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 要读取的版本清单摘要。 |
| <a class="api-member" id="workspacehistory-restore-options" data-path="restore.options" href="#workspacehistory-restore-options"><code>options</code></a><br><code class="api-type">{ mount: string; path?: string; replace?: boolean; }</code><br><small>参数 · 必填</small> | 指定目标挂载点，可限定文件和覆盖策略。 |
| <a class="api-member" id="workspacehistory-restore-options-mount" data-path="restore.options.mount" href="#workspacehistory-restore-options-mount"><code>options.<wbr>mount</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 必填，接收文件的目标挂载点，例如 /project。 |
| <a class="api-member" id="workspacehistory-restore-options-path" data-path="restore.options.path" href="#workspacehistory-restore-options-path"><code>options.<wbr>path</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="workspacehistory-restore-options-replace" data-path="restore.options.replace" href="#workspacehistory-restore-options-replace"><code>options.<wbr>replace</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 明确允许覆盖现有内容。默认假。 |

## 定义与源码注释

```ts
/** Capture immutable versions in a dedicated host volume outside the guest view. */
export declare class WorkspaceHistory {
  constructor(store: Volume);
  /** Queue a capture. Return the SHA-256 of the canonical UTF-8 manifest. */
  capture(session: SandboxSession, mount: string): Promise<string>;
  /** Mount an immutable manifest without restoring or reading all its blocks. */
  open(version: string): Promise<Volume>;
  /** List added, changed and removed relative paths without loading file bodies. */
  diff(
    before: string,
    after: string,
  ): Promise<{
    added: string[];
    removed: string[];
    changed: string[];
  }>;
  /** Stream verified blocks without starting a session. */
  read(version: string, path: string): AsyncGenerator<Uint8Array>;
  /** Restore one relative file or the full version. Overwriting requires replace=true. */
  restore(
    session: SandboxSession,
    version: string,
    options: {
      mount: string;
      path?: string;
      replace?: boolean;
    },
  ): Promise<void>;
}
```

<!-- /api -->
