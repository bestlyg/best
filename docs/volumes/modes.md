<script setup>
import DecisionDiagram from "../.vitepress/theme/DecisionDiagram.vue"
</script>

# 选择挂载模式

假设脚本只需读取 `assets/today.csv`，而 `/assets` 下有几千份历史文件。文件卷决定这些内容从哪里来，挂载模式决定执行前要准备多少数据，以及写入何时可见。换一个模式，脚本仍可以使用相同的路径。

## 先判断这个挂载是否受模式影响

| 挂载目标或类型 | 脚本如何访问 |
|---|---|
| `/workspace` | 默认同步，可选[增量传输](../concepts/workspace#传输与提交) |
| [DirectoryVolume](./directory) | 始终使用同步视图，宿主目录与脚本临时文件分开 |
| 其余卷，例如挂到 `/assets` 的 [HttpVolume](./http) | 按后端、挂载模式和卷能力选择同步或按需访问 |

宿主直接调用 `s.read_file("/assets/today.csv")` 或 `s.readFile("/assets/today.csv")` 时，由 VFS 访问卷。此时无需启动 Runner，单次宿主读取成功也不能证明脚本已经按需挂载。

先看脚本要访问的路径，再看卷类型。以下判断假设该路径允许读取，后端也已支持所选模式。

<DecisionDiagram
  title="脚本读取文件时，何时准备正文？"
  :steps="[
    ['位于 /workspace？', '是', '按工作区策略同步或增量传输', '否'],
    ['目录卷或 sync 模式？', '是', '执行前准备同步副本', '否'],
    ['使用 FUSE？', '是', '按需回调宿主', '否'],
    ['可读、可列举且无写权限？', '否', '回到同步视图', '是'],
  ]"
  end="WebDAV 或 ProjFS 按需读取"
/>

例如同一份 [HTTP 卷](./http#按需读取与一致性)挂在 `/assets` 时可以按需拉取，换成同步模式就会在执行前准备可见文件。选择 FUSE 时还要核对平台对可写卷的支持。

按需访问时，目录遍历和文件分块共享单次执行额度。配置缓存、并发和遍历上限见[缓存与 I/O 限制](./budgets)。

## 按任务选择

服务卷有四种模式。先确定[执行后端](../backends#capabilities)能用哪些模式，再看脚本是扫描整个目录，还是只读其中几个文件。下表中的 `fuse` 按执行平台列出三种实现。

<div class="choice-table">

| 模式与平台 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [同步](./sync) `sync` | 一次备齐本轮的输入，之后在临时副本里操作。小项目或每次都要读全量时无需挂载驱动 | 即使只读一个文件也要准备整个可见目录。单卷最多 4,096 项、32 MiB 正文 |
| [WebDAV](./webdav) `webdav` | macOS 自带客户端，免装驱动即可按需读只读服务卷 | 需要本机回环监听和系统挂载权限。客户端可能预读，可写卷走同步 |
| [Linux FUSE](./fuse) `fuse` | Linux、WSL2 及支持回调的 Linux 来宾可按需读写，大目录中只取几份文件时能减少传输 | 需要设备和运行库。频繁小读会增加往返，成功的实时写入可能在脚本失败后保留 |
| [macFUSE](../backend/macos#可选的-macfuse) `fuse` | 已经部署 macFUSE 的 Mac 可沿用 FUSE 接口按需读取 | 需要可用的 macFUSE 5。仅支持只读实时卷，写入任务请换模式 |
| [ProjFS](../backend/projfs) `projfs` | 原生 Windows 使用系统投影功能按需读取，无需另装第三方驱动 | 需要启用可选组件和本地 NTFS。可写卷仍走同步 |
| [WinFsp](../backend/winfsp) `fuse` | 原生 Windows 需要脚本运行时就更新授权服务卷时可用 | 需 WinFsp 2.x 和本地 NTFS 临时目录。实时写入不会随脚本失败撤回 |

</div>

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
