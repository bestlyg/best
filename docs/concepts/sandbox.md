# Sandbox 应用入口

一个 `Sandbox` 管理一组可复用的宿主配置。以报表服务为例，同一用户的任务可以共享只读数据和后端连接，每次计算使用独立的工作区。应用在完成鉴权后创建对象，模型无需知道密钥、解释器路径或云平台配置。

## 创建与释放

下面的程序在打开会话后只列出目录。输出包含 `workspace/`，此时还没有创建执行实例。Python 示例如无特别说明，含 `await` 的片段放在异步函数中。Node 使用 ESM 顶层 `await`。

::: code-group
```python [Python]
import asyncio
from best_sandbox import Sandbox

async def main():
    box = Sandbox.create()
    try:
        async with box.spawn() as s:
            print(await s.listdir("/"))
            assert s.instance_id is None
    finally:
        await box.close()

asyncio.run(main())
```
```ts [TypeScript]
import { Sandbox } from "best-sandbox"
const box = Sandbox.create()
try {
  const s = await box.spawn()
  try {
    console.log(await s.listDir("/"), s.instanceId)
  } finally {
    await s.close()
  }
} finally {
  await box.close()
}
```
:::

## 参数放在哪一层

| 参数 | `create` 的作用 | `spawn` 的作用 |
|---|---|---|
| `identity`、`backend` | 选择[隔离键](./identity)和实例提供方 | 沿用现有对象 |
| [`runtimes`](./execution#按语言选择入口) | 选择可用的脚本入口，Python 默认启用 `bash` 和 `python`，Node 默认启用 `bash` 和 `ts` | 沿用宿主选择 |
| [`env`](./environment) | 设置脚本可读的默认变量 | 按名称覆盖，各脚本入口还可为单次执行指定值 |
| [`mounts`](../volumes/vfs#bindings) | 用 `{"/input": volume}` 注册共享输入，禁止 `/workspace` | 追加挂载或指定本次工作区，路径不能与共享层重复 |
| [`vfs`](../volumes/vfs) | 复制宿主视图的挂载表与路径限制 | 复制本次任务的挂载表与路径限制，可包含 `/workspace` |
| `commands` | 注册长期开放的脚本命令 | 追加任务命令，重名报错 |
| `services` | 注册宿主服务 | 同名服务在本次会话覆盖默认实现 |
| `permissions` | 设置策略上限 | 只可收紧 |
| `plugins` | 用[生命周期插件](../plugins/plugin)订阅全部会话的事件 | 沿用现有配置 |

## 查看正在运行的任务

`box.list()` 返回活动会话的元数据。用 `box.get(sandboxId)` 查询指定会话，找不到时 Python 返回 `None`，Node 返回 `undefined`。这些接口提供快照，调用方仍需保存原会话对象来操作文件或取消任务。

如果关闭时报 `Close active sessions first`，检查是否有异步任务仍持有会话。先停止接收新任务，等待正在执行的任务完成或取消，再释放所有[会话](./session)和[空闲实例](../backend/pool)。
