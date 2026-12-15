---
title: ResourceLimits · TypeScript API
pageClass: api-reference api-detail
---

# ResourceLimits {#resourcelimits}

[TypeScript API](../typescript)

设置脚本、临时磁盘和工作区的资源上限。

<!-- api:ResourceLimits -->

类型 · `import type { ResourceLimits } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/limits.mts#L3)

## 成员与类型

| [`ResourceLimits`](#resourcelimits) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="resourcelimits-cpuseconds" data-path="cpuSeconds" href="#resourcelimits-cpuseconds"><code>cpuSeconds</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 每个进程的 CPU 秒数。与等待 I/O 期间也计时的 timeout 分开计算。 |
| <a class="api-member" id="resourcelimits-memorybytes" data-path="memoryBytes" href="#resourcelimits-memorybytes"><code>memoryBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | Linux 使用每进程虚拟地址空间上限，Docker 和 Windows 限制容器或作业内存。macOS 不支持。 |
| <a class="api-member" id="resourcelimits-processes" data-path="processes" href="#resourcelimits-processes"><code>processes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | Linux 使用真实用户的进程和线程数量上限。Docker 和 Windows 分别按容器和作业计数。macOS 不支持。 |
| <a class="api-member" id="resourcelimits-filebytes" data-path="fileBytes" href="#resourcelimits-filebytes"><code>fileBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 脚本可写的单个普通文件上限。增量工作区每个文件至多 64 MiB。原生 Windows 不支持此项。 |
| <a class="api-member" id="resourcelimits-scratchbytes" data-path="scratchBytes" href="#resourcelimits-scratchbytes"><code>scratchBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 仅限制 /tmp 的临时磁盘用量，要求支持 --size 的 Bubblewrap 或 Docker。 |
| <a class="api-member" id="resourcelimits-workspacebytes" data-path="workspaceBytes" href="#resourcelimits-workspacebytes"><code>workspaceBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 每次准备和提交工作区时的文件总字节上限。内联模式最多 32 MiB，增量模式最多 256 MiB。 |
| <a class="api-member" id="resourcelimits-files" data-path="files" href="#resourcelimits-files"><code>files</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 工作区条目数，包括文件和目录。默认最多 4096 项。 |
| <a class="api-member" id="resourcelimits-timeout" data-path="timeout" href="#resourcelimits-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 单次执行的最长等待秒数。调用方只能缩短，排队时间不计入。 |
| <a class="api-member" id="resourcelimits-outputbytes" data-path="outputBytes" href="#resourcelimits-outputbytes"><code>outputBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 限制脚本输出，也用于每次 streams 回调的文本校验。默认两路合计 1 MiB，指定 stderrBytes 时只限制标准输出。 |
| <a class="api-member" id="resourcelimits-stderrbytes" data-path="stderrBytes" href="#resourcelimits-stderrbytes"><code>stderrBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 标准错误独立字节上限。配置后 outputBytes 单独限制标准输出，省略时两者共用预算。 |
| <a class="api-member" id="resourcelimits-transferseconds" data-path="transferSeconds" href="#resourcelimits-transferseconds"><code>transferSeconds</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 工作区传输时限，默认 120 秒。增量模式对准备和回收分别计时，脚本独立计时。 |

## 定义与源码注释

```ts
/** Host-enforced ceilings. Unsupported operating system limits fail closed. */
export type ResourceLimits = Readonly<{
  cpuSeconds?: number;
  memoryBytes?: number;
  processes?: number;
  fileBytes?: number;
  scratchBytes?: number;
  workspaceBytes?: number;
  files?: number;
  timeout?: number;
  outputBytes?: number;
  stderrBytes?: number;
  transferSeconds?: number;
}>;
```

<!-- /api -->
