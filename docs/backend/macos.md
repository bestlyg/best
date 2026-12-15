# macOS 与 Seatbelt

`local_backend()` / `localBackend()` 在 macOS 默认选 Seatbelt。每条命令使用隔离工作目录和临时目录，私有工作区与同步服务卷之间通过版本校验回写。无需安装 FUSE 即可使用默认模式。

## 默认同步模式

先在终端确认 `/usr/bin/sandbox-exec` 和所需的解释器存在。使用 `MacOSSandboxBackend()` 或 `new MacOSSandboxBackend()` 即可。需要固定来宾 Python 解释器时，可在 `[backend.macos]` 指定 `python` 的绝对路径。

```toml
[backend]
type = "macos"

[backend.macos]
volume_mode = "sync"
```

脚本应使用 `workspace/result.txt` 或 `BEST_SANDBOX_WORKSPACE` 定位私有目录。SDK 的逻辑绝对路径由宿主解析，不能假设 macOS 宿主根目录下存在 `/workspace`。

## 启用只读实时卷

对于大型服务目录，可安装 macFUSE 5，在系统设置中启用 macFUSE (local)，Rust Runner 会按需加载 macFUSE 的 libfuse 2 兼容库。macOS 的实时服务卷仅支持读取。`python` 选项用于指定来宾的 Python 解释器。

::: code-group
```python [Python]
from best_sandbox import MacOSSandboxBackend
backend = MacOSSandboxBackend(volume_mode="fuse")
```
```ts [TypeScript]
import { MacOSSandboxBackend } from "best-sandbox"
const backend = new MacOSSandboxBackend({
  volumeMode: "fuse"
})
```
:::

## 排查环境错误

若只读卷也无法挂载，检查系统是否允许 macFUSE，确认 `/usr/local/lib/libfuse.2.dylib` 可加载。若要修改实时服务卷，改用 [Sync](../volumes/sync)。需要在 CI 或生产环境运行时，应在对应账户下重新做[实机验证](../testing#在指定后端运行)。
