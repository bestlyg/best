# 实时卷的缓存与 I/O 限制

`ls -d */*/` 会先由 Shell 展开通配符。`find . -maxdepth 2` 会继续打开下一层目录，深度限制无法约束每一层有多少文件。假设根下有 1,000 个子目录，下一层就可能需要 1,000 次列举。先让卷在列举时返回类型和已知大小，再限制遍历总量，能减少逐文件查询并限制最坏情况下的工作量。

## 一次列举会发生什么

1. 宿主调用卷的 `iterdir` 或 `iterDir`。默认实现遍历 `listdir` 或 `listDir` 的结果。自定义卷可以按数据源的游标逐页产出 [VolumeEntry](./custom)。每一项都计入遍历上限，包括随后被权限过滤的项。
2. VFS 验证名称、类型、大小和重名，移除当前会话不可见的路径。SDK 在本次执行内保存有序条目和按名称查询的索引。先前列举过的父目录可以直接回答子项的类型、已知大小和不存在的路径。版本留在宿主。
3. Runner 按偏移取页。只读 FUSE 和 WinFsp 可以在本地缓存完整目录。系统的读目录缓冲区满时，下次从正确的位置继续。目录或文件大小已知时，查询属性可以直接命中本地索引。大小未知时才向宿主查询，避免用零替代未知大小。
4. 文件内容按偏移读取。[HTTP 卷](./http)优先用 HEAD 查询大小，按块请求 Range。源站提供强 ETag 时，在本次执行内保留版本并在读取时附加 If-Match。没有强版本的资源建议提供内容不可变的 URL。

## 设置预算

下面三份配置表达相同的限制。可以将 TOML 保存为 `sandbox.toml`，也可以直接把 `limits` 交给 `Sandbox.create`。示例同时把脚本时间限制为 20 秒，缓存与脚本运行时分别计量。

::: code-group
```toml [sandbox.toml]
[limits]
timeout = 20
process_cache_bytes = 67108864
execution_cache_bytes = 8388608
runner_cache_bytes = 4194304
cache_ttl_ms = 1500
io_concurrency = 4
io_inflight_bytes = 16777216
io_chunk_bytes = 131072
volume_fallback_bytes = 2097152
directory_page_entries = 128
volume_operations = 30000
volume_entries = 50000
```
```python [Python]
from best_sandbox import ResourceLimits, Sandbox

limits = ResourceLimits(
    timeout=20,
    process_cache_bytes=64 << 20,
    execution_cache_bytes=8 << 20,
    runner_cache_bytes=4 << 20,
    cache_ttl_ms=1500,
    io_concurrency=4,
    io_inflight_bytes=16 << 20,
    io_chunk_bytes=128 << 10,
    volume_fallback_bytes=2 << 20,
    directory_page_entries=128,
    volume_operations=30_000,
    volume_entries=50_000,
)
box = Sandbox.create(limits=limits)
```
```ts [TypeScript]
import { Sandbox, type ResourceLimits } from "best-sandbox"

const limits: ResourceLimits = {
  timeout: 20,
  processCacheBytes: 64 << 20,
  executionCacheBytes: 8 << 20,
  runnerCacheBytes: 4 << 20,
  cacheTtlMs: 1500,
  ioConcurrency: 4,
  ioInflightBytes: 16 << 20,
  ioChunkBytes: 128 << 10,
  volumeFallbackBytes: 2 << 20,
  directoryPageEntries: 128,
  volumeOperations: 30_000,
  volumeEntries: 50_000,
}
const box = Sandbox.create({ limits })
```
:::

读取文件时，Python 使用 `SandboxConfig.from_file("sandbox.toml").create()`，TypeScript 使用 `await (await SandboxConfig.fromFile("sandbox.toml")).create()`。请从各自的 SDK 导入 `SandboxConfig`。只有第一层 TOML 能设置 `[limits]`。配置文件已设置该表时，重复传入程序参数会报错。调用时的 `timeout` 只能缩短脚本时限。

## 默认值和计量范围

各字段都接收正整数。字节按原始数据计量，1 MiB 为 1,048,576 字节。完整取值范围见 [TOML 字段表](../toml/sandbox)、[Python ResourceLimits](../api/python/resourcelimits) 和 [TypeScript ResourceLimits](../api/typescript/resourcelimits)。

