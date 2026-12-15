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
from best_sandbox import DirectoryVolume, VolumeCapabilities

folder = Path("reports").resolve()
folder.mkdir(exist_ok=True)
volume = DirectoryVolume(folder, capabilities=VolumeCapabilities.read_write())
async with box.spawn(session_id="sales", mounts={"/workspace": volume}) as session:
    await session.write_file("/workspace/summary.txt", "10")
    Path("report.zip").write_bytes(await session.archive())
```
```ts [TypeScript]
import { mkdir, writeFile } from "node:fs/promises"
import { DirectoryVolume, VolumeCapabilities } from "best-sandbox"

await mkdir("reports", { recursive: true })
const volume = new DirectoryVolume("reports", {
  capabilities: VolumeCapabilities.readWrite()
})
const s = await box.spawn({
  sessionId: "sales", mounts: { "/workspace": volume }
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

## 传输与提交

创建沙箱时用 `workspace_mode` 或 `workspaceMode` 选择私有工作区的传输方式。默认 `sync` 将内容随请求发送，适合合计不超过 32 MiB 的小工作区。`incremental` 先列举可见路径、字节数和 SHA-256，每次仅按需传输缺失或变化的文件。每个文件最多 64 MiB，默认总量 256 MiB，最多 4,096 个条目。超过预算会在执行或提交前失败。增量模式要求双向传输，AgentEnv 不支持。

::: code-group
```python [Python]
from best_sandbox import Sandbox

box = Sandbox.create(workspace_mode="incremental", workspace_commit="manual")
async with box.spawn() as s:
    result = await s.bash('echo detail > "$BEST_SANDBOX_WORKSPACE/log"; exit 7')
    if result.exit_code == 7:
        await s.commit()
    else:
        await s.discard()
await box.close()
```

```ts [TypeScript]
import { Sandbox } from "best-sandbox"

await using box = Sandbox.create({ workspaceMode: "incremental", workspaceCommit: "manual" })
await using s = await box.spawn()
const result = await s.bash('echo detail > "$BEST_SANDBOX_WORKSPACE/log"; exit 7')
if (result.exitCode === 7) await s.commit()
else await s.discard()
```
:::

| 提交策略 | 暂存卷的行为 |
|---|---|
| `success` | 默认。只在正常退出 0 后回写 |
| `completed` | 接受完整非零退出结果，包括 Runner 已终止进程并返回完整文件树的超时 124。准备和回收分别使用传输预算 |
| `manual` | 与 completed 收集相同的结果。下一次执行前须 commit 或 discard，关闭会话会丢弃待提交的改动 |

取消、连接中断、没有终态、输出超限或分块校验失败时，不发布这次暂存结果。脚本主动退出 124 时超时标记为假。回写会逐文件校验原版本，支持删除及文件和目录互换。跨文件的写入并非原子事务。实时卷已完成的写入与宿主命令的外部副作用不会被撤销。

缓存仅属于本次会话。再次执行时仍会在宿主核对文件摘要，并在 Runner 中创建全新的可写副本。重用会话名不会沿用旧缓存。正常关闭会删除缓存，若宿主异常终止，应由运行环境回收临时目录。
