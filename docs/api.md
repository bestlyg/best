# 双 SDK 用法

从 Python 的 `best_vfs` 或 TypeScript 的 `best-vfs` 导入公开对象。可直接运行 [Python 示例](../examples/quickstart-py/main.py) 和 [TypeScript 示例](../examples/quickstart-ts/main.ts)。

## 本地安装

在仓库根目录执行下列命令构建发行包。另一个项目可从生成的本地文件安装，无需在注册表中查找。

```sh
uv build --package best-vfs --out-dir dist
pnpm install --frozen-lockfile --ignore-scripts
pnpm run pack:ts
```

在使用方项目中按需要选择一条命令，把路径改为实际产物所在目录。

```sh
uv add /path/to/best-vfs/dist/best_vfs-0.1.0-py3-none-any.whl
pnpm add /path/to/best-vfs/dist/best-vfs-0.1.0.tgz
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

## VirtualFileSystem

除挂载和卸载以外，普通方法都需 await，流式方法使用异步迭代。

| Python | TypeScript | 语义 |
| --- | --- | --- |
| `mount(path, volume)` | `mount(path, volume)` | 增加顶层挂载，重名拒绝 |
| `unmount(path)` | `unmount(path)` | 解除绑定，卷仍由调用方管理 |
| `listdir(path, limit)` | `listDir(path, limit)` | 返回排序后的直接子项，默认上限 100,000 |
| `iterdir(path)` | `iterDir(path)` | 按来源顺序迭代，检查重复名称会保留已见名称 |
| `stat(path)` | `stat(path)` | 返回类型和可用的大小、版本 |
| `find(path, glob, limit=4096)` | `find(path, glob, undefined, 4096)` | 返回绝对文件路径，扫描超限会报错 |
| `read_file(path)` | `readFile(path)` | UTF-8 文本，非法编码报错 |
| `download(path, max_bytes=n)` | `download(path, n)` | 二进制，单次最多 `VOLUME_MAX_BYTES` 即 64 MiB |
| `read_range(path, offset, length)` | `readRange(path, offset, length)` | 按字节读取，偏移从 0 开始 |
| `iter_bytes(path, chunk_bytes=n)` | `iterBytes(path, n)` | 分块迭代，默认 256 KiB，无原生范围能力时整文件回退最多 8 MiB |
| `write_file(path, text, exclusive=True)` | `writeFile(path, text, { exclusive: true })` | UTF-8 新建，省略 exclusive 时允许更新 |
| `upload(path, data)` | `upload(path, data)` | 同上，传入 bytes 或 Uint8Array，返回版本 |
| `commit(path, data, version=token)` | `commit(path, data, { version: token })` | 按版本更新，None / null 仅允许新建 |
| `mkdir(path)` | `mkdir(path)` | 创建单层目录 |
| `remove(path, directory=True)` | `remove(path, true)` | 删除空目录，省略标志删除文件 |
| `rename(source, target)` | `rename(source, target)` | 同一挂载点内移动文件，不能覆盖目标 |
| `snapshot(mount)` | `snapshot(mount)` | 导出该挂载点可见数据的 ZIP |
| `restore(data, mount="/docs", replace=True)` | `restore(data, { mount: "/docs", replace: true })` | 显式允许替换，默认只接受空目标 |

`find` 的 glob 相对起始目录，默认 `**/*`。单星号和问号匹配路径段内的任意字符序列和单个字符，独立的 `**` 匹配零或多个路径段。第三个参数 `pattern` 只传给支持索引的来源作为提示，文件内容匹配由调用方核实。扫描有 4 MiB 路径预算，条目上限包括访问的目录和未匹配项。TypeScript 可在第五个参数传入 AbortSignal。

## 常用卷构造参数

| 实现 | 用法 |
| --- | --- |
| `MemoryVolume` | 相对文件名到字符串或二进制的映射，自动建立父目录 |
| `DirectoryVolume` | 传入已存在的非根目录，权限选项同 MemoryVolume |
| `DatabaseVolume` | 依次传入绝对 SQLite 文件路径、非空命名空间和权限选项 |
| `HttpVolume` | 相对文件名到完整 URL 的映射，可选 headers。用完后 Python 调 `await volume.aclose()`，Node 调 `volume.close()` |
| `OpenDALVolume` | 传入 scheme、字符串配置和权限选项。S3 使用 `s3`，新增和更新需要服务支持条件写。不支持删除、重命名和删除目录 |
| `FsspecVolume` | Python 同步接口的文件系统实例和固定前缀，拒绝本地文件系统 |
| `GitVolume` | 本地仓库目录与完整提交 ID，不跟随分支变化 |
| `ArchiveVolume` | ZIP 二进制内容，按需解压并核对 CRC |
| `CompositeVolume` | 单段目录名到卷的映射 |
| `SubVolume` | 来源卷和非空相对目录 |
| `ManifestVolume` | 显示路径到二元组的映射，二元组依次为来源卷和来源文件相对路径 |
| `GeneratedVolume` | 文件名到无参生成函数的映射，可异步返回文本或二进制，默认总额度 8 MiB |
| `OverlayVolume` | 传入稳定的底层卷。与 GeneratedVolume 一样，可用 Python 的 `max_bytes` 或 Node 的第二个数字参数调整额度 |
| `CachedVolume` | 传入来源卷，Python 用 `max_bytes`、`ttl_ms`，Node 用 `{ maxBytes, ttlMs }`。读取 `cached_bytes` / `cachedBytes` 查看计费量，`invalidate()` 清空 |
| `UnionVolume` | 来源名到卷的有序映射，选项详见[目录合并](architecture.md#怎样选择组合方式)。`origins` 接收卷内相对路径 |

## 实现自己的 Volume

继承 `Volume` 并实现 `listdir` / `listDir` 和 `read`。返回直接子项 `VolumeEntry`，其中 `name` 是单段名称，`type` 是 `file` 或 `directory`，文件可带 `size` 与 `version`。属性 `VolumeFileStat` 使用 `is_dir` / `isDir`、`size` 和 `version`。未知大小应省略，不能用零代替。

路径通过 `validate_volume_path` / `validateVolumePath` 检查。请在来源读取前应用字节上限，支持大文件时覆盖范围读取并在 EOF 返回空字节。返回大目录时覆盖异步迭代。需要写入时显式开启对应能力并实现条件提交。示例见 [Python 测试](../python/tests/test_vfs.py) 和 [Node 测试](../typescript/test/vfs.test.mjs)。
