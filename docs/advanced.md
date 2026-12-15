# 按任务查找

以一个报表 Agent 为例。用户上传 CSV，Agent 先用 Bash 检查表头，再让 Python 生成报表。你需要决定两次调用共享哪些数据、谁能读取结果，以及用户取消生成后如何处理已写入的文件。

需要了解对象之间的关系时，先看[核心概念](./concepts)。查询单个类或函数时，直接打开 [TypeScript 符号索引](./api/typescript#符号索引)或 [Python 符号索引](./api/python#符号索引)。

## 先确定对象的生命周期

| 需要做的决定 | 对应概念 | 报表任务中的选择 |
|---|---|---|
| 哪些资源可以复用 | [Sandbox](./concepts/sandbox) | 同一授权范围共享后端与公共输入 |
| 哪些任务能复用存储和空闲实例 | [Identity](./concepts/identity) | 按授权范围分配稳定的隔离键，临时任务可省略 |
| 哪些调用共用文件 | [Session](./concepts/session) | 同一轮的 Bash 与 Python 绑定同一会话 |
| 回调如何知道当前任务 | [Scope](./concepts/scope) | 用 `sandboxId` 关联日志，用 `executionId` 定位本次成果 |
| 如何在多个后端间复用项目 | [VFS](./volumes/vfs) 与 [工作区快照](./concepts/archive) | 为新会话挂载同一项目卷，或恢复先前保存的 ZIP |
| 如何接入对象存储 | [OpenDALVolume](./volumes/opendal) | 把任务专用的 S3 前缀挂到只读目录 |
| 如何运行脚本并读取结果 | [执行脚本](./concepts/execution) | 选择 Bash、Python、TypeScript 或 JavaScript，设置超时并检查退出码 |
| 如何传递运行参数 | [环境变量](./concepts/environment) | 把文件路径和任务标签交给脚本与宿主命令 |
| 如何响应用户点击停止 | [取消调用](./concepts/cancellation) | 用调用 ID 找到任务，等待取消完成后清理 |

## 用一个最小会话运行各页示例

下方是各篇中 `box` 和 `s` 的来源。标明“使用已有 box”的片段放在打开会话之前，由片段自己调用 `spawn`。标明“在会话 s 中运行”的片段放在会话内部。带有完整 `Sandbox.create` 的示例可自行创建入口。TypeScript 的 `import` 必须放在模块顶层。

::: code-group
```python [Python]
import asyncio
from best_sandbox import Sandbox

async def main():
    box = Sandbox.create()
    try:
        # 使用已有 box 的片段可替换下面的 async with 及其内容
        async with box.spawn() as s:
            # 在会话 s 中运行的片段放在这里
            print(await s.listdir("/workspace"))
    finally:
        await box.close()

asyncio.run(main())
```
```ts [TypeScript]
import { Sandbox } from "best-sandbox"

const box = Sandbox.create()
try {
  // 使用已有 box 的片段可替换下面的 spawn 和内部 try/finally
  const s = await box.spawn()
  try {
    // 在会话 s 中运行的片段放在这里
    console.log(await s.listDir("/workspace"))
  } finally { await s.close() }
} finally { await box.close() }
```
:::

首次运行应得到空列表。先用[快速接入](./guide#生成一份报告)中的完整程序确认本机后端可用，再替换某一步。

## 让输入和产物走不同的路径

1. **导入原始数据**。把 CSV 放进只读[卷](./volumes/volume)，通过 [挂载表](./volumes/vfs#bindings) 挂到 `/input`。由[卷能力](./volumes/capabilities)限制操作，再用[权限规则](./concepts/permissions)过滤不应出现的路径。
2. **运行分析**。把中间结果放在 [Workspace](./concepts/workspace)。同会话的脚本可通过文件传值。了解 [Sync](./volumes/sync)、[WebDAV](./volumes/webdav)、[ProjFS](./backend/projfs) 和 [FUSE](./volumes/fuse) 的访问与提交时机后，再决定数据源怎样参与计算。
3. **交付结果**。只返回一份文件时，用[文件 API](./concepts/files)下载。需要保存整轮成果时，在关闭前[归档工作区](./concepts/archive)，让应用按[存储键](./concepts/storage)保存 ZIP。

## 接入真实应用

| 下一步 | 入口 |
|---|---|
| 让已有 Agent 工具在沙箱内执行 | [LangChain](./agents/langchain)、[DeepSeek Harness](./agents/dsh)、[Pi Agent](./agents/piagent) |
| 让脚本读取本次任务信息，或让应用保存结果 | [Command](./plugins/command) 与 [Service](./plugins/service) |
| 记录执行耗时、错误率与关联 ID | [生命周期插件](./plugins/plugin)、[事件字段](./plugins/events)与[日志插件](./plugins/logger) |
| 在容器或云端执行 | [后端选型](./backends)、[配置分层](./configuration)与[隔离边界](./concepts/isolation) |
| 检查部署环境确实能运行任务 | [实机探针](./testing#在指定后端运行)与[实例复用验证](./testing#核对云端实例复用) |
