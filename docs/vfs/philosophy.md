# BestVFS 的设计理念

**万物皆卷，一树通达。**

现代应用与 AI Agent 的数据从来不只躺在本地磁盘上：一份任务可能同时要读 Git 历史提交里的代码、对象存储里的报表、受保护 HTTP 接口里的文档、ZIP 归档和 SQLite 数据库，还要把草稿写回隔离工作区。如果为每一种数据源写一套文件接口、每换一个平台重做一遍权限和缓存，业务逻辑很快就会被存储细节淹没。

BestVFS 的回答很简单：**在应用进程内提供一套轻量、异步、零系统驱动的虚拟文件系统——把所有数据源抽象成同一种 `Volume` 契约，把所有组合与治理收进可叠加的视图与权限边界。**

## 一、四条核心设计原则 {#principles}

| 原则 | 我们怎么做 | 避免什么问题 |
| --- | --- | --- |
| **万物皆卷（Uniform Volume）** | 目录、内存、HTTP、OpenDAL、fsspec、Git、ZIP、SQLite 全部实现同一套相对路径 `Volume` 契约 | 避免业务层充斥 `if s3 / elif git / elif http` 的分支耦合 |
| **组合优于巨型抽象（Composable Views）** | 用 `CompositeVolume` 拼子树、`UnionVolume` 递归合并、`OverlayVolume` 写时复制、`SubVolume` 裁目录、`CachedVolume` 加缓存 | 避免把缓存、合并、写隔离硬编码进单个存储驱动 |
| **默认最小权限（Read-only First）** | 所有新卷默认只读，显式通过 `VolumeCapabilities` 逐项开放写入能力；`VfsPermissions` 在绝对路径层做不可绕过的拒绝校验 | 避免把宿主机目录或外部存储误暴露为全局可写 |
| **进程内零驱动（In-process & Zero Driver）** | 纯 Python / TypeScript 异步实现，不依赖 Docker、FUSE、WebDAV 或特权内核模块；需要跑脚本时再无缝交给 [BestSandbox](./sandbox) | 避免“只是想读几个文件，却要先起容器或装系统驱动” |

## 二、分层路径：应用如何穿过一棵虚拟文件树 {#layered-model}

BestVFS 严格分离**绝对路径路由**与**相对路径存储**：

```text
应用 / Agent（使用绝对逻辑路径，如 /project/docs/guide.md）
   │
   ▼
VirtualFileSystem   ── 校验规范化路径与 VfsPermissions（deny_read / deny_write）
   │                   按顶层挂载表（VolumeMounts）路由，剥离 /project 前缀
   ▼
组合视图层           ── UnionVolume / OverlayVolume / CompositeVolume / CachedVolume
   │                   处理目录合并、重名冲突策略、写时复制与有界缓存
   ▼
数据源卷层           ── Directory / Memory / Http / OpenDAL / Git / Archive / Database
                       只接收合法相对路径（docs/guide.md），按能力执行读写与范围读取
```

- **显式挂载，没有隐式默认卷**：不偷偷创建 `/workspace` 或读取当前工作目录，所有可见路径完全由宿主显式装配。
- **凭据留在宿主，路径面向业务**：对象存储密钥、HTTP Header、数据库连接全部封装在卷实例内部，调用方和上层 Agent 只面对干净的逻辑路径。
- **乐观版本控制防静默覆盖**：通过 `commit(path, data, version=token)` 校验版本令牌（`None` 表示仅允许新建），防止多协程或跨会话并发写覆盖彼此修改。

## 三、双语言同契约，一套底座服务全生态 {#ecosystem}

BestVFS 同时提供原生 Python（`best-vfs`）与 TypeScript（`best-vfs`）实现，共享同一组跨语言契约样本与快照格式（ZIP / SQLite），并且向上支撑整个 Best 生态：

- **独立使用**：任何 Python / Node 应用都可以只安装 `best-vfs`，直接获得统一的多源异步文件 API、流式分块读取与目录快照。
- **作为 [BestSandbox](./sandbox) 的文件层**：把同一棵 `VirtualFileSystem` 传给沙箱会话，由执行后端按环境选择 Bind / Sync / WebDAV / FUSE 投递给脚本，数据源适配器只写一次。
- **作为 [BestMemory](../memory/vfs) 的正文存储与授权目录视图**：既承载不可变记忆正文卷，也把按身份过滤后的 `/profile`、`/episodes`、`/skills` 投影成只读目录树供 Agent 像读普通文件一样浏览记忆。

---

### 继续深入

- **3 分钟跑通第一棵文件树**：[快速开始](./guide)
- **看清路径解析与对象生命周期**：[架构与路径](./architecture)
- **按数据源与组合方式选卷**：[选择卷与数据源](./volumes) · [合并目录与写入目标](./union)
- **查阅全部 26 个公开符号**：[API 手册](./api)
