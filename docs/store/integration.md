# 接入 VFS、Sandbox 和 Memory

宿主可以直接用 BestStore 保存历史。需要路径权限和文件操作时，再从 `best_store.vfs` 或 `best-store/vfs` 导入 [VersionedVolume](./api/versionedvolume)。BestStore 0.1.1 的适配器使用 BestVFS 0.1.2 新增的 `StreamVolume` 扩展入口。使用较早的 BestVFS 时，请先按[安装指南](./guide#安装)升级。文件视图和授权仍由 BestVFS 与宿主管理，执行环境由 BestSandbox 选择。

| 目标 | Python 参数 | TypeScript 参数 | 语义 |
| --- | --- | --- | --- |
| 当前分支 | `branch="main"` | `{branch: "main"}` | 默认只读，每次调用读取当时的分支头 |
| 固定提交 | `version=tip` | `{version: tip}` | 只读，一次任务保持相同内容。长期持有需 pin |
| 工作区 | `writable=True` | `{writable: true}` | 条件写入、删除、目录操作和重命名 |
| 正文或检查点 | `create_only=True` | `{createOnly: true}` | 只读、列目录和新建文件，禁止覆盖和删除 |

[Pi Coding Agent 扩展](../agents/pi#checkpoints)内置了按会话分支、保存和恢复的操作。DSH 宿主可通过 `SandboxHost` 的 `mounts` 注入可写版本卷，并在 `[sandbox]` 设置 `cwd = "/workspace"` 指向该卷。`pluginMounts` 只接收只读卷。外部挂载的历史由宿主维护，参见 [DSH 私有工作区](../agents/dsh-native#history)。

## 给每个任务独立分支

下例在已打开的 `store` 上运行。生产中请为每个任务分配唯一分支名，检查返回结果和允许发布的路径。示例只用会话文件 API，不启动计算实例。

```ts
import { Sandbox } from "best-sandbox";
import { VersionedVolume } from "best-store/vfs";

const base = await store.head();
await store.fork("task/42", base);
const work = new VersionedVolume(store, { branch: "task/42", writable: true });
const box = Sandbox.create({ mounts: { "/work": work } });
try {
  const session = await box.spawn();
  try {
    await session.vfs.writeFile("/work/report.md", "reviewed");
  } finally {
    await session.close();
  }
} finally {
  await box.close();
}
const result = await store.head("task/42");
console.log(await store.diff(base, result));
// 宿主确认允许发布后执行
await store.merge("main", base, result);
await store.deleteBranch("task/42", result);
```

```python
from best_sandbox import Sandbox
from best_store.vfs import VersionedVolume

base = await store.head()
await store.fork("task/42", base)
work = VersionedVolume(store, "task/42", writable=True)
box = Sandbox.create(mounts={"/work": work})
try:
    async with box.spawn() as session:
        await session.vfs.write_file("/work/report.md", "reviewed")
finally:
    await box.close()
result = await store.head("task/42")
print(await store.diff(base, result))
# 宿主确认允许发布后执行
await store.merge("main", base, result)
await store.delete_branch("task/42", result)
```

可写版本卷使用同步模式。脚本的写回以文件为单位，每次卷操作各自产生一次版本提交。遇到非零退出、超时、部分写回或未确认结果时，保留任务分支供检查，主分支保持原状。需要多文件整体生效时，将变更交给一次 `store.commit`，或审阅完成后一次合并任务分支。并行工作期间主分支可能前进，此时重新读取并审查目标版本。

## 检查点和记忆正文

在两个专用空库 `historyStore` 和 `bodyStore` 上创建卷，只有宿主持有它们。下面是 TypeScript 接线方式。

```ts
import { WorkspaceHistory } from "best-sandbox";
import { VolumeMemoryFileStore } from "best-memory";
import { VersionedVolume } from "best-store/vfs";

const history = new WorkspaceHistory(new VersionedVolume(historyStore, { createOnly: true }));
const files = new VolumeMemoryFileStore(new VersionedVolume(bodyStore, { createOnly: true }));
```

```python
from best_sandbox import WorkspaceHistory
from best_memory import VolumeMemoryFileStore
from best_store.vfs import VersionedVolume

history = WorkspaceHistory(VersionedVolume(history_store, create_only=True))
files = VolumeMemoryFileStore(VersionedVolume(body_store, create_only=True))
```

- `WorkspaceHistory.capture` 保存会话快照，`restore` 按清单恢复。检查点 ID、文件版本令牌和 Store 提交 ID 各自标识不同对象。仅需要返回某次提交时，可以直接从该提交分叉。
- 将 `files` 传入 BestMemory 的 `files` 选项。正文按内容摘要校验。证据链、撤回、空间和可见性仍由 Memory 处理。脚本只接触 [授权视图](../memory/views)，禁止挂载原始正文库。
- 分支名和内容摘要都不提供身份隔离。不同信任域应分开建库。Sandbox 会检查已挂载版本卷的存储路径与直挂目录是否重叠。宿主仍须检查未挂载的库和其他卷的授权。不要把 SQLite、磁盘块目录、连接串或对象存储客户端交给脚本。

## 已经使用 LayerFS

[LayerFS](https://github.com/Ephemeral-AI-Lab/layerfs) 已在宿主挂载出工作区时，可以将授权目录交给 [DirectoryVolume](../volumes/directory)，由现有执行后端运行脚本。先确认实际平台的挂载和写回行为，整卷直挂另有[平台与权限限制](../volumes/bind)。BestStore 提供独立的存储格式，当前没有 LayerFS 仓库格式互读或自动迁移。若采用外部工作区，由宿主负责它的生命周期。
