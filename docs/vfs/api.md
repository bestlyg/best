# Python 与 TypeScript API

[快速开始](./guide)使用独立包。Python 从 `best_vfs` 导入，TypeScript 从 `best-vfs` 导入。这里列出文件 SDK 的入口、类型、方法和返回值。会话、执行后端和脚本接口见 [BestSandbox](../sandbox)。

> 左侧导航已按功能分组拆出各公开符号的独立 API 详页（构造参数、字段类型、方法签名与源码定位），可从 [`VirtualFileSystem`](./api/virtualfilesystem)、[`Volume`](./api/volume)、[`VolumeCapabilities`](./api/volumecapabilities) 或左侧目录直接进入。

开发自定义卷时，扩展入口 `best_vfs.extension` 和 `best-vfs/extension` 中的 [StreamVolume](./api/streamvolume) 允许适配器声明存储位置。Python 用 `_storage_paths`（绝对 Path 序列）与 `_sources`，TypeScript 用 `storagePaths`（绝对路径数组）与 `sources`。实现目录枚举或列目录，并实现读取。上层据此检查底层数据和直挂目录的重叠。实际用法见 [版本卷](../store/integration)。

## 创建文件树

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
| `search_candidates(path, glob, pattern, limit)` | `searchCandidates(path, glob, pattern, limit, signal)` | 返回索引或目录遍历的候选，供宿主做最终筛选 |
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

## 参数、返回类型和工具函数

| Python | TypeScript | 说明 |
| --- | --- | --- |
| `VfsPermissions` | `VfsPermissions`、`VfsPolicy` | 只读拒绝规则。使用绝对路径列表限制读取和写入，详见[权限](./permissions) |
| `VolumeCapabilities` | `VolumeCapabilities`、`VolumeCapability` | 能力集合。TypeScript 另提供单个操作的字符串类型 |
| 关键字参数 | `VolumeOptions`、`VolumeReadOptions`、`VolumeCommitOptions` | 分别传入卷能力、单次读取上限、条件写入版本 |
| `UnionConflict` | `UnionConflict`、`UnionVolumeOptions` | 重名处理取 `error`、`first` 或 `last`。合并时还可选择目标和条目上限 |
| 关键字参数 | `CachedVolumeOptions` | 单视图缓存字节数和过期毫秒数，见[缓存](./io) |
| `FileNotFoundError`（内置） | `VolumeFileNotFoundError` | 来源找不到指定文件。权限拒绝和版本冲突需要分别处理 |
| `validate_volume_path(path)` | `validateVolumePath(path)` | 校验非空相对 POSIX 路径。挂载表使用的绝对路径不能传入 |
| `sha256_digest(data)` | `await sha256Digest(data)` | 输入字节，返回小写十六进制 SHA-256 摘要 |
| `VOLUME_MAX_BYTES` | `VOLUME_MAX_BYTES` | 默认传输上限，64 MiB |

各个卷的构造参数和可选依赖见[数据源与视图](./volumes)。查看实现可从 [Python 导出](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/__init__.py) 和 [TypeScript 导出](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/index.mts) 开始。

## 实现自己的 Volume

继承 `Volume` 并实现 `listdir` / `listDir` 和 `read`。返回直接子项 `VolumeEntry`，其中 `name` 是单段名称，`type` 是 `file` 或 `directory`，文件可带 `size` 与 `version`。属性 `VolumeFileStat` 使用 `is_dir` / `isDir`、`size` 和 `version`。未知大小应省略，不能用零代替。

路径通过 `validate_volume_path` / `validateVolumePath` 检查。请在来源读取前应用字节上限，支持大文件时覆盖范围读取并在 EOF 返回空字节。返回大目录时覆盖异步迭代。需要写入时显式开启对应能力并实现条件提交。示例见 [Python 测试](https://github.com/bestlyg/best/blob/main/packages/vfs/python/tests/test_vfs.py) 和 [Node 测试](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/test/vfs.test.mjs)。
