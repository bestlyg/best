---
title: backend.stageFiles · TypeScript API
pageClass: api-reference api-detail
---

# backend.stageFiles {#stagefiles}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `stage_files`](../python/stage-files)

将一个 `sync` 卷的 `files` 写入应用新建的私有空目录。文件使用 Base64，目录使用空值。路径和配额不合规时抛出异常。调用方负责清理目录，包括失败时已写入的内容。不能用于增量摘要。

<!-- api:backend.stageFiles -->

函数 · `import { stageFiles } from "best-sandbox/backend"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/transport.mts#L179)

## 参数与返回值

| [`backend.stageFiles`](#stagefiles) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="stagefiles-root" data-path="root" href="#stagefiles-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 应用控制的独立目录。暂存时必须为空，收集前停止所有写入。应用负责最终清理。 |
| <a class="api-member" id="stagefiles-files" data-path="files" href="#stagefiles-files"><code>files</code></a><br><code class="api-type"><a href="./backendfiletree">BackendFileTree</a></code><br><small>参数 · 必填</small> | 单个同步卷的完整相对路径表，文件内容为 Base64，目录为 None 或 null。 |
| <a class="api-member" id="stagefiles-limits" data-path="limits" href="#stagefiles-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 文件数、单文件与总字节预算。每次同步最多 32 MiB，默认最多 4096 个条目。 |
| <a class="api-member" id="stagefiles-return" data-path="return" href="#stagefiles-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>返回</small> | 全部写入完成。校验失败时抛出异常，调用方应清理目录。 |

## 定义与源码注释

```ts
/** Materialize one synchronized mount in a private, empty directory owned by the caller. */
export declare function stageFiles(
  root: string,
  files: BackendFileTree,
  limits?: ResourceLimits,
): Promise<void>;
```

<!-- /api -->
