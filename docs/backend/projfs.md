# Windows ProjFS 按需读取

`ProjFSBackend` 适合想用 Windows 版 Python、Node.js 或 Git Bash 处理远端只读文件的应用。把 [HttpVolume](../volumes/http) 挂到 `/assets`，脚本就可以打开 `assets/report.csv`。Windows 把文件请求交给 Rust Runner，宿主 SDK 用自己的凭据访问 HTTP 源站。全程无需安装 WinFsp、启动本地 HTTP 服务或给脚本开放网络。

::: warning 实验性支持
[Windows CI](https://github.com/bestlyg/best-sandbox/actions/runs/49603051790) 已在启用 Client-ProjFS 的环境中验证 AppContainer、HTTP 文件按需读取、Node 文件入口和执行后清理。未启用该组件的运行器会跳过真实挂载测试。请在目标机器上[核对解释器权限、挂载和清理](../testing#windows-validation)，验证前请勿运行不可信代码。Windows 默认选择 [WSL2](./wsl)。
:::

## 优势与限制

- **优势**　适合原生 Windows 程序浏览大目录、只打开少量文件。系统按访问请求填充文件内容，应用可以沿用 Windows 版依赖。
- **限制**　需要启用 Client-ProjFS 并使用本地 NTFS。读取的内容可能暂时落盘。投影仅支持只读服务卷，脚本无法调用宿主 Command。
- **如何选择**　读输入、写报告时，将结果放进 `/workspace` 即可。若外部系统需要在执行过程中看见修改，考虑 [WinFsp](./winfsp)。若脚本需要调用宿主命令，选择 [WSL2](./wsl)。

## 首次准备

使用 Windows 10 1809 或更新版本，临时目录放在本机 NTFS 卷上。微软的 [Projected File System](https://learn.microsoft.com/windows/win32/projfs/projected-file-system) 是 Windows 可选功能。可以在“启用或关闭 Windows 功能”中勾选“Windows 投影文件系统”，也可以在管理员 PowerShell 中检查状态。

```powershell
Get-WindowsOptionalFeature -Online -FeatureName Client-ProjFS
```

若显示 `Disabled`，由设备管理员按需启用一次，按系统提示重启。SDK 不会自动修改系统设置。

```powershell
Enable-WindowsOptionalFeature -Online -FeatureName Client-ProjFS -NoRestart
```

安装 AppContainer 有权读取的系统级解释器。Python 3.11 以上和 Node.js 22.19 以上分别从 PATH 查找 `python.exe` 和 `node.exe`。Python 也可以通过后端的 `python` 参数指定完整路径。需要 Bash 时安装 Git for Windows，Runner 使用 `%ProgramFiles%\Git\usr\bin\bash.exe`。

## 先读取本地数据

下例只需要对应语言的解释器。宿主逻辑路径以 `/` 开头，Windows 脚本的当前目录是本次执行的文件视图，因此使用相对路径。两段程序都应输出 `42`。

::: code-group
```python [Python]
import asyncio
from best_sandbox import MemoryVolume, ProjFSBackend, Sandbox

async def main():
    box = Sandbox.create(
        backend=ProjFSBackend(),
        mounts={"/assets": MemoryVolume({"rates/today.txt": "42", "other.txt": "0"})},
    )
    try:
        async with box.spawn() as session:
            result = await session.python(
                "from pathlib import Path\nprint(Path('assets/rates/today.txt').read_text())"
            )
            if result.exit_code:
                raise RuntimeError(result.stderr)
            print(result.stdout.strip())
    finally:
        await box.close()

asyncio.run(main())
```
```ts [TypeScript]
import { MemoryVolume, ProjFSBackend, Sandbox } from "best-sandbox"

const box = Sandbox.create({
  backend: new ProjFSBackend(),
  mounts: { "/assets": new MemoryVolume({ "rates/today.txt": "42", "other.txt": "0" }) }
})
try {
  const session = await box.spawn()
  try {
    const result = await session.ts(`
      import { readFileSync } from "node:fs"
      console.log(readFileSync("assets/rates/today.txt", "utf8"))
    `)
    if (result.exitCode) throw new Error(result.stderr)
    console.log(result.stdout.trim())
  } finally {
    await session.close()
  }
} finally {
  await box.close()
}
```
:::

也可以直接用 TOML 选择后端，示例探针接受这份文件。

<<< ../../contracts/projfs.toml

## 把文件读取接到 HTTP

用以下配置替换示例的 `mounts`，从 SDK 导入 `HttpVolume`，将占位 URL 换成已审核的下载地址。脚本读取文件的代码无需更改。使用 Git Bash 时可以执行 `cat assets/rates/today.txt`。

::: code-group
```python [Python]
mounts = {"/assets": HttpVolume({"rates/today.txt": "https://example.org/today.txt"})}
```
```ts [TypeScript]
const mounts = { "/assets": new HttpVolume({ "rates/today.txt": "https://example.org/today.txt" }) }
```
:::

| 脚本操作 | 宿主和系统的行为 |
| --- | --- |
| 列出目录 | Runner 查询可见文件名，按 Windows 规则排序。HTTP 卷可能发出 HEAD 请求来获取大小 |
| 打开文件 | Runner 按各级目录还原原始文件名，查询长度，在临时目录创建占位符 |
| 读取内容 | ProjFS 请求数据，Runner 分块调用宿主的 `read`，把数据填入系统分配的对齐缓冲区 |
| 再次读取 | Windows 可能使用本次执行已落盘的内容。下一次脚本调用重新建立视图 |
| 修改输入 | AppContainer 对投影目录只有读取和执行权限，Runner 只提供查询和读取回调 |

[HTTP 卷](../volumes/http)使用 HEAD 和分块 Range 请求。Windows 可能同时发起预读。

## 写入与隔离

- 仅投影允许读取、列出且有效权限为只读的服务卷。可写卷、`DirectoryVolume` 和 `/workspace` 使用 [sync](../volumes/sync)。默认要求脚本成功退出后再校验和写回，其他[提交策略](../concepts/workspace#传输与提交)可由宿主选择。
- 每次执行创建独立 AppContainer 和 Job Object。应用容器不申请网络能力，系统资源和授予所有应用包访问权的路径仍可能可见。宿主侧 [Service](../plugins/service) 可用，脚本侧 [Command](../plugins/command) 不可用。
- 退出、超时和正常取消时，Runner 结束作业进程并停止投影，随后清理临时目录。强制终止 Runner 或系统故障可能留下缓存文件和应用容器配置。敏感数据应使用受控临时目录。

## 常见问题

| 现象 | 处理方式 |
| --- | --- |
| 组件未启用或挂载失败 | 检查 `Client-ProjFS` 和 NTFS。无权启用时显式选择 `ProjFSBackend(volume_mode="sync")` 或 `new ProjFSBackend({ volumeMode: "sync" })`。此时启动前会读取可见文件 |
| 解释器无法启动 | 确认安装目录对 AppContainer 可读，避免用户私有的虚拟环境与应用执行别名 |
| 文件找不到 | 检查目录列表和权限。每级最多 4096 项，避免仅大小写不同的同名条目、设备名、冒号和尾随空格或句点 |
| 需要实时修改服务卷 | 使用 [WinFsp](./winfsp)。需要 Linux 绝对路径或宿主命令时选择 [WSL2](./wsl) |

完整字段见 [Python ProjFSBackend](../api/python/projfsbackend) 和 [TypeScript ProjFSBackend](../api/typescript/projfsbackend)。
