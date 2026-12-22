---
title: 沙盒配置与资源限制 · TOML
pageClass: api-reference toml-detail
---

# 沙盒配置与资源限制

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

TypeScript 读取 TOML 文件需要 `pnpm add smol-toml@^1.4.2`。Python 使用标准库。

应用通过 [Python 的 from_file](../api/python/sandboxconfig) 或 [TypeScript 的 fromFile](../api/typescript/sandboxconfig) 指定配置文件。文件名可自定。`runtimes`、`default_permissions` 和工作区策略写在 `[sandbox]` 下，放在各子表之前。

实时卷相关参数可对照[缓存与 I/O 限制](../volumes/budgets)中的三种等价配置。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="workspace-mode" data-path="sandbox.workspace_mode" href="#workspace-mode"><code>sandbox.workspace_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 sync</small> | 取值 `"sync"`、`"incremental"`。所有同步卷的传输方式，增量传输要求双向通道。后层可覆盖。 |
| <a class="api-member" id="workspace-commit" data-path="sandbox.workspace_commit" href="#workspace-commit"><code>sandbox.workspace_commit</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 success</small> | 取值 `"success"`、`"completed"`、`"manual"`。执行成功、完整退出或由宿主手动提交。后层可覆盖。 |
| <a class="api-member" id="lifecycle" data-path="sandbox.lifecycle" href="#lifecycle"><code>sandbox.lifecycle</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 按字段默认</small> | SDK 的[会话生命周期](../concepts/session#expiry)。按字段继承。已配置时不能在 create 中重复指定。 |
| <a class="api-member" id="lifecycle-session-idle-seconds" data-path="sandbox.lifecycle.session_idle_seconds" href="#lifecycle-session-idle-seconds"><code>sandbox.lifecycle.session_idle_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `900`</small> | 0–86400。会话连续空闲达到此秒数时关闭。脚本、工作区操作、文件读写及服务调用结束后重新计时。0 关闭空闲回收。 |
| <a class="api-member" id="lifecycle-session-max-seconds" data-path="sandbox.lifecycle.session_max_seconds" href="#lifecycle-session-max-seconds"><code>sandbox.lifecycle.session_max_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `3600`</small> | 0–86400。从会话创建起计算的最长寿命，单位为秒。到期请求取消排队和执行中的脚本。0 关闭最长寿命限制。 |
| <a class="api-member" id="lifecycle-cleanup-interval-seconds" data-path="sandbox.lifecycle.cleanup_interval_seconds" href="#lifecycle-cleanup-interval-seconds"><code>sandbox.lifecycle.cleanup_interval_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `60`</small> | 1–3600。宿主检查活动会话的最大间隔秒数。已知截止时间更近时提前检查。此值不控制云实例池或执行模块的磁盘扫描。 |
| <a class="api-member" id="limits" data-path="sandbox.limits" href="#limits"><code>sandbox.limits</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 按平台默认</small> | 宿主资源上限。后层可覆盖。详见[资源限制](../concepts/isolation#资源限制)。 |
| <a class="api-member" id="limits-cpu-seconds" data-path="sandbox.limits.cpu_seconds" href="#limits-cpu-seconds"><code>sandbox.limits.cpu_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–3600。每个进程的 CPU 秒数。与等待 I/O 期间也计时的 timeout 分开计算。 |
| <a class="api-member" id="limits-memory-bytes" data-path="sandbox.limits.memory_bytes" href="#limits-memory-bytes"><code>sandbox.limits.memory_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–1099511627776。Linux 和 WSL2 限制每个进程的虚拟地址空间。Docker 限制容器内存，原生 Windows 限制作业提交内存。macOS 不支持。 |
| <a class="api-member" id="limits-processes" data-path="sandbox.limits.processes" href="#limits-processes"><code>sandbox.limits.processes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–65535。Linux 和 WSL2 按真实用户限制进程和线程数量。Docker 和原生 Windows 分别按容器和作业计数。macOS 不支持。 |
| <a class="api-member" id="limits-file-bytes" data-path="sandbox.limits.file_bytes" href="#limits-file-bytes"><code>sandbox.limits.file_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–1099511627776。脚本可写的单个普通文件上限。增量同步每个文件至多 64 MiB。原生 Windows 不支持此项。 |
| <a class="api-member" id="limits-scratch-bytes" data-path="sandbox.limits.scratch_bytes" href="#limits-scratch-bytes"><code>sandbox.limits.scratch_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–1099511627776。限制脚本私有临时文件系统 /tmp 的容量，要求支持 --size 的 Bubblewrap 或 Docker。 |
| <a class="api-member" id="limits-sync-input-bytes" data-path="sandbox.limits.sync_input_bytes" href="#limits-sync-input-bytes"><code>sandbox.limits.sync_input_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `33554432`</small> | 1–33554432。单次请求中所有同步卷的内联输入正文合计上限。按编码前字节计量，不含增量同步分块、直挂和实时卷。 |
| <a class="api-member" id="limits-workspace-bytes" data-path="sandbox.limits.workspace_bytes" href="#limits-workspace-bytes"><code>sandbox.limits.workspace_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–268435456。准备和提交同步卷时的文件字节上限，增量模式跨卷合计。内联模式最多 32 MiB，增量模式最多 256 MiB。 |
| <a class="api-member" id="limits-files" data-path="sandbox.limits.files" href="#limits-files"><code>sandbox.limits.files</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–4096。同步卷条目数，包括文件和目录，增量模式跨卷合计。默认最多 4096 项。 |
| <a class="api-member" id="limits-timeout" data-path="sandbox.limits.timeout" href="#limits-timeout"><code>sandbox.limits.timeout</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–3600。单次执行的最长等待秒数。调用方只能缩短，排队时间不计入。 |
| <a class="api-member" id="limits-output-bytes" data-path="sandbox.limits.output_bytes" href="#limits-output-bytes"><code>sandbox.limits.output_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–33554432。限制脚本输出与每次 streams 命令回调。默认两路文本合计 1 MiB，文件正文另计。 |
| <a class="api-member" id="limits-stderr-bytes" data-path="sandbox.limits.stderr_bytes" href="#limits-stderr-bytes"><code>sandbox.limits.stderr_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 共用输出预算</small> | 1–33554432。单独限制标准错误字节数。设置后输出预算只限制标准输出。 |
| <a class="api-member" id="limits-transfer-seconds" data-path="sandbox.limits.transfer_seconds" href="#limits-transfer-seconds"><code>sandbox.limits.transfer_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `120`</small> | 1–3600。工作区传输时限。增量模式下，准备和回收各有一份独立的秒数预算。 |
| <a class="api-member" id="limits-process-cache-bytes" data-path="sandbox.limits.process_cache_bytes" href="#limits-process-cache-bytes"><code>sandbox.limits.process_cache_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `134217728`</small> | 1–1073741824。SDK 共享缓存预算，单位为字节。并发执行采用活动配置中最小的上限。 |
| <a class="api-member" id="limits-execution-cache-bytes" data-path="sandbox.limits.execution_cache_bytes" href="#limits-execution-cache-bytes"><code>sandbox.limits.execution_cache_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `16777216`</small> | 1–1073741824。单次执行所有实时卷共享的目录、版本和文件块缓存预算，单位为字节。 |
| <a class="api-member" id="limits-mount-cache-bytes" data-path="sandbox.limits.mount_cache_bytes" href="#limits-mount-cache-bytes"><code>sandbox.limits.mount_cache_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `8388608`</small> | 1–268435456。每次执行的 FUSE 和 WinFsp 目录缓存总预算，单位为字节。各实时文件系统挂载平分预算，仅只读挂载使用缓存。 |
| <a class="api-member" id="limits-cache-ttl-ms" data-path="sandbox.limits.cache_ttl_ms" href="#limits-cache-ttl-ms"><code>sandbox.limits.cache_ttl_ms</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `2000`</small> | 1–60000。目录项和文件块缓存的最长保留毫秒数。可写卷目录最多保留 250 毫秒。 |
| <a class="api-member" id="limits-io-concurrency" data-path="sandbox.limits.io_concurrency" href="#limits-io-concurrency"><code>sandbox.limits.io_concurrency</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `8`</small> | 1–128。SDK 同时处理的实时卷 I/O 请求数。并发执行共享上限。 |
| <a class="api-member" id="limits-io-inflight-bytes" data-path="sandbox.limits.io_inflight_bytes" href="#limits-io-inflight-bytes"><code>sandbox.limits.io_inflight_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `33554432`</small> | 1–1073741824。SDK 实时卷请求合计可预留的在途数据字节数。按活动配置中的最小上限调度。 |
| <a class="api-member" id="limits-io-chunk-bytes" data-path="sandbox.limits.io_chunk_bytes" href="#limits-io-chunk-bytes"><code>sandbox.limits.io_chunk_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `262144`</small> | 1–1048576。文件范围读取和实时卷分块的最大字节数。实际按在途预算缩小。 |
| <a class="api-member" id="limits-volume-fallback-bytes" data-path="sandbox.limits.volume_fallback_bytes" href="#limits-volume-fallback-bytes"><code>sandbox.limits.volume_fallback_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `8388608`</small> | 1–67108864。实时卷缺少范围读取或源站忽略 Range 时允许整读的最大字节数，同时受在途预算约束。 |
| <a class="api-member" id="limits-directory-prefetch-entries" data-path="sandbox.limits.directory_prefetch_entries" href="#limits-directory-prefetch-entries"><code>sandbox.limits.directory_prefetch_entries</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `16384`</small> | 1–100000。只读实时卷一次批量列举最多预取的条目总数。设为 1 时关闭多目录预取，仍按页列举。 |
| <a class="api-member" id="limits-directory-page-entries" data-path="sandbox.limits.directory_page_entries" href="#limits-directory-page-entries"><code>sandbox.limits.directory_page_entries</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `256`</small> | 1–4096。每次目录请求最多返回的条目数。末页之后结束枚举。 |
| <a class="api-member" id="limits-volume-operations" data-path="sandbox.limits.volume_operations" href="#limits-volume-operations"><code>sandbox.limits.volume_operations</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `100000`</small> | 1–10000000。单次执行全部实时卷的宿主回调总次数，包括目录分页和分块读取。 |
| <a class="api-member" id="limits-volume-entries" data-path="sandbox.limits.volume_entries" href="#limits-volume-entries"><code>sandbox.limits.volume_entries</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `100000`</small> | 1–1000000。单次执行从实时卷提供方获取的目录条目总数。缓存命中不重复计数。 |
| <a class="api-member" id="runtimes" data-path="sandbox.runtimes" href="#runtimes"><code>sandbox.runtimes</code></a><br><code class="api-type">字符串数组</code><br><small>可选 · 默认 Python `["bash", "python"]`，Node `["bash", "ts"]`</small> | 取值 `"bash"`、`"python"`、`"ts"`、`"js"`，至少 1 项，不可重复。按顺序启用脚本入口。显式列表整体替换默认值，执行端要安装对应解释器。分层时整体替换。 |
| <a class="api-member" id="env" data-path="sandbox.env" href="#env"><code>sandbox.env</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 向脚本和回调传入普通字符串。加载顺序和保留名称见 [env](./env)。 |
| <a class="api-member" id="backend" data-path="sandbox.backend" href="#backend"><code>sandbox.backend</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 自动选择本机后端</small> | 选择执行环境并设置各后端参数。后层整体替换。上层已有挂载时必须重新声明或清空挂载。详见 [backend](./backend)。 |
| <a class="api-member" id="default-permissions" data-path="sandbox.default_permissions" href="#default-permissions"><code>sandbox.default_permissions</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 不选命名模板</small> | 非空。填入 [permissions](./permissions) 中的模板名。未选择模板时禁止联网，文件拒绝列表为空。管理员限制仍然生效。 |
| <a class="api-member" id="permissions" data-path="sandbox.permissions" href="#permissions"><code>sandbox.permissions</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 按名称组织可复用的权限模板。用 [default_permissions](./sandbox#default-permissions) 或创建时的 `profile` 选择。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox]
runtimes = ["bash", "python", "ts"]
default_permissions = "reports"
workspace_mode = "incremental"
workspace_commit = "success"

[sandbox.lifecycle]
session_idle_seconds = 900
session_max_seconds = 3600
cleanup_interval_seconds = 60

[sandbox.limits]
cpu_seconds = 10
memory_bytes = 1073741824
processes = 64
file_bytes = 67108864
scratch_bytes = 67108864
sync_input_bytes = 33554432
workspace_bytes = 33554432
files = 1024
timeout = 30
output_bytes = 1048576
stderr_bytes = 65536
transfer_seconds = 120
process_cache_bytes = 134217728
execution_cache_bytes = 16777216
mount_cache_bytes = 8388608
cache_ttl_ms = 2000
io_concurrency = 8
io_inflight_bytes = 33554432
io_chunk_bytes = 262144
volume_fallback_bytes = 8388608
directory_prefetch_entries = 16384
directory_page_entries = 256
volume_operations = 100000
volume_entries = 100000

[sandbox.env]
REPORT_FORMAT = "csv"

[sandbox.backend]
type = "local"

[sandbox.permissions.reports.filesystem]
deny_write = ["/workspace/final"]
```

## 配置如何生效

这份配置启用 Bash、Python 和 TypeScript。运行 Python 需要执行端提供 Python 3，运行 TypeScript 需要支持类型擦除的 Node.js。可选的 `js` 入口使用独立的 JavaScript 解析方式。参见[执行脚本](../concepts/execution)。

多份配置按传入顺序合并。`limits`、`lifecycle` 和 `env` 按键继承，数组、后端、挂载和权限模板整组替换。上级已有挂载时，显式指定后端需要同时写出挂载表。详见[分层加载](../configuration#分层加载)。管理员通过独立的 [requirements.toml](./requirements) 设置不可放宽的上限。

创建实例时，宿主可显式指定 `runtimes` 或选择其他 `profile`。文件里的键统一使用下划线，例如 `default_permissions`。
