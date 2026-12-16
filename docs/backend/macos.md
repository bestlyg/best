# macOS 与 Seatbelt

在 macOS 上，`Sandbox.create()`、`local_backend()` 和 `localBackend()` 默认选择 Seatbelt。每次执行使用独立的临时目录。系统需要提供 `/usr/bin/sandbox-exec` 和脚本所需的解释器。

## 优势与限制

- **优势**　已有 Python、Node.js 或字体依赖的开发机可以直接运行脚本。只读 HTTP 目录使用系统客户端挂载，普通用户无需安装额外驱动。
- **限制**　Seatbelt 与宿主共享内核。WebDAV 需要临时回环监听和系统挂载，客户端可能预读文件。即使选择 macFUSE，本后端也不提供可写实时卷。
- **如何选择**　禁止本地监听或只处理少量文件时用 `sync`。希望脚本修改服务卷后立刻让外部系统看到结果时，考虑支持可写 FUSE 的 [Linux](./linux) 环境。

## 默认使用 WebDAV

无需安装 macFUSE，也无需修改系统设置。Runner 使用系统自带的 `/sbin/mount_webdav`，为只读服务卷创建临时挂载。查看 [WebDAV 按需读取](../volumes/webdav) 了解如何把 HTTP 文件映射到 `assets/`。

宿主访问 `/assets/report.csv`，脚本从当前执行目录读取 `assets/report.csv`。工作区路径可写为 `workspace/result.txt`，或用 `BEST_SANDBOX_WORKSPACE` 获取绝对路径。脚本中的 `/assets` 仍指向系统根目录。

## 切换挂载方式

::: code-group
```python [Python]
from best_sandbox import MacOSSandboxBackend
backend = MacOSSandboxBackend(volume_mode="webdav")
```
```ts [TypeScript]
import { MacOSSandboxBackend } from "best-sandbox"
const backend = new MacOSSandboxBackend({ volumeMode: "webdav" })
```
```toml [TOML]
[backend]
type = "local"

[backend.macos]
volume_mode = "webdav"
```
:::

| 模式 | 只读服务卷 | 可写服务卷 |
| --- | --- | --- |
| `webdav`（默认） | 系统客户端按需读取 | 同步回写 |
| `sync` | 执行前暂存 | 同步回写 |
| `fuse` | 通过 macFUSE 按需读取 | 拒绝执行，需切换模式 |

目录卷默认[同步回写](../volumes/sync)，工作区可选[增量传输](../concepts/workspace#传输与提交)。配置已显式使用 `sync` 的项目可以保留原有行为。若要固定来宾 Python 解释器，可在 `[backend.macos]` 下设置 `python` 为受信的解释器绝对路径。

## 可选的 macFUSE

对随机读取有特殊要求时，可安装 macFUSE 5，在系统设置中启用 macFUSE (local)，并显式选择 `fuse`。Runner 会按需加载 `/usr/local/lib/libfuse.2.dylib`。具体准备步骤见 [FUSE](../volumes/fuse)，部署前应在目标账户下做[实机验证](../testing#在指定后端运行)。

## 受信只读依赖

本地工具需要读取额外的字体、应用包或动态库时，可通过 `MacOSSandboxBackend(runtime_paths=[...])` 或 `new MacOSSandboxBackend({ runtimePaths: [...] })` 指定最多 32 个绝对路径。也可配置 [backend.macos.runtime_paths](../toml/macos#backend-macos-runtime-paths)。

Runner 先解析真实路径，再为指定文件或目录树授予只读权限。文件路径只授权该文件，兄弟文件保持原策略。此选项不会自动修改 PATH。用绝对路径调用已安装的程序，按需要分别授予依赖。避免授权整个用户目录或包管理器前缀，不允许模型选择这些路径。
