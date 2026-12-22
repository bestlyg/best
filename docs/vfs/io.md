# 大文件、缓存与快照

## 按需读取

读取文件头可以用 `await fs.read_range("/assets/data.csv", 0, 4096)` 或 `await fs.readRange("/assets/data.csv", 0, 4096)`。这里的数字表示字节数，UTF-8 字符可能跨越分块边界。处理文本时使用增量解码器。

处理整份大文件时，逐块消费数据。不要把每一块都放进数组再拼接。目录遍历可改用 `iterdir` 或 `iterDir`，避免一次请求完整的排序列表。

```python
total = 0
async for block in fs.iter_bytes("/assets/data.csv", chunk_bytes=256 * 1024):
    total += len(block)
```

```ts
let total = 0;
for await (const block of fs.iterBytes("/assets/data.csv", 256 * 1024)) {
  total += block.byteLength;
}
```

## 缓存与失效

`CachedVolume` 为一个来源建立只读视图，可缓存完整目录、属性、整文件和指定区间。一次没有读完的目录不会进入缓存。默认 TTL 2 秒，单视图 16 MiB。各实例共享 128 MiB 的 LRU 预算，数据按实例分开。Python 在解释器内共享，Node 在同一 JS 隔离环境内共享。计费包含文件字节、键和估算的元数据开销，不能作为进程内存上限。超预算的单项跳过缓存。授权收窄应立即停止旧视图的访问并重建，外部修改后调用 `invalidate()` 或等待过期。

HTTP 分段读取按 256 KiB 对齐，有强 ETag 时复用已验证的块。单个 HTTP 范围请求可能回退到最多 8 MiB 的整文件读取。HTTP 的 HEAD、区间和回退请求共享 8 个并发槽及 32 MiB 在途预算。直接下载、外部存储 SDK 内部分配和调用者持有的结果另计。分块读取多次请求之间不提供文件快照，需要一致版本时应挂载不可变数据源。

## 导出和恢复

`snapshot` 读取一个挂载点的可见内容。在内存中生成 ZIP，最多 4,096 项，未压缩数据共 32 MiB。恢复先验证归档、操作权限与已知版本，再逐项应用。默认拒绝覆盖非空挂载点。显式替换只替换可见内容。读取期间应保持来源稳定。多文件恢复中途遇到 I/O 故障可能已完成部分操作。

例如，在同一挂载表下准备一个空的可写目标卷 `/copy`，然后从 `/docs` 导出。卷的访问规则与驱动配置由应用决定，快照只传递可见的目录和文件。

```python
data = await fs.snapshot("/docs")
await fs.restore(data, mount="/copy")
```

```ts
const data = await fs.snapshot("/docs");
await fs.restore(data, { mount: "/copy" });
```

Node 的 ZIP 依赖见[安装可选依赖](./volumes#安装可选依赖)。跨语言传输时保留原始 ZIP 字节。
