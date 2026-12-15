# E2B 云端模板

`E2BSandboxBackend` 通过官方客户端按需申请云端沙箱。适合已经在 E2B 管理模板和配额的应用。若服务要求显式指定控制面和单独的私有来宾入口，请查看 [Cube](./cube)。

## 模板要求

安装 `python -m pip install 'best-sandbox[cloud]'` 或 `npm install best-sandbox e2b@2.67.1`。镜像要包含 Python 3.11 以上、Bash 与 Bubblewrap，并允许启动所需命名空间。普通云模板可能缺少这些条件。默认使用 [Sync](../volumes/sync)，选择 FUSE 前先检查来宾的挂载能力。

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

会话初次执行时申请实例，脚本使用的输入来自已授权挂载。会话关闭后默认销毁实例。宿主仍需关闭 Sandbox。开启[实例复用](./pool)会延长空闲时间，部署前评估成本与租户边界。

仓库的[本地协议测试](../testing#本地验证远程协议)使用官方客户端连接测试服务，只能验证客户端行为。实际模板权限、云端网络和服务配额需要在目标账户运行探针确认，可能产生费用。
