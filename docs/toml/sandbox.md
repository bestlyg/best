---
title: 主配置文件的顶层字段 · TOML
pageClass: api-reference toml-detail
---

# 主配置文件的顶层字段

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

应用通过 [Python 的 from_file](../api/python/sandboxconfig) 或 [TypeScript 的 fromFile](../api/typescript/sandboxconfig) 指定配置文件。文件名可自定。顶层的 `runtimes`、`default_permissions` 要写在第一个表声明之前。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="workspace-mode" data-path="workspace_mode" href="#workspace-mode"><code>workspace_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 sync</small> | 取值 `"sync"`、`"incremental"`。私有工作区的传输方式，增量传输要求双向通道。仅第一份配置可指定。 |
| <a class="api-member" id="workspace-commit" data-path="workspace_commit" href="#workspace-commit"><code>workspace_commit</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 success</small> | 取值 `"success"`、`"completed"`、`"manual"`。执行成功、完整退出或由宿主手动提交。仅第一份配置可指定。 |
| <a class="api-member" id="limits" data-path="limits" href="#limits"><code>limits</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 按平台默认</small> | 宿主资源上限。仅第一份配置可指定。详见[资源限制](../concepts/isolation#资源限制)。 |
| <a class="api-member" id="limits-cpu-seconds" data-path="limits.cpu_seconds" href="#limits-cpu-seconds"><code>limits.cpu_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–3600。每个进程的 CPU 秒数。与等待 I/O 期间也计时的 timeout 分开计算。 |
| <a class="api-member" id="limits-memory-bytes" data-path="limits.memory_bytes" href="#limits-memory-bytes"><code>limits.memory_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–1099511627776。Linux 使用每进程虚拟地址空间上限，Docker 和 Windows 限制容器或作业内存。macOS 不支持。 |
| <a class="api-member" id="limits-processes" data-path="limits.processes" href="#limits-processes"><code>limits.processes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–65535。Linux 使用真实用户的进程和线程数量上限。Docker 和 Windows 分别按容器和作业计数。macOS 不支持。 |
| <a class="api-member" id="limits-file-bytes" data-path="limits.file_bytes" href="#limits-file-bytes"><code>limits.file_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–1099511627776。脚本可写的单个普通文件上限。增量工作区每个文件至多 64 MiB。原生 Windows 不支持此项。 |
| <a class="api-member" id="limits-scratch-bytes" data-path="limits.scratch_bytes" href="#limits-scratch-bytes"><code>limits.scratch_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–1099511627776。仅限制 /tmp 的临时磁盘用量，要求支持 --size 的 Bubblewrap 或 Docker。 |
| <a class="api-member" id="limits-workspace-bytes" data-path="limits.workspace_bytes" href="#limits-workspace-bytes"><code>limits.workspace_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–268435456。每次准备和提交工作区时的文件总字节上限。内联模式最多 32 MiB，增量模式最多 256 MiB。 |
| <a class="api-member" id="limits-files" data-path="limits.files" href="#limits-files"><code>limits.files</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–4096。工作区条目数，包括文件和目录。默认最多 4096 项。 |
| <a class="api-member" id="limits-timeout" data-path="limits.timeout" href="#limits-timeout"><code>limits.timeout</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–3600。单次执行的最长等待秒数。调用方只能缩短，排队时间不计入。 |
| <a class="api-member" id="limits-transfer-seconds" data-path="limits.transfer_seconds" href="#limits-transfer-seconds"><code>limits.transfer_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 120</small> | 1–3600。工作区传输时限。增量模式下，准备和回收各有一份独立的秒数预算。 |
| <a class="api-member" id="limits-stderr-bytes" data-path="limits.stderr_bytes" href="#limits-stderr-bytes"><code>limits.stderr_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 共用输出预算</small> | 1–33554432。单独限制标准错误字节数。设置后 output_bytes 只限制标准输出。 |
| <a class="api-member" id="limits-output-bytes" data-path="limits.output_bytes" href="#limits-output-bytes"><code>limits.output_bytes</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 使用后端默认</small> | 1–33554432。限制脚本输出与每次 streams 命令回调。默认两路文本合计 1 MiB，文件正文另计。 |
| <a class="api-member" id="runtimes" data-path="runtimes" href="#runtimes"><code>runtimes</code></a><br><code class="api-type">字符串数组</code><br><small>可选 · 默认 Python `["bash", "python"]`，Node `["bash", "ts"]`</small> | 取值 `"bash"`、`"python"`、`"ts"`、`"js"`，至少 1 项，不可重复。按顺序启用脚本入口。显式列表整体替换默认值，执行端要安装对应解释器。只有第一份文件能设置。 |
| <a class="api-member" id="env" data-path="env" href="#env"><code>env</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 向脚本和回调传入普通字符串。加载顺序和保留名称见 [env](./env)。 |
| <a class="api-member" id="backend" data-path="backend" href="#backend"><code>backend</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 自动选择本机后端</small> | 选择执行环境并设置各后端参数。只有第一份文件能声明此表及其子表。详见 [backend](./backend)。 |
| <a class="api-member" id="default-permissions" data-path="default_permissions" href="#default-permissions"><code>default_permissions</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 不选命名模板</small> | 非空。填入 [permissions](./permissions) 中的模板名。未选择模板时禁止联网，文件拒绝列表为空。管理员限制仍然生效。 |
| <a class="api-member" id="permissions" data-path="permissions" href="#permissions"><code>permissions</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 按名称组织可复用的权限模板。用 [default_permissions](./sandbox#default-permissions) 或创建时的 `profile` 选择。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
runtimes = ["bash", "python", "ts"]
default_permissions = "reports"
workspace_mode = "incremental"
workspace_commit = "success"

[limits]
cpu_seconds = 10
memory_bytes = 1073741824
processes = 64
file_bytes = 67108864
scratch_bytes = 67108864
workspace_bytes = 33554432
files = 1024
timeout = 30
output_bytes = 1048576
stderr_bytes = 65536
transfer_seconds = 120

[env]
REPORT_FORMAT = "csv"

[backend]
type = "local"

[permissions.reports.filesystem]
deny_write = ["/workspace/final"]
```

## 配置如何生效

这份配置启用 Bash、Python 和 TypeScript。运行 Python 需要执行端提供 Python 3，运行 TypeScript 需要支持类型擦除的 Node.js。可选的 `js` 入口使用独立的 JavaScript 解析方式。参见[执行脚本](../concepts/execution)。

多份配置按传入顺序合并。只有第一份文件能指定 `runtimes` 和 `backend`。后续文件可修改默认模板、模板内容和环境变量。表递归合并，数组整体替换。管理员通过独立的 [requirements.toml](./requirements) 设置不可放宽的上限。

创建实例时，宿主可显式指定 `runtimes` 或选择其他 `profile`。文件里的键统一使用下划线，例如 `default_permissions`。
