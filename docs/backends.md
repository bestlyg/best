# 执行后端

选择后端时，先确定运行位置，再检查是否需要实时服务卷、脚本命令回调和跨任务复用。`Backend.open` 接收本次授权范围，返回提供 `run`、`close` 和可选 `instanceId` 的句柄。

| 构造器 | 运行位置 | 默认服务卷模式 | 脚本命令回调 |
|---|---|---|---|
| `MacOSSandboxBackend` | macOS Seatbelt | sync，支持只读 fuse | 支持 |
| `LinuxSandboxBackend` | Linux Bubblewrap | fuse，可选 sync | 支持 |
| `DockerSandboxBackend` | 本地 Docker Engine | sync | 拒绝注册 |
| `CubeSandboxBackend` | Cube VM，E2B 协议 | fuse，可选 sync | 支持 |
| `E2BSandboxBackend` | E2B 云端模板 | sync，可选 fuse | 支持 |
| `MicroVMBackend` | 已启动的 Firecracker 或 Cloud Hypervisor Linux VM | sync，可选 fuse | 支持 |
| `AgentEnvBackend` | kvcache-ai/AgentENV | sync | 拒绝注册 |
| `CustomBackend` | 应用提供 | 由扩展实现决定 | 可声明关闭 |

## macOS

`local_backend()` / `localBackend()` 在 macOS 默认选 Seatbelt。每条命令使用隔离工作目录和临时目录，私有工作区与同步服务卷之间通过版本校验回写。无需安装 FUSE 即可使用默认模式。

对于大型服务目录，可安装 macFUSE 5，在系统设置中启用 macFUSE (local)，并为运行辅助程序的 Python 安装 `fusepy==3.0.1`。macOS 的实时服务卷仅支持读取。通过 `python` 参数显式指定含 fusepy 的解释器。

::: code-group
```python [Python]
from best_sandbox import MacOSSandboxBackend
backend = MacOSSandboxBackend(volume_mode="fuse")
```
```ts [TypeScript]
import { MacOSSandboxBackend } from "best-sandbox"
const backend = new MacOSSandboxBackend({
  volumeMode: "fuse", python: "/path/to/venv/bin/python"
})
```
:::

## Linux

安装 `bubblewrap`、Bash、Python，确认当前账户可以使用所需命名空间。用户若运行在受限容器内，请先通过平台管理员验证。SDK 遇到启动失败会报错，不回退到宿主执行。不要为了通过测试关闭整台主机的安全策略。

`fuse` 只对非工作区、非物理目录的服务卷生效。需要 `/dev/fuse`、libfuse 2、可用的卸载工具和 `fusepy`。无此条件时显式选 `volume_mode="sync"` / `volumeMode: "sync"`。隔离根只读，默认禁网。Linux 来宾模板需要在 `/usr` 或 `/bin` 中提供工具。

## Docker

镜像必须预先拉取，包含 Bash 和 Python。运行时关闭网络、根目录只读、临时目录内存挂载、去除 capabilities 并以普通 UID 运行。默认限制 96 个进程和 1 GiB 内存。使用本机可挂载宿主临时目录的 Docker daemon。

```sh
docker pull python:3.12-slim
```

::: code-group
```python [Python]
from best_sandbox import DockerSandboxBackend
backend = DockerSandboxBackend("python:3.12-slim")
```
```ts [TypeScript]
import { DockerSandboxBackend } from "best-sandbox"
const backend = new DockerSandboxBackend("python:3.12-slim")
```
:::

推荐在 macOS 或 Linux 上运行。Windows 尚未实机验证。Docker 不提供宿主回调管道，注册 Command 时会提前报错。宿主 Service 仍可使用。

## Cube 与 E2B

安装可选客户端 `pip install 'best-sandbox[cloud]'` 或 `npm i e2b@2.67.1`。目标模板必须预装 Python 3.11 以上、Bash、Bubblewrap，并允许在 VM 内启动隔离进程。使用 FUSE 时还要具备前述 Linux 挂载条件。裸云端镜像未必包含它们。

::: code-group
```python [Python]
from best_sandbox import CubeSandboxBackend, E2BSandboxBackend

cube = CubeSandboxBackend(
    template=template, api_key=key, endpoint=api_url,
    sandbox_url=guest_url, max_instances=4, idle_seconds=30,
)
cloud = E2BSandboxBackend(template=template, api_key=key)
```
```ts [TypeScript]
import { CubeSandboxBackend, E2BSandboxBackend } from "best-sandbox"

const cube = new CubeSandboxBackend({
  template, apiKey: key, endpoint: apiUrl, sandboxUrl: guestUrl,
  maxInstances: 4, idleSeconds: 30
})
const cloud = new E2BSandboxBackend({template, apiKey: key})
```
:::

