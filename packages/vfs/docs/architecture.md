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

## 行为参考

- [合并与冲突处理](../../../docs/vfs/union.md)
- [读写与一致性](../../../docs/vfs/permissions.mdx)
- [缓存、大文件与快照](../../../docs/vfs/io.md)
- [双 SDK 用法](api.md)
