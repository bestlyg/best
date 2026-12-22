# BestVFS

BestVFS 用一套异步文件 API，把内存、目录、HTTP、对象存储和数据库组织成应用自己的文件树。Python 和 TypeScript 各自独立运行。使用者决定挂载点、可见路径和写入目标。空配置只包含根目录。

```mermaid
flowchart TD
    App[应用] --> FS["VirtualFileSystem · 绝对路径"]
    FS --> Policy["VfsPermissions · 路径过滤"]
    Policy --> Mount["显式挂载 /project"]
    Mount --> Union["UnionVolume · 同目录递归合并"]
    Union --> Base["只读卷 · catalog"]
    Union --> Draft["可写卷 · edits"]
    Base --> HTTP[HTTP / Git / ZIP]
    Draft --> Local[Memory / Directory / SQLite]
```

## 安装

Python 项目运行 `uv add best-vfs`，Node.js 项目运行 `pnpm add best-vfs`。可选依赖按数据源单独安装。使用 [BestSandbox](https://bestlyg.github.io/best/vfs) 时，可以把同一份文件树传给 `Sandbox.create`，已有的路径限制会随文件树进入会话。

## 在仓库里运行

开发环境使用 Python 3.12、Node.js 24、uv 和 pnpm 12。SDK 本身支持 Python 3.11+ 与 Node.js 22.19+。基础文件操作没有必装的第三方运行时依赖。当前在源码仓库内可直接运行两个独立示例。

```sh
git clone https://github.com/bestlyg/best.git
cd best
uv sync --locked
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build:vfs
(cd packages/vfs/examples/quickstart-py && uv run --locked python main.py)
(cd packages/vfs/examples/quickstart-ts && pnpm start)
```

## Python

```python
import asyncio
from best_vfs import MemoryVolume, UnionVolume, VirtualFileSystem, VolumeCapabilities


async def main():
    base = MemoryVolume({"docs/guide.md": "read only"})
    edits = MemoryVolume(
        {"docs/notes.md": "draft"}, capabilities=VolumeCapabilities.read_write()
    )
    files = UnionVolume({"base": base, "edits": edits}, write_target="edits")
    fs = VirtualFileSystem({"/project": files})
    await fs.write_file("/project/docs/result.md", "ready", exclusive=True)
    print(await fs.find("/project", "**/*.md"))


asyncio.run(main())
```

## TypeScript

```ts
import { MemoryVolume, UnionVolume, VirtualFileSystem, VolumeCapabilities } from "best-vfs";

const base = new MemoryVolume({ "docs/guide.md": "read only" });
const edits = new MemoryVolume(
  { "docs/notes.md": "draft" },
  { capabilities: VolumeCapabilities.readWrite() },
);
const files = new UnionVolume({ base, edits }, { writeTarget: "edits" });
const fs = new VirtualFileSystem({ "/project": files });
await fs.writeFile("/project/docs/result.md", "ready", { exclusive: true });
console.log(await fs.find("/project", "**/*.md"));
```

两段代码都能看到三份 Markdown 文件。新建的 `result.md` 只存在于 `edits`。对 `guide.md` 的覆盖会被拒绝。若要暂存对只读文件的修改，可以在外面包一层 `OverlayVolume`。

## 选用数据源

| 需要 | 实现 | 主要限制 |
| --- | --- | --- |
| 临时目录、测试 | `MemoryVolume` | 数据在进程内，默认只读 |
| 本地持久化 | `DirectoryVolume` | 专用目录，拒绝符号链接 |
| 文件与版本保存在 SQLite | `DatabaseVolume` | 绝对数据库路径和命名空间，适合单机 |
| 按清单访问 URL | `HttpVolume` | 只读，服务端的 Range 和 ETag 决定分段能力 |
| Git 中的固定版本 | `GitVolume` | 只读，需要本地 Git 仓库和完整提交 ID |
| 内存 ZIP | `ArchiveVolume` | 只读，解压内容有上限 |
| S3 等对象存储 | `OpenDALVolume` | 按需安装绑定，写入取决于具体服务的条件写能力 |
| 复用 Python 生态的文件系统 | `FsspecVolume` | Python 独有，只读，限定前缀 |
| 同名目录递归合并 | `UnionVolume` | 默认重名文件报错，写入必须指定来源 |
| 多卷分别放入子目录 | `CompositeVolume` | 只读，各来源占一个子目录 |
| 只露出目录或指定文件 | `SubVolume`、`ManifestVolume` | 只读，可在清单中改名 |
| 计算生成文件 | `GeneratedVolume` | 固定路径，首次成功读取后保留结果 |
| 私有写入层 | `OverlayVolume` | 暂存文件增改和删除，底层应保持稳定 |
| 降低重复查询开销 | `CachedVolume` | 只读，外部变更需要失效或等待 TTL |

## 继续阅读

- [架构与职责](https://github.com/bestlyg/best/blob/main/packages/vfs/docs/architecture.md)介绍文件路径、授权、缓存和组合方式。
- [双 SDK 用法](https://github.com/bestlyg/best/blob/main/packages/vfs/docs/api.md)介绍挂载、读写、来源、分块、快照、可选依赖和自定义 Volume。
- [安全边界](https://github.com/bestlyg/best/blob/main/packages/vfs/SECURITY.md)说明路径授权和可信输入的条件。
- [开发与验证](https://github.com/bestlyg/best/blob/main/packages/vfs/AGENTS.md)列出测试、构建和打包命令。

本项目使用 MIT 许可证，部分实现和测试提取自 [BestSandbox](https://github.com/bestlyg/best-sandbox/tree/485a720)。两个 SDK 都不依赖沙箱服务。
