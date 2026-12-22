---
title: ResourceLimits · TypeScript API
pageClass: api-reference api-detail
---

# ResourceLimits {#resourcelimits}

[TypeScript API](../typescript)

设置脚本、临时磁盘、工作区和实时卷的资源上限。对照[缓存与 I/O 限制](../../volumes/budgets)和[平台差异](../../concepts/isolation)选择数值。

<!-- api:ResourceLimits -->

类型 · `import type { ResourceLimits } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/limits.mts#L4)

## 成员与类型

| [`ResourceLimits`](#resourcelimits) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="resourcelimits-cpuseconds" data-path="cpuSeconds" href="#resourcelimits-cpuseconds"><code>cpuSeconds</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 每个进程的 CPU 秒数。与等待 I/O 期间也计时的 timeout 分开计算。取值 1–3600。 |
| <a class="api-member" id="resourcelimits-memorybytes" data-path="memoryBytes" href="#resourcelimits-memorybytes"><code>memoryBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | Linux 和 WSL2 限制每个进程的虚拟地址空间。Docker 限制容器内存，原生 Windows 限制作业提交内存。macOS 不支持。取值 1–1099511627776。 |
| <a class="api-member" id="resourcelimits-processes" data-path="processes" href="#resourcelimits-processes"><code>processes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | Linux 和 WSL2 按真实用户限制进程和线程数量。Docker 和原生 Windows 分别按容器和作业计数。macOS 不支持。取值 1–65535。 |
| <a class="api-member" id="resourcelimits-filebytes" data-path="fileBytes" href="#resourcelimits-filebytes"><code>fileBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 脚本可写的单个普通文件上限。增量同步每个文件至多 64 MiB。原生 Windows 不支持此项。取值 1–1099511627776。 |
| <a class="api-member" id="resourcelimits-scratchbytes" data-path="scratchBytes" href="#resourcelimits-scratchbytes"><code>scratchBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 限制脚本私有临时文件系统 /tmp 的容量，要求支持 --size 的 Bubblewrap 或 Docker。取值 1–1099511627776。 |
| <a class="api-member" id="resourcelimits-syncinputbytes" data-path="syncInputBytes" href="#resourcelimits-syncinputbytes"><code>syncInputBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 单次请求中所有同步卷的内联输入正文合计上限。按编码前字节计量，不含增量同步分块、直挂和实时卷。默认 33554432。取值 1–33554432。 |
| <a class="api-member" id="resourcelimits-workspacebytes" data-path="workspaceBytes" href="#resourcelimits-workspacebytes"><code>workspaceBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 准备和提交同步卷时的文件字节上限，增量模式跨卷合计。内联模式最多 32 MiB，增量模式最多 256 MiB。取值 1–268435456。 |
| <a class="api-member" id="resourcelimits-files" data-path="files" href="#resourcelimits-files"><code>files</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 同步卷条目数，包括文件和目录，增量模式跨卷合计。默认最多 4096 项。取值 1–4096。 |
| <a class="api-member" id="resourcelimits-timeout" data-path="timeout" href="#resourcelimits-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 单次执行的最长等待秒数。调用方只能缩短，排队时间不计入。取值 1–3600。 |
| <a class="api-member" id="resourcelimits-outputbytes" data-path="outputBytes" href="#resourcelimits-outputbytes"><code>outputBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 限制脚本输出与每次 streams 命令回调。默认两路文本合计 1 MiB，文件正文另计。取值 1–33554432。 |
| <a class="api-member" id="resourcelimits-stderrbytes" data-path="stderrBytes" href="#resourcelimits-stderrbytes"><code>stderrBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 单独限制标准错误字节数。设置后输出预算只限制标准输出。取值 1–33554432。 |
| <a class="api-member" id="resourcelimits-transferseconds" data-path="transferSeconds" href="#resourcelimits-transferseconds"><code>transferSeconds</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 工作区传输时限。增量模式下，准备和回收各有一份独立的秒数预算。默认 120。取值 1–3600。 |
| <a class="api-member" id="resourcelimits-processcachebytes" data-path="processCacheBytes" href="#resourcelimits-processcachebytes"><code>processCacheBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | SDK 共享缓存预算，单位为字节。并发执行采用活动配置中最小的上限。默认 134217728。取值 1–1073741824。 |
| <a class="api-member" id="resourcelimits-executioncachebytes" data-path="executionCacheBytes" href="#resourcelimits-executioncachebytes"><code>executionCacheBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 单次执行所有实时卷共享的目录、版本和文件块缓存预算，单位为字节。默认 16777216。取值 1–1073741824。 |
| <a class="api-member" id="resourcelimits-mountcachebytes" data-path="mountCacheBytes" href="#resourcelimits-mountcachebytes"><code>mountCacheBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 每次执行的 FUSE 和 WinFsp 目录缓存总预算，单位为字节。各实时文件系统挂载平分预算，仅只读挂载使用缓存。默认 8388608。取值 1–268435456。 |
| <a class="api-member" id="resourcelimits-cachettlms" data-path="cacheTtlMs" href="#resourcelimits-cachettlms"><code>cacheTtlMs</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 目录项和文件块缓存的最长保留毫秒数。可写卷目录最多保留 250 毫秒。默认 2000。取值 1–60000。 |
| <a class="api-member" id="resourcelimits-ioconcurrency" data-path="ioConcurrency" href="#resourcelimits-ioconcurrency"><code>ioConcurrency</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | SDK 同时处理的实时卷 I/O 请求数。并发执行共享上限。默认 8。取值 1–128。 |
| <a class="api-member" id="resourcelimits-ioinflightbytes" data-path="ioInflightBytes" href="#resourcelimits-ioinflightbytes"><code>ioInflightBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | SDK 实时卷请求合计可预留的在途数据字节数。按活动配置中的最小上限调度。默认 33554432。取值 1–1073741824。 |
| <a class="api-member" id="resourcelimits-iochunkbytes" data-path="ioChunkBytes" href="#resourcelimits-iochunkbytes"><code>ioChunkBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 文件范围读取和实时卷分块的最大字节数。实际按在途预算缩小。默认 262144。取值 1–1048576。 |
| <a class="api-member" id="resourcelimits-volumefallbackbytes" data-path="volumeFallbackBytes" href="#resourcelimits-volumefallbackbytes"><code>volumeFallbackBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 实时卷缺少范围读取或源站忽略 Range 时允许整读的最大字节数，同时受在途预算约束。默认 8388608。取值 1–67108864。 |
| <a class="api-member" id="resourcelimits-directoryprefetchentries" data-path="directoryPrefetchEntries" href="#resourcelimits-directoryprefetchentries"><code>directoryPrefetchEntries</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 只读实时卷一次批量列举最多预取的条目总数。设为 1 时关闭多目录预取，仍按页列举。默认 16384。取值 1–100000。 |
| <a class="api-member" id="resourcelimits-directorypageentries" data-path="directoryPageEntries" href="#resourcelimits-directorypageentries"><code>directoryPageEntries</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 每次目录请求最多返回的条目数。末页之后结束枚举。默认 256。取值 1–4096。 |
| <a class="api-member" id="resourcelimits-volumeoperations" data-path="volumeOperations" href="#resourcelimits-volumeoperations"><code>volumeOperations</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 单次执行全部实时卷的宿主回调总次数，包括目录分页和分块读取。默认 100000。取值 1–10000000。 |
| <a class="api-member" id="resourcelimits-volumeentries" data-path="volumeEntries" href="#resourcelimits-volumeentries"><code>volumeEntries</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 单次执行从实时卷提供方获取的目录条目总数。缓存命中不重复计数。默认 100000。取值 1–1000000。 |

## 定义与源码注释

```ts
/** Host-enforced ceilings. Unsupported operating system limits fail closed. */
export type ResourceLimits = Readonly<{
  cpuSeconds?: number;
  memoryBytes?: number;
  processes?: number;
  fileBytes?: number;
  scratchBytes?: number;
  syncInputBytes?: number;
  workspaceBytes?: number;
  files?: number;
  timeout?: number;
  outputBytes?: number;
  stderrBytes?: number;
  transferSeconds?: number;
  processCacheBytes?: number;
  executionCacheBytes?: number;
  mountCacheBytes?: number;
  cacheTtlMs?: number;
  ioConcurrency?: number;
  ioInflightBytes?: number;
  ioChunkBytes?: number;
  volumeFallbackBytes?: number;
  directoryPrefetchEntries?: number;
  directoryPageEntries?: number;
  volumeOperations?: number;
  volumeEntries?: number;
}>;
```

<!-- /api -->
