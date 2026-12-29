# Volume 文件卷

卷为一组文件提供统一的读写接口。应用可以把内存数据、本地目录或 HTTP 响应交给同一段分析脚本。脚本只知道文件名，宿主持有数据来源和访问凭据。

卷决定数据来源。脚本运行前是否复制全部文件、什么时候提交写入，见[选择挂载模式](./modes)。

## 如何选择

先问数据由谁保管、脚本需要哪些操作。下表中的卷都实现了 `Volume`，也可以由应用提供自己的实现。点击卷名查看用法。已有 rclone 配置时，可以复用[挂载点或本机只读网关](./rclone)。

<div class="choice-table">

| 卷实现 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [版本卷](../store/integration) | 可选包 BestStore 的 <code>VersionedVolume</code> 挂载分支或历史版本，适合并行任务与审阅 | 默认只读。写入需显式开启并使用同步模式，宿主决定何时合并 |
| [内存卷](./memory) | `MemoryVolume` 直接接收一组小文件，适合一次性参数和测试数据。复用对象可在进程内共享 | 内容占用宿主内存，进程结束即丢失。共享可写对象会让其他会话看见修改 |
| [目录卷](./directory) | `DirectoryVolume` 直接复用宿主目录，文件随磁盘保留，适合本机项目和后续编辑 | 要维护专用目录和并发写入。同步大目录成本高，[bind](./bind) 需授权整个目录 |
| [HTTP 卷](./http) | `HttpVolume` 把审核过的 URL 映射为只读文件，适合发放少量下载链接 | 目录由映射固定，无法回写。可用性、分段读取和版本一致性取决于源站 |
| [OpenDAL 卷](./opendal) | `OpenDALVolume` 复用对象存储的前缀和凭据配置，适合跨机器保存成果 | 需额外安装宿主绑定。存储服务决定持久性和条件写入能力，适配器不支持删除或改名 |
| [fsspec 卷](./fsspec) | `FsspecVolume` 把现有 Python 文件系统的一个前缀作为只读卷 | 仅 Python。依赖驱动提供准确大小和区间读取，列目录可能一次加载全部子项 |
| [清单卷](./manifest) | `ManifestVolume` 只公开宿主选中的文件，可以跨卷重命名 | 映射固定，源内容仍可变化。每个别名都要单独授权 |
| [生成卷](./generated) | `GeneratedVolume` 首次读取时调用宿主函数生成文件 | 结果占宿主内存。同步挂载会在脚本启动前读取全部可见文件 |
| [子目录卷](./sub) | `SubVolume` 将来源卷中的一个目录作为只读根 | 该目录下后续新增的文件也可见，需授权整棵子树 |
| [组合卷](./composite) | `CompositeVolume` 把多个来源放到互不重叠的一级子目录 | 只读。每个目录绑定一个卷，不合并同名路径 |
| [写时复制卷](./overlay) | `OverlayVolume` 保留私有文件修改和删除记录，原卷不变 | 限定已有目录。无改名、建删目录或自动合并，修改随实例释放 |
| [ZIP 归档卷](./archive) | `ArchiveVolume` 直接查看内存中的 ZIP，保留空目录 | 首次访问建立目录索引，读取时才解压并校验选中的文件。只读，解压后累计最多 32 MiB |
| [Git 版本卷](./git) | `GitVolume` 读取本地仓库中固定提交的普通文件 | 依赖宿主 Git。只读，跳过链接和子模块，清单最多 4 MiB |
| [SQLite 文件卷](./database) | `DatabaseVolume` 在 SQLite 中按命名空间持久保存文件和版本 | 默认只读。使用专用库，单文件原子更新，写入受 SQLite 锁约束 |
| [历史版本](./history) | `WorkspaceHistory.open` 只读打开指定版本，分块验证 | 清单和数据块需由宿主保留，恢复可写副本需另行调用 restore |
| [自定义卷](./custom) | 继承 `Volume`，从业务接口动态列出允许访问的文件，可按请求读取或更新 | 应用要维护授权、路径映射、版本冲突和服务故障处理 |

</div>

例如，同一份月报可以先用内存卷传给脚本。如果同事要在另一台机器上继续编辑，可把工作区打包后写入对象存储。如果他们只需下载定稿，给 HTTP 卷配置一个不可变的下载地址即可。

## 给 AI 一个可编辑的任务目录

宿主把已授权的子目录、定稿文件和动态计算的参数分别映射为 `data`、`output`、`params`，再用组合卷放到 `/task` 下。最外层用写时复制卷接收脚本修改。两个独立示例 [Python](https://github.com/bestlyg/best/tree/main/packages/sandbox/examples/volumes-py) 和 [TypeScript](https://github.com/bestlyg/best/tree/main/packages/sandbox/examples/volumes-ts) 展示原文件保留 `21`，脚本的副本变为 `42`。

这些卷使用 SDK 的 `mounts` 参数创建。TOML 的 `[sandbox.mounts]` 声明仍只接受本地目录。清单、生成文件、ZIP、Git 和历史版本的内存索引限制每条路径最多 256 段、4,096 个 UTF-8 字节。构造卷时的容量限制和[实时访问预算](./budgets)分别约束宿主持有的数据和执行中的读写。

## 从原始数据到脚本视图

[VFS](./vfs) 根据[挂载表](./vfs#bindings)把多个卷组成一个文件视图。传入 `{"/input": source}` 后，宿主查询 `/input/plan.txt` 时，会话先核对[权限](../concepts/permissions)和[卷能力](./capabilities)，再让 `source` 读取 `plan.txt`。宿主直接调用卷的底层方法时不经过会话策略，因此面向用户的读写入口应走 Session。

脚本运行时，[Sync](./sync) 在启动前读取可见文件，macOS 默认的 [WebDAV](./webdav)、原生 Windows 的 [ProjFS](../backend/projfs) 和 Linux 默认的 [FUSE](./fuse) 在实际访问时请求文件内容。脚本中同样可以写 `cat input/plan.txt`。物理目录默认同步，所有同步卷都可选[增量传输](../concepts/workspace#传输与提交)。

## 实现接口前先确定语义

一个只读卷至少实现 `listdir` / `listDir` 和 `read`。`VolumeEntry` 用 `name` 和 `type` 描述直接子项，文件还可提供 `size`。读取文件返回字节。`stat` 可以提供文件大小和版本。要支持修改已有文件，还要提供有版本检查的 `commit`。

如果脚本只需要一份汇总数据，先在宿主生成小文件并挂载内存卷。只有需要动态列举、分段读取或写回源系统时，才需要实现新的提供方。
