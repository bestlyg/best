<script setup>
import DecisionDiagram from "../.vitepress/theme/DecisionDiagram.vue"
</script>

# Workspace 工作区

`/workspace` 是每次会话的默认可写目录。未指定挂载时，SDK 为每个会话创建一个全新的可读写内存卷。输入数据可以挂到单独的只读目录，让脚本只把最终成果写入工作区。

## 选择保留期限

<div class="choice-table">

| 数据来源 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| 默认内存卷 | 每次 `spawn` 自动分配私有可写空间，适合让同一会话中的脚本接力处理临时文件 | 新会话不会自动续用，即使会话编号相同。结束前要取回需要保留的文件 |
| [绑定工作区卷](#让下一轮读到本轮成果) | 在 `spawn` 向 `/workspace` 挂入已有可写卷，或复用[项目 VFS](../volumes/vfs)。后续会话能继续编辑同一份文件 | 保留期限取决于卷。并发编辑可能冲突，宿主要按授权范围隔离路径 |
| [从快照恢复](./archive#在新会话中恢复项目) | 让多个会话从同一份项目副本独立开始，也能在另一个后端继续运行 | 需要另存并恢复数据，后续修改不会自动同步给其他副本 |

</div>

Python 还有宿主侧的 [Workspace](../api/python/workspace) 和 [temporary_workspace](../api/python/temporary-workspace)。前者操作指定目录，后者在退出上下文时自动清理。它们适合受信代码准备文件，不提供脚本隔离。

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
- 后端启用 FUSE 后，工作区仍然先暂存改动。是否保留非零退出时的文件由提交策略决定。

## 传输与提交

创建沙箱时用 `workspace_mode` / `workspaceMode` 控制 **如何传输**，用 `workspace_commit` / `workspaceCommit` 控制 **何时回写**。两项可以独立选择。例如反复执行大型项目可以用增量传输，同时保留默认的成功才提交。

<div class="choice-table">

| 传输方式 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| `sync` | 默认随每次请求发送当前工作区，适合小型或只执行一次的任务。无需复用缓存 | 每次都要准备所有可见文件。单卷最多 4,096 个条目、32 MiB 正文 |
| `incremental` | 按路径、大小和 SHA-256 核对内容，仅传输缺失或改变的文件。适合同一会话内反复修改少量源码 | 每轮仍需列举并核对摘要。需要双向通道，AgentENV 不支持。单文件最多 64 MiB，默认总量 256 MiB，最多 4,096 项 |

</div>

只有 `/workspace` 可使用增量传输，其余卷按[挂载模式](../volumes/modes)处理。增量模式的准备与回收各自计算[传输时限](./execution#文件传输与执行时限)。文件超出预算时会在执行或提交前失败。

### 选择提交策略 {#commit}

假设测试脚本写出报告后主动退出，退出码是 `7`。默认策略跳过回写，`completed` 尝试保留报告，`manual` 允许应用先看到退出码再决定。

<DecisionDiagram
  title="暂存文件何时回写？"
  :steps="[
    ['结果完整且输出未超限？', '否', '不发布暂存差异', '是'],
    ['脚本正常退出或已确认超时？', '否', '不发布暂存差异', '是'],
    ['选用 manual？', '是', '等待 commit 或 discard', '否'],
    ['策略为 completed 或脚本成功退出？', '否', '跳过回写', '是'],
  ]"
  end="校验版本，逐项回写"
/>

这里的正常退出包括脚本主动返回非零退出码。确认超时要求 Runner 同时返回超时标记、退出码 `124` 和完整文件树。`commit()` 与自动回写执行相同的版本检查。实时卷已经完成的写入不经过这条流程。

<div class="choice-table">

| 提交策略 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| `success` | 默认只在正常退出 0 后回写，适合后续步骤只应读到成功产物的流水线 | 非零退出时写入暂存卷的诊断文件也会丢弃。需要时从标准错误取回摘要 |
| `completed` | 保留完整的非零退出结果，适合测试失败后继续收集报告。若 Runner 在超时后返回退出码 124 和完整文件树，也会提交 | 可能保留只写了一半的文件。下游使用前应核对退出状态和产物内容 |
| `manual` | 与 `completed` 收集相同的结果，应用可根据退出码和输出决定调用 `commit()` 或 `discard()` | 有待处理结果时，下一次执行前必须先作决定。关闭会话会丢弃待提交的改动 |

</div>

下面的程序只保留退出码为 7 时生成的诊断文件。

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

### 回写与缓存的边界

取消、连接中断、没有终态、输出超限或分块校验失败时，不发布这次暂存结果。脚本主动退出 124 时超时标记为假。回写会逐文件校验原版本，支持删除及文件和目录互换。跨文件的写入并非原子事务。实时卷已完成的写入与宿主命令的外部副作用不会被撤销。

缓存仅属于本次会话。再次执行时仍会在宿主核对文件摘要，并在 Runner 中创建全新的可写副本。重用会话名不会沿用旧缓存。正常关闭会删除缓存，若宿主异常终止，应由运行环境回收临时目录。
