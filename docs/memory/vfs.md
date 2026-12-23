# 正文卷与授权视图

同一个系统里有两个不同的文件入口。宿主负责保护底层正文卷，Agent 只接触当前请求的只读视图。

如果还没有注册视图，先看[视图定义与目录示例](./views)。其中的两端完整程序演示了同一份挂载计划在本人、同事和没有读取权限的用户面前呈现的差异。

| 入口 | 文件内容 | 授权与写入 |
| --- | --- | --- |
| `VolumeMemoryFileStore` | 用正文 UTF-8 字节的 SHA-256 摘要命名的 Markdown 文件 | 专用卷需支持读取和条件创建。重复创建时校验已有内容，回读时校验摘要 |
| `MemoryViewVolume` | 按视图组织的子目录、动态 `index.md` 和已授权正文 | 每次列目录和读取都经过视图。写入、删除和重命名默认拒绝 |

## 选择正文存储

下列代码将正文交给专用内存卷。目录持久化可以用 Python 的 `storage_root` 或 TypeScript 的 `storageRoot`。语义数据库保留版本、来源、父记录、索引和消费进度。只备份正文卷无法恢复这些关系。

```python
from best_memory import BestMemory, VolumeMemoryFileStore
from best_vfs import MemoryVolume, VolumeCapabilities

bodies = MemoryVolume(capabilities=VolumeCapabilities(create=True))
app = BestMemory(files=VolumeMemoryFileStore(bodies), environ={})
```

```ts
import { BestMemory, VolumeMemoryFileStore } from "best-memory";
import { MemoryVolume, VolumeCapabilities } from "best-vfs";

const bodies = new MemoryVolume({}, { capabilities: new VolumeCapabilities({ create: true }) });
const app = new BestMemory({ files: new VolumeMemoryFileStore(bodies) });
```

## 挂载请求视图

以下片段假设宿主已经注册了名为 `docs` 的视图，并根据本次请求生成 `access`。挂载名 `/knowledge` 可替换。读写操作使用各自的 SDK，不经过跨语言代理。

```python
from best_memory import MemoryViewVolume
from best_vfs import VirtualFileSystem

view = await app.open_view("docs", access, None)
fs = VirtualFileSystem({"/knowledge": MemoryViewVolume(view)})
print(await fs.read_file("/knowledge/index.md"))
```

```ts
import { MemoryViewVolume } from "best-memory";
import { VirtualFileSystem } from "best-vfs";

const view = await app.openView("docs", access);
const fs = new VirtualFileSystem({ "/knowledge": new MemoryViewVolume(view) });
console.log(await fs.readFile("/knowledge/index.md"));
```

不同请求应重新打开视图。不要跨用户缓存目录或把底层正文卷一并挂载。需要向脚本提供文件时，按 [BestVFS 与 BestSandbox 的组合方式](../vfs/sandbox)传入同一文件系统。若后端会复制文件，执行期间撤回无法删除已复制的字节。