| 字段 | 默认值 | 作用 |
|---|---:|---|
| `process_cache_bytes` | 128 MiB | 同一个 SDK 运行环境内所有活动执行与卷共享的缓存额度 |
| `execution_cache_bytes` | 16 MiB | 一次脚本调用中的目录、元数据、固定版本、整读结果和 HTTP 块合计 |
| `runner_cache_bytes` | 8 MiB | 一次 Runner 执行按实时挂载数平分。只有只读 FUSE 和 WinFsp 使用这份索引 |
| `cache_ttl_ms` | 2,000 毫秒 | 目录及数据缓存的最长命中时间。可写卷目录最多保留 250 毫秒 |
| `io_concurrency` | 8 | SDK 允许同时处理的实时卷回调数 |
| `io_inflight_bytes` | 32 MiB | 处理中的请求合计可预留的逻辑数据字节数 |
| `io_chunk_bytes` | 256 KiB | 单次实时卷分块的上限，受在途额度约束。请求更小时可以少读 |
| `volume_fallback_bytes` | 8 MiB | 缺少范围能力时一次整读的上限，受在途额度约束。实时写入需要整文件读改写，也受此限制 |
| `directory_page_entries` | 256 | 一次目录回调最多返回的条目数，编码后的条目合计另限 1 MiB |
| `volume_operations` | 100,000 | 一次执行的实时卷操作总量。逐页列举、属性查询、分块读写及执行前的实时卷路径检查都计数 |
| `volume_entries` | 100,000 | 一次执行从各提供方取得的目录项总数。缓存命中不重复计数，过期或淘汰后重新列举会重新计数 |

同一 Python 解释器内的线程共享额度。Node.js 的共享范围是加载同一份 SDK 的 JavaScript 运行环境。独立进程、独立 Worker 和多份 SDK 不共享计数，部署时应根据进程与 Worker 数分配额度。并发会话的进程缓存、并发数、在途字节分别取活动配置中的最小上限。新请求需要等待空闲额度，单个请求已超过共享上限时直接报错。执行退出、异常或取消后释放该执行的缓存与配额。

## 选取合适的数值

- **目录很多**　先缩小挂载范围，按业务前缀拆分目录。SDK 对单目录构建有界快照后分批传给 Runner。单目录的在途预留取 4 MiB、整读上限和分块上限三者中的最大值，再受在途总量约束。每个条目按 192 字节加名称和版本的 UTF-8 字节数估算，另计目录路径和固定开销。调小页大小能减小传输帧，也会增加往返次数。多页快照放不进缓存时会明确失败。
- **大文件只读一小段**　提供 `size` 或轻量 `stat`，并实现 `read_range` 或 `readRange`。缺少范围能力时，宿主向提供方传递整读上限并复查结果。自定义卷应在分配或下载前检查上限。SDK 无法回收提供方在返回前已经自行分配的内存。
- **很多会话同时读取**　先看在途预留。普通范围读取预留一块，可能整读的请求按较大的额度预留。默认 32 MiB 在途预算最多同时容纳 4 个预留 8 MiB 的请求，即使并发数设置为 8。Runner 的单条回调通道会依次处理请求。
- **频繁修改**　可写卷不使用 Runner 目录缓存。通过同一 VFS 成功写入、重命名或删除后，SDK 让先前的目录索引失效。其他进程修改源站时可能在 TTL 内看到旧数据。版本冲突应由提供方在提交时原子检查。

缓存按最近最少使用顺序淘汰。普通数据放不下时可以跳过缓存，Runner 也可直接按页读取。HTTP 执行期间固定的版本记录不会因淘汰而丢失，无法保留时会拒绝操作。超过遍历或 I/O 额度会使本次执行失败，即使脚本忽略了文件系统错误，宿主仍可观察到失败。已经生效的实时写入无法保证回滚。

## 适用范围

| 入口 | 实际边界 |
|---|---|
| FUSE、WinFsp | 宿主预算、传输分页、分块读取及只读 Runner 索引。挂载需要对应的系统支持 |
| WebDAV、ProjFS | 共享宿主预算和分块回调。WebDAV 生成目录 XML，ProjFS 需要排序和对齐缓冲，单目录最多 4,096 项。两者不使用 FUSE 索引 |
| 同步卷、工作区、宿主直接调用文件 API | 不经过实时卷回调。同步视图、工作区传输和直接文件读取各有自己的大小限制 |
| 自定义后端 | 使用 SDK 回调时受宿主预算约束。自建执行端应校验协议并落实执行端的限额 |

缓存统计使用内容大小和索引开销估算。业务原始文件、URL 表、提供方预先构造的完整列表、序列化副本、系统缓存及解释器自身还会占用内存。若要限制整台机器的驻留内存，需要对 SDK 服务和来宾分别设置操作系统或容器限额。脚本的 `memory_bytes`、`cpu_seconds` 和 `timeout` 独立生效，平台差异见[资源隔离](../concepts/isolation)。
