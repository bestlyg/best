# 选择卷与数据源

先判断文件由谁持有，再决定对外展示哪部分内容。数据源提供字节和版本，视图可以隐藏路径、合并来源、缓存内容。它们都实现 `Volume`，可以直接放进挂载表。

## 连接数据源

默认按只读接入。要写入，同时确认来源实现支持写操作、创建卷时已启用对应能力、文件系统未拒绝这条路径。基础内存操作无需额外驱动。

| 实现 | 用法 |
| --- | --- |
| `MemoryVolume` | 相对文件名到字符串或二进制的映射，自动建立父目录 |
| `DirectoryVolume` | 传入已存在的非根目录，权限选项同 MemoryVolume |
| [VersionedVolume](../store/integration) | 通过 BestStore 可选适配器挂载分支或固定版本。默认只读，显式开启写入后按文件提交 |
| `DatabaseVolume` | 依次传入绝对 SQLite 文件路径、非空命名空间和权限选项 |
| `HttpVolume` | 相对文件名到完整 URL 的映射，可选 headers。用完后 Python 调 `await volume.aclose()`，Node 调 `volume.close()` |
| `OpenDALVolume` | 传入 scheme、字符串配置和权限选项。S3 使用 `s3`，新增和更新需要服务支持条件写。不支持删除、重命名和删除目录 |
| `FsspecVolume` | Python 同步接口的文件系统实例和固定前缀，拒绝本地文件系统 |
| `GitVolume` | 本地仓库目录与完整提交 ID，不跟随分支变化 |
| `ArchiveVolume` | ZIP 二进制内容，按需解压并核对 CRC |

目录卷应指向应用专用目录。HTTP 映射只包含允许访问的 URL，认证头由应用管理，使用完要关闭客户端。要存储海量对象，优先限制存储前缀，再按需列目录。将对象存储接到 `OpenDALVolume` 时，先确认目标服务支持所需条件写操作。

## 组合视图

| 实现 | 构造方式与取舍 |
| --- | --- |
| `CompositeVolume` | 单段目录名到卷的映射 |
| `SubVolume` | 来源卷和非空相对目录 |
| `ManifestVolume` | 显示路径到二元组的映射，二元组依次为来源卷和来源文件相对路径 |
| `GeneratedVolume` | 文件名到无参生成函数的映射，可异步返回文本或二进制，默认总额度 8 MiB |
| `OverlayVolume` | 传入稳定的底层卷。与 GeneratedVolume 一样，可用 Python 的 `max_bytes` 或 Node 的第二个数字参数调整额度 |
| `CachedVolume` | 传入来源卷，Python 用 `max_bytes`、`ttl_ms`，Node 用 `{ maxBytes, ttlMs }`。读取 `cached_bytes` / `cachedBytes` 查看计费量，`invalidate()` 清空 |
| `UnionVolume` | 来源名到卷的有序映射，选项详见[目录合并](./union)。`origins` 接收卷内相对路径 |

需要保留多个来源的目录名时使用 `CompositeVolume`。需要让它们共享同一目录时使用 `UnionVolume`。要让调用方在不更改底稿的情况下编辑文件，选择 `OverlayVolume`。参阅[合并目录与写入目标](./union)。

## 安装可选依赖

| 可选功能 | Python 使用 uv | Node 使用 pnpm |
| --- | --- | --- |
| HTTP | `uv add 'httpx>=0.28,<1'` | 内置 HTTP 模块 |
| ZIP 只读和恢复 | 标准库 | `pnpm add 'yauzl@^3.4.0'` |
| 创建 ZIP | 标准库 | `pnpm add 'fflate@^0.8.4'` |
| OpenDAL | `uv add 'opendal>=0.48,<0.49'` | `pnpm add 'opendal@^0.50.0'` |
| fsspec | `uv add 'fsspec>=2024.6'` | 无此适配器 |
| SQLite | 标准库 | 内置 `node:sqlite`，在工作线程中访问 |
| Git | 系统 Git | 系统 Git |

Python 也声明了 `http`、`opendal` 和 `fsspec` extras。Node 的可选 peer 只在使用相关功能时需要。
