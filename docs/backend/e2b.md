# E2B 云端模板

`E2BSandboxBackend` 通过官方客户端按需申请云端沙箱。会话中的脚本在远端运行，宿主保留挂载表和已注册的回调。

## 优势与限制

- **优势**　沿用已有 E2B 账户、模板和官方客户端。SDK 管理实例申请与释放，默认同步模式可以在没有 FUSE 的模板上运行，仍能处理宿主命令回调。
- **限制**　要把代码和授权输入传到云端，需评估数据范围、配额、计费及启动等待。同步模式会预先读取全部可见输入，普通模板也可能缺少 Bubblewrap 或可执行的缓存目录。
- **如何选择**　连续任务能共享同一授权范围时，可评估[短时复用](./pool)。若平台要求独立的控制面和带流量令牌的来宾入口，使用 [Cube](./cube)。

## 模板要求

安装 `uv add 'best-sandbox[cloud]'` 或 `pnpm add best-sandbox e2b@2.67.1`。模板要包含 Bash、Bubblewrap 和所需解释器，并允许启动所需的命名空间。SDK 在拿到 VM 后[检查并按需上传 Runner](../concepts/protocol#guest-setup)。预装版本匹配时可跳过上传。默认使用 [Sync](../volumes/sync)，选择 FUSE 前先检查来宾的挂载能力。

## 初始化

从部署环境提供模板名和服务凭据。下面的文件路径只作示意，应用应限制凭据文件的读取权限。

::: code-group
```python [Python]
import os
from best_sandbox import E2BSandboxBackend
backend = E2BSandboxBackend(
    template=os.environ["E2B_TEMPLATE"], api_key=os.environ["E2B_API_KEY"],
    max_instances=2, idle_seconds=0,
)
```
```ts [TypeScript]
import { E2BSandboxBackend } from "best-sandbox"
const backend = new E2BSandboxBackend({
  template: process.env.E2B_TEMPLATE!, apiKey: process.env.E2B_API_KEY!,
  maxInstances: 2, idleSeconds: 0
})
```
```toml [TOML]
[backend]
type = "e2b"

[backend.e2b]
template = "python-bwrap"
api_key_file = "/run/secrets/compute-key"
volume_mode = "sync"
max_instances = 2
idle_seconds = 0
```
:::

## 首次运行

会话初次执行时申请实例，脚本使用的输入来自已授权挂载。会话关闭后默认销毁实例。宿主仍需关闭 Sandbox。开启[实例复用](./pool)会延长空闲时间，部署前评估成本与隔离范围。

仓库的[本地协议测试](../testing#本地验证远程协议)使用官方客户端连接测试服务，只能验证客户端行为。实际模板权限、云端网络和服务配额需要在目标账户运行探针确认，可能产生费用。
