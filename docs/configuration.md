# 配置与权限

应用可以直接传对象或显式指定 TOML 文件。配置只从宿主选择的路径读取。管理员上限通过独立的 `requirements` 传入。脚本对工作区的写权限不会改变部署设置。

编辑器可加载 [Sandbox JSON Schema](/sandbox.schema.json) 和 [Requirements JSON Schema](/requirements.schema.json) 校验字段。继承关系、挂载归属和最终权限由 SDK 在运行时检查。

## 基础文件

以下文件也由两个 SDK 的契约测试读取。

<<< ../contracts/base.toml

## 管理员上限

<<< ../contracts/requirements.toml

## 分层加载

::: code-group
```python [Python]
from best_sandbox import SandboxConfig

config = SandboxConfig.from_files(
    ["base.toml", "local.toml"],
    requirements="requirements.toml",
)
box = config.create(profile="reports")
```
```ts [TypeScript]
import { SandboxConfig } from "best-sandbox"

const config = await SandboxConfig.fromFiles(
  ["base.toml", "local.toml"],
  { requirements: "requirements.toml" }
)
const box = await config.create({ profile: "reports" })
```
:::

1. 只有第一个文件可以选择后端。后续文件递归覆盖表，数组整体替换。
2. `extends` 按父模板再子模板的顺序合并配置。循环继承和不存在的模板都会报错。模板继承用于复用配置，管理员强制策略始终放在独立文件。
3. 选中的模板与管理员上限求交集。读取拒绝也阻止写入。路径必须是已挂载的顶层目录或其子路径，按路径分段匹配。
4. `spawn` 可以增加拒绝规则，无法取消原有限制。卷本身的能力同样构成上限。
5. 通过 `config.create` 创建实例以保留管理约束。部署方应限制谁可以选择模板、后端、解释器和凭据文件。

示例中 `reports` 禁止读取 `/workspace/private`，同时禁止写入 `/workspace/locked` 和管理员限制的 `/workspace/managed`。网络策略支持 `deny`、`allowlist` 与 `allow` 的表达。域名交集按相同条目匹配，内置后端目前只接受有效策略为 `deny` 的任务。

## 云端配置

```toml
[backend]
type = "cube"

[backend.cube]
endpoint = "https://api.example.org"
sandbox_url = "https://guest.example.org"
template = "python-bwrap"
api_key_file = "/run/secrets/compute-key"
volume_mode = "sync"
max_instances = 4
idle_seconds = 0
```

只把密钥文件的绝对路径写入 TOML。不要提交真实部署配置。`type` 还可以选择 `local`、`macos`、`linux`、`docker`、`microvm`、`e2b`、`agentenv`。每个后端从对应的 `[backend.<type>]` 表读取参数。

| 表 | 可配置参数 |
|---|---|
| macos / linux | volume_mode、python |
| docker | image、python |
| microvm | host、port、identity_file、ssh、volume_mode |
| agentenv | template、cli |
| e2b | template、api_key_file、volume_mode、max_instances、idle_seconds |
| cube | 与 e2b 相同，另加 endpoint、sandbox_url |

`local` 会从当前系统对应的表读取配置。正式部署之前请用[双端实机探针](./testing)验证镜像和运行环境。
