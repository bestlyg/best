# 双语言 API

从 [BestStore](./api/beststore) 的异步 `open` 开始，用 `close` 释放资源。两个 SDK 共用对象格式。路径相对根目录，`list` 省略路径时列出根目录，`read` 的偏移和长度以字节为单位。文件条目的 `version` 表示文件对象 ID，`head` 返回整个提交的 ID。

| 场景 | Python | TypeScript |
| --- | --- | --- |
| 打开库 | `BestStore.open(path, blobs=...)` | `BestStore.open({path, blobs})`，见 [StoreOptions](./api/storeoptions) |
| 查看版本 | `head(branch)`、`describe(version)` | 同名 |
| 读取目录和文件 | `list(version, path)`、`stat(version, path)`、`read(version, path, offset, length)` | 同名，返回字节为 Buffer |
| 提交文件 | `commit(branch, expected, changes, message)`，值为文本、bytes 或 None | 同名，值为字符串、Uint8Array 或 null |
| 管理目录 | `mkdir`、`rmdir`、`rename` | 同名，仅接受空目录删除，移动目标必须不存在 |
| 分支 | `fork(name, version)`、`delete_branch(name, expected)` | `fork`、`deleteBranch` |
| 审阅和发布 | `diff(before, after)`、`merge(branch, expected, source, resolutions, message)` | 同名，来源为提交 ID |
| 保留和回收 | `pin(name, version)`、`unpin(name, expected)`、`gc()`、`stats()` | 同名 |
| 增量复制 | `sync_to(destination, version, branch, expected)` | `syncTo(destination, version, branch, expected)` |

引用条件失败或内容冲突会抛出 [StoreConflict](./api/storeconflict)。`paths` 包含需要选择的路径，传入路径到 `ours` 或 `theirs` 的映射后再次合并。快进和已合并的历史无需选择。详见 [冲突规则](./architecture)。

## 可选实现

- [DiskBlobs](./api/diskblobs) 和 [S3Blobs](./api/s3blobs) 由宿主创建并传给 Store。其读写方法服务于块存储协议，应用应通过 Store 操作文件。
- [VersionedVolume](./api/versionedvolume) 从 `best_store.vfs` 或 `best-store/vfs` 导入。Python 用关键字 `create_only`，TypeScript 将 `branch`、`version`、`writable` 或 `createOnly` 放进第二个选项对象。见 [完整接入示例](./integration)。
