# 双 SDK 用法

从 Python 的 `best_vfs` 或 TypeScript 的 `best-vfs` 导入公开对象。可直接运行 [Python 示例](../examples/quickstart-py/main.py) 和 [TypeScript 示例](../examples/quickstart-ts/main.ts)。

## 本地安装

在仓库根目录执行下列命令构建发行包。另一个项目可从生成的本地文件安装，无需在注册表中查找。

```sh
uv build --package best-vfs --out-dir dist
pnpm install --frozen-lockfile --ignore-scripts
pnpm run pack:vfs
```

在使用方项目中按需要选择一条命令，把路径改为实际产物所在目录。

```sh
uv add /path/to/best/dist/best_vfs-0.1.1-py3-none-any.whl
pnpm add /path/to/best/dist/best-vfs-0.1.1.tgz
```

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

## 创建和授权

```python
from best_vfs import MemoryVolume, VfsPermissions, VirtualFileSystem, VolumeCapabilities

files = MemoryVolume({"guide": "intro"}, capabilities=VolumeCapabilities.read_write())
fs = VirtualFileSystem(
    {"/docs": files},
    permissions=VfsPermissions(deny_read=("/docs/private",), deny_write=("/docs/guide",)),
)
```

```ts
import { MemoryVolume, VirtualFileSystem, VolumeCapabilities } from "best-vfs";

const files = new MemoryVolume({ guide: "intro" }, { capabilities: VolumeCapabilities.readWrite() });
const fs = new VirtualFileSystem(
  { "/docs": files },
  { denyRead: ["/docs/private"], denyWrite: ["/docs/guide"] },
);
```

`VolumeMounts` 是绝对顶层路径到 `Volume` 实例的映射，创建时复制映射并保留实例引用。卷默认允许读取和列目录。能力字段为 `read`、`listdir` / `listDir`、`create`、`write`、`delete`、`rename`、`mkdir`、`rmdir`。只开放新增时使用 `VolumeCapabilities(create=True)` 或 `new VolumeCapabilities({ create: true })`。读拒绝同时阻止写入，按完整路径段匹配。

## 参考手册

- [SDK API 与自定义 Volume](../../../docs/vfs/api.md) 覆盖文件操作、参数、返回值与扩展契约。
- [卷与驱动](../../../docs/vfs/volumes.md) 列出数据源、视图和构造参数。
- [写入与冲突](../../../docs/vfs/permissions.mdx) 给出两端的条件写入示例。
