# Workspace 工作区

`/workspace` 是每次会话的默认可写目录。未指定挂载时，SDK 为每个会话创建一个全新的可读写内存卷。输入数据可以挂到单独的只读目录，让脚本只把最终成果写入工作区。

## 选择保留期限

| 需求 | 做法 |
|---|---|
| 仅在本轮脚本之间传文件 | 使用默认工作区 |
| 后续会话继续编辑 | 在 `spawn` 向 `/workspace` 挂入同一份已授权卷 |
| 保留某轮结果副本 | 调用 [snapshot](./archive) 等待已提交的脚本，再由宿主另存 ZIP |
| 在新后端继续运行项目 | 在新会话上调用 [restore](./archive#在新会话中恢复项目)，或在 `spawn` 时复用同一个 [VFS](../volumes/vfs) |

## 让下一轮读到本轮成果

下面使用已有的 [box](./sandbox) 和一个专用目录。首次运行后宿主目录中出现 `summary.txt`。下一次打开时在相同授权范围内挂载同一目录，即可读回 `10`。应用应按[存储键](./storage)选择目录并管理并发写入。

::: code-group
```python [Python]
from pathlib import Path
from best_sandbox import DirectoryVolume, Mount, VolumeCapabilities

folder = Path("reports").resolve()
folder.mkdir(exist_ok=True)
volume = DirectoryVolume(folder, capabilities=VolumeCapabilities.read_write())
async with box.spawn(session_id="sales", mounts=[Mount("/workspace", volume)]) as session:
    await session.write_file("/workspace/summary.txt", "10")
    Path("report.zip").write_bytes(await session.archive())
```
```ts [TypeScript]
import { mkdir, writeFile } from "node:fs/promises"
import { DirectoryVolume, Mount, VolumeCapabilities } from "best-sandbox"

await mkdir("reports", { recursive: true })
const volume = new DirectoryVolume("reports", {
  capabilities: VolumeCapabilities.readWrite()
})
const s = await box.spawn({
  sessionId: "sales", mounts: [new Mount("/workspace", volume)]
})
try {
  await s.writeFile("/workspace/summary.txt", "10")
  await writeFile("report.zip", await s.archive())
} finally {
  await s.close()
}
```
:::

## 常见误解

- 将 `/workspace` 放到 `Sandbox.create` 会失败。共享输入挂在 `create`，工作区绑定在 `spawn`。
- 一个会话中的文件可以跨脚本保留，解释器变量只在当前进程生效。脚本需要绝对工作区位置时读取 `BEST_SANDBOX_WORKSPACE`。
- 工作区始终采用[同步回写](../volumes/sync)。即使后端启用了 FUSE，失败的脚本也不会自动提交工作区文件。
- Python 的 `Workspace` 和 `temporary_workspace()` 用于受信宿主代码的临时目录管理，不提供进程隔离。
