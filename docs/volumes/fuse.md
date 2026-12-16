# FUSE 按需访问

当输入目录很大而脚本只读取少量文件时，可以让运行时通过 FUSE 把文件操作转发给宿主。一次脚本调用可能触发多次目录查询、元数据读取和数据读取。

## 优势与限制

- **优势**　文件操作可以按需触发宿主请求。卷支持范围读取时，脚本可直接定位到大文件中的少数区间。在支持实时写入的平台上，其他使用者可提前看见成果。
- **限制**　设备和库需要在执行端准备好。远程回调会放大多次小读的延迟，已写回的内容也可能在脚本失败后保留。
- **如何选择**　用一次真实访问对照源站请求数和下载字节数。若每次都顺序扫完整个小目录，先试[同步模式](./sync)。Mac 上只需要按需读时可直接用 [WebDAV](./webdav)。

## 哪些挂载实际使用 FUSE

| 挂载或环境 | 行为 |
|---|---|
| `/workspace` | 默认[同步](./sync)，可选[增量传输](../concepts/workspace#传输与提交) |
| 其他 `DirectoryVolume` | 使用[同步视图](./sync) |
| 允许读取的其他服务卷 | 后端选择 `fuse` 后，通过宿主回调访问 |
| macOS 上开放写操作的实时服务卷 | 不支持，请选择 `sync` 或默认的 [WebDAV](./webdav) 模式以同步回写 |
| [WSL2](../backend/wsl) | 在发行版中通过 Linux FUSE 挂载服务卷 |
| [WinFsp](../backend/winfsp) | 在原生 Windows 进程的执行目录中创建临时挂载点 |
| Docker、AgentENV | 使用同步模式 |

## 启用前的检查

在实际运行脚本的机器上准备挂载条件。[Linux](../backend/linux) 检查 `/dev/fuse`、libfuse 2 和卸载命令。[macOS](../backend/macos) 需要可用的 macFUSE 5。在 Windows 上，WSL2 需要在发行版内满足 Linux 条件，原生 FUSE 挂载需要安装 WinFsp 2.x 和使用本地 NTFS 临时目录。只读按需访问还可使用 [ProjFS](../backend/projfs)。

::: code-group
```python [Python]
from best_sandbox import local_backend
backend = local_backend(volume_mode="fuse")
```
```ts [TypeScript]
import { localBackend } from "best-sandbox"
const backend = localBackend({ volumeMode: "fuse" })
```
:::

将后端交给 Sandbox，并挂载实际的服务卷，例如 `MemoryVolume` 到 `/input`。只测试空工作区无法判断 FUSE 是否可用。用[实机探针](../testing#在指定后端运行)验证读取和卸载。

## 为什么通配符会触发大量请求

在 `assets` 下执行 `ls -d */*/` 时，Shell 先打开根目录，再遍历匹配的子目录，最后才运行 `ls`。`find . -maxdepth 2` 同样可能查询大量直接子项。文件名和类型可以在一次列举中一起返回。只读挂载的 Runner 可以用缓存回答属性查询，未命中时，宿主还能复用经过授权过滤的父目录索引。

若目录包含未知大小的文件，提供方应实现轻量 `stat`。只有默认整读能力的卷在查询大小时仍可能需要下载。缓存太小、条目太多、写操作或过期都会增加回调次数。限制遍历开销、调整页大小以及排查超限见[缓存与 I/O 限制](./budgets)。

[给 AI 一个统一的文件视图](../blog/ai-file-view#traversal)记录了同一棵目录树上两条命令的实际调用次数，以及为什么只列目录也会触发正文读取。

## 写入时序与性能

可写实时卷在脚本运行期间就可能提交修改，脚本随后失败也不能依赖回滚。需要成功后再提交时选择 Sync。对于自定义数据源，建议提供准确的 `stat.size` 与范围读取。若每次读取都下载整份远程文件，FUSE 可能比一次同步更慢。
