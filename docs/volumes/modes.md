# 选择挂载模式

假设脚本只需读取 `assets/today.csv`，而 `/assets` 下有几千份历史文件。文件卷决定这些内容从哪里来，挂载模式决定执行前要准备多少数据，以及写入何时可见。换一个模式，脚本仍可以使用相同的路径。

## 先判断这个挂载是否受模式影响

| 挂载目标或类型 | 脚本如何访问 |
|---|---|
| `/workspace` | 默认同步，可选[增量传输](../concepts/workspace#传输与提交) |
| [DirectoryVolume](./directory) | 始终使用同步视图，宿主目录与脚本临时文件分开 |
| 其余卷，例如挂到 `/assets` 的 [HttpVolume](./http) | 按后端、挂载模式和卷能力选择同步或按需访问 |

宿主直接调用 `s.read_file("/assets/today.csv")` 或 `s.readFile("/assets/today.csv")` 时，由 VFS 访问卷。此时无需启动 Runner，单次宿主读取成功也不能证明脚本已经按需挂载。

## 按任务选择

| 任务 | 建议 | 需要注意 |
|---|---|---|
| 少量输入，脚本成功后再写回 | [Sync](./sync) | 执行前递归读取可见目录，受同步条目数和总字节数限制 |
| macOS 上浏览大量只读文件 | [WebDAV](./webdav) | 使用系统自带的挂载程序，开放写能力的卷走同步回写 |
| Linux 或 WSL2 按需读写 | [FUSE](./fuse) | 执行环境需要可用的 FUSE。实时写入可能在脚本结束前生效 |
| 原生 Windows 按需读取 | [ProjFS](../backend/projfs) | 启用 Windows 可选组件，只读卷按需读取，可写卷同步回写 |
| 原生 Windows 需要实时写入 | [WinFsp](../backend/winfsp) | 需要安装 WinFsp，并满足临时目录要求 |

macOS 默认使用 WebDAV，Linux 和 Windows 默认的 WSL2 后端使用 FUSE。Docker 和 AgentENV 使用同步模式。具体支持范围见[后端对照表](../backends)。

## 用同一份输入验证选择

先在[本机后端](../backends)显式选择 `sync`，验证路径、脚本和结果。下面用内存卷模拟两个远端文件，脚本只读取其中一个。

::: code-group
```python [Python]
from best_sandbox import MemoryVolume, Sandbox, local_backend

assets = MemoryVolume({"today.csv": "42", "yesterday.csv": "17"})
box = Sandbox.create(
    backend=local_backend(volume_mode="sync"),
    mounts={"/assets": assets},
)
try:
    async with box.spawn() as s:
        result = await s.bash("cat assets/today.csv")
        if result.exit_code:
            raise RuntimeError(result.stderr)
        print(result.stdout)
finally:
    await box.close()
```

```ts [TypeScript]
import { MemoryVolume, Sandbox, localBackend } from "best-sandbox"

const assets = new MemoryVolume({ "today.csv": "42", "yesterday.csv": "17" })
const box = Sandbox.create({
  backend: localBackend({ volumeMode: "sync" }),
  mounts: { "/assets": assets },
})
try {
  const s = await box.spawn()
  try {
    const result = await s.bash("cat assets/today.csv")
    if (result.exitCode) throw Error(result.stderr)
    console.log(result.stdout)
  } finally {
    await s.close()
  }
} finally {
  await box.close()
}
```
:::

Python 片段放在异步函数中。第一次运行应打印 `42`。去掉 `backend` 这一行后重跑，确认目标平台的默认模式也能读取该文件。要验证按需读取，请换成带访问日志的 [HTTP 卷](./http)，核对正文请求。目录查询和文件元数据请求可能仍会访问多个条目。

## 写入失败后还能看到什么

默认提交策略下脚本非零退出时不会提交该次脚本的文件差异。成功退出后的逐文件回写可能遇到版本冲突，已提交的其他文件仍会保留。实时卷已完成的写入和[命令回调](../plugins/command)产生的外部操作也可能保留。需要整批确认时，先让脚本输出到工作区，由宿主检查产物后再提交。
