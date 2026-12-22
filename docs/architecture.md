# 从一条路径到多个数据源

应用把数据源组装为一棵文件树。文件名和目录结构由应用选择，调用者只需要知道绝对路径。使用 VFS 不需要 Docker、系统文件挂载、执行进程或远程服务。

## 分层

| 层 | Python | TypeScript | 职责 |
| --- | --- | --- | --- |
| 公共入口 | `__init__.py` | `index.mts` | SDK 导出 |
| 文件操作 | `vfs.py`、`policy.py` | `vfs.mts`、`policy.mts` | 解析挂载点、路径过滤、权限检查、搜索、快照 |
| 视图 | `views.py`、`union.py`、`cache.py` | 同名 `.mts` | 子目录、投影、融合、私有修改、缓存 |
| 卷契约 | `volumes.py` | `volumes.mts` | 相对路径、能力、目录项、版本和条件写入 |
| 数据源 | `volumes.py`、`archives.py`、`database.py`、`opendal.py`、`fsspec.py` | `volumes.mts`、`directory.mts`、`http.mts`、`archives.mts`、`database*.mts`、`opendal.mts` | 读写数据和翻译存储错误 |

两个 SDK 互不启动对方，运行时没有跨语言 RPC。共享内容是路径规则、[行为样本](../contracts/union.json)、SQLite 表结构与 ZIP 交换格式。脚本执行、资源隔离、系统挂载、后端同步和会话回收由上层处理。业务身份、目录授权和数据保留策略由调用方决定。

## 读取一次文件

```mermaid
sequenceDiagram
    participant A as 应用
    participant F as VirtualFileSystem
    participant U as UnionVolume
    participant B as base
    participant E as edits
    A->>F: readFile("/project/docs/a.md")
    F->>F: 校验绝对路径、挂载点和读取权限
    F->>U: read("docs/a.md")
    U->>B: 查找 docs 及其直接子项
    U->>E: 查找 docs 及其直接子项
    U->>U: 检查文件类型和重名策略
    U->>B: read("docs/a.md", maxBytes)
    B-->>F: 文件字节
    F-->>A: UTF-8 文本
```

挂载表中只有顶层名称。挂到 `/project` 后，卷接收的路径为 `docs/a.md`。根目录使用空字符串。要组合更深的树，可将多个视图嵌套起来。没有默认挂载，也没有针对工作目录的特殊处理。

## 怎样选择组合方式

将两份内容分别放进 `/catalog/a` 和 `/catalog/b`，用 `CompositeVolume`。只需要选定文件时，用 `ManifestVolume`，它允许同时改名和保留不同来源。需要将两棵文件树的同名目录融合时，用 `UnionVolume`。

| 路径 | base | edits | 严格模式可见结果 |
| --- | --- | --- | --- |
| `docs/a.md` | 有 | 无 | 来自 base |
| `docs/b.md` | 无 | 有 | 来自 edits |
| `archive/` | 目录 | 目录 | 递归融合 |
| `plan.md` | 文件 | 文件 | 访问该文件或列父目录时报冲突 |
| `notes` | 目录 | 文件 | 所有策略均拒绝歧义路径 |

- 默认 `conflict="error"`。选择 `first` 或 `last` 时，以来源声明顺序决定同名文件的优先级。来源名使用非空、非纯数字的单段名称，不含冒号。用 `origins(path)` 查询各来源，首项是当前可见来源。
- 同名目录合并发生在遍历时，不预读正文。列目录要缓冲该层并检查冲突。每层默认最多检查 100,000 项，可通过 `max_entries` / `maxEntries` 调整。直接查询内存卷中的路径按名称查找。其他卷可能需要逐层列目录，远程大目录应尽量限定前缀。
- `write_target` / `writeTarget` 指向可写来源。新增文件要求父目录已经存在于该来源。更新只允许操作该来源当前可见的文件。版本号包含来源，避免将一个来源的版本用于另一个来源。合并卷拒绝重命名，也拒绝因删除而露出同名下层文件。来源之间没有跨卷事务。
- 需要修改只读底稿时可用 `OverlayVolume`。它保留私有增改和删除标记，不回写底层。默认 8 MiB，底层应保持稳定，不支持新建目录。

## 读写与一致性

`commit` 使用来源版本。空版本只允许新建，有版本时要求匹配。普通 `writeFile` 在支持更新时先查询版本，再提交。应用若读过旧值并据此计算新值，应保存当时的版本并直接调用 `commit`。内存文件和可更新的目录文件使用内容摘要，SQLite 使用独立版本标记，远端对象可使用 ETag。这些值应作为不透明字符串传递。

`snapshot` 读取一个挂载点的可见内容。在内存中生成 ZIP，最多 4,096 项，未压缩数据共 32 MiB。恢复先验证归档、操作权限与已知版本，再逐项应用。默认拒绝覆盖非空挂载点。显式替换只替换可见内容。读取期间应保持来源稳定。多文件恢复中途遇到 I/O 故障可能已完成部分操作。

## 缓存与大文件

`CachedVolume` 为一个来源建立只读视图，可缓存完整目录、属性、整文件和指定区间。一次没有读完的目录不会进入缓存。默认 TTL 2 秒，单视图 16 MiB。各实例共享 128 MiB 的 LRU 预算，数据按实例分开。Python 在解释器内共享，Node 在同一 JS 隔离环境内共享。计费包含文件字节、键和估算的元数据开销，不能作为进程内存上限。超预算的单项跳过缓存。授权收窄应立即停止旧视图的访问并重建，外部修改后调用 `invalidate()` 或等待过期。

HTTP 分段读取按 256 KiB 对齐，有强 ETag 时复用已验证的块。单个 HTTP 范围请求可能回退到最多 8 MiB 的整文件读取。HTTP 的 HEAD、区间和回退请求共享 8 个并发槽及 32 MiB 在途预算。直接下载、外部存储 SDK 内部分配和调用者持有的结果另计。分块读取多次请求之间不提供文件快照，需要一致版本时应挂载不可变数据源。

更详细的调用方式见[双 SDK 用法](api.md)。