`endpoint` 是控制面，`sandboxUrl` 是已认证的来宾入口。创建 Cube 实例时，SDK 同时禁用互联网出站和公开入站。后者通过 `network.allowPublicTraffic = false` 请求私有入口，控制面据此签发流量令牌。来宾请求附加该令牌，同时保留 E2B 的实例 ID、端口和来宾认证头。控制面返回缺少流量令牌的实例时，SDK 在执行脚本之前尝试销毁该实例。两个 SDK 接入 Cube 时均应使用 0.2.1 或更高版本。TypeScript 通过短生命周期的本地回环转发器隔离来宾请求头。控制密钥仅由受信客户端持有。配置禁止来自模型输入。生产部署使用 TLS。

默认按需申请实例，会话释放时销毁。`idleSeconds` 可以配置 0–600 秒的同身份空闲保留。池在 Backend 对象内部维护，不跨进程共享。单个实例独占执行，按次重建文件视图。同一身份最多保留一台空闲 VM，并发关闭时会销毁多余实例。可用[复用探针](./testing#核对云端实例复用)验证配置。宿主退出前关闭所有会话并调用 `box.close()`。容量用尽时应由应用控制并发。不要在不同安全域之间复用一个 Backend。

## MicroVM

此后端通过 OpenSSH 连接已部署的 Linux 来宾机。Firecracker 或 Cloud Hypervisor 实例的启动、快照、磁盘、网络和最终销毁由基础设施管理。SDK 负责在来宾机中打开任务、投递工作区、运行 Bubblewrap 并回传结果。仅使用受信 SSH 配置和预登记主机密钥，不转发 SSH agent。可通过 SSH 配置别名指定用户、端口和密钥。

::: code-group
```python [Python]
from best_sandbox import MicroVMBackend
backend = MicroVMBackend("sandbox-vm")
```
```ts [TypeScript]
import { MicroVMBackend } from "best-sandbox"
const backend = new MicroVMBackend("sandbox-vm")
```
:::

## AgentENV

此处针对 [kvcache-ai/AgentENV](https://github.com/kvcache-ai/AgentENV) 的 `aenv` CLI。适配器按 [v0.2.3 的命令定义](https://github.com/kvcache-ai/AgentENV/tree/v0.2.3/crates/aenv/src/commands) 实现。按照官方说明安装 CLI 并执行 `aenv auth`，PyPI 上的同名 `aenv` 属于另一个项目。模板应提供 `/bin/true`、`/bin/sh`、Bash、Python 和 Bubblewrap。

SDK 使用 `start --detach` 获取实例 ID。此时来宾服务可能尚未就绪，SDK 通过 `exec <id> -- /bin/true` 等待，最多 30 秒，调用方的超时也会生效。随后用 `upload` 传递临时输入，调用 `exec` 执行来宾程序，最后用 `delete` 释放本次创建的实例。只有就绪检查会重试，上传和用户脚本都只执行一次。CLI 的 exec 通道未提供交互式 stdin，因此当前支持同步卷与宿主侧 Service，不提供 FUSE 和脚本回调。

::: code-group
```python [Python]
from best_sandbox import AgentEnvBackend
backend = AgentEnvBackend("my-template")
```
```ts [TypeScript]
import { AgentEnvBackend } from "best-sandbox"
const backend = new AgentEnvBackend("my-template")
```
:::

## 安全边界

- 应用只应挂载已授权的数据。使用独立、受信、不可被其他进程恶意替换的宿主目录。避免在解释器安装目录存放机密。
- 内置后端默认禁止脚本联网，显式要求无法落实的网络权限会在打开时失败。自定义后端需要自行落实它声明的能力。
- 物理文件夹与同步卷在命令前复制授权内容。每卷最多 4,096 个条目和 32 MiB 正文，整条通信帧也有大小限制。多文件提交不是原子事务。
- 本地进程隔离共享宿主内核。超时和输出限制不能替代 CPU、内存、进程数和磁盘配额。处理对抗性输入时请使用独立、低权限且可销毁的 VM，并在平台配置资源限制。
- 真实后端测试与模拟测试分开记录，参见[验证指南](./testing)。
