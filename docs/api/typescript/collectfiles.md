---
title: backend.collectFiles · TypeScript API
pageClass: api-reference api-detail
---

# backend.collectFiles {#collectfiles}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `collect_files`](../python/collect-files)

所有写入者停止后读取私有目录，拒绝符号链接、多重硬链接和特殊文件。只将完整结果放入已授权的可写卷 `trees`。未提供该卷与提供空树的语义见[执行结果](../../concepts/protocol#执行结果)。

<!-- api:backend.collectFiles -->

函数 · `import { collectFiles } from "best-sandbox/backend"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/transport.mts#L191)

## 参数与返回值

| [`backend.collectFiles`](#collectfiles) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="collectfiles-root" data-path="root" href="#collectfiles-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 应用控制的独立目录。暂存时必须为空，收集前停止所有写入。应用负责最终清理。 |
| <a class="api-member" id="collectfiles-limits" data-path="limits" href="#collectfiles-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 文件数、单文件与总字节预算。每次同步最多 32 MiB，默认最多 4096 个条目。 |
| <a class="api-member" id="collectfiles-return" data-path="return" href="#collectfiles-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;<a href="./backendfiletree">BackendFileTree</a>&gt;</code><br><small>返回</small> | 返回同步卷的完整相对路径表，可用于结果的 trees 字段。 |

## 定义与源码注释

```ts
/** Read a complete synchronized mount after all writers have stopped. */
export declare function collectFiles(
  root: string,
  limits?: ResourceLimits,
): Promise<BackendFileTree>;
```

<!-- /api -->
