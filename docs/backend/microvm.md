# MicroVM 与 OpenSSH

此后端通过 OpenSSH 连接已部署的 Linux 来宾机。Firecracker 或 Cloud Hypervisor 实例的启动、快照、磁盘、网络和最终销毁由基础设施管理。SDK 负责在来宾机中打开任务、投递工作区、运行 Bubblewrap 并回传结果。仅使用受信 SSH 配置和预登记主机密钥，不转发 SSH agent。可通过 SSH 配置别名指定用户、端口和密钥。

## 优势与限制

- **优势**　适合已有虚拟机调度和运维体系的团队。可直接连接就绪的 VM，沿用自管镜像、网络和 SSH 身份，支持命令回调及可选的 FUSE。
- **限制**　每次调用都通过 SSH 启动远端 Runner。来宾可用性、主机密钥轮换、并发分配和磁盘清理由部署方维护。关闭会话后，VM 仍可能占用资源。
- **如何选择**　若要求每轮任务使用新 VM，由现有调度器完成创建和销毁，或选择按会话申请实例的 [Cube](./cube) 或 [E2B](./e2b)，并关闭空闲保留。

## 配置连接

::: code-group
```python [Python]
from best_sandbox import MicroVMBackend
backend = MicroVMBackend("sandbox-vm")
```
```ts [TypeScript]
import { MicroVMBackend } from "best-sandbox"
const backend = new MicroVMBackend("sandbox-vm")
```
```toml [TOML]
[backend]
type = "microvm"

[backend.microvm]
host = "sandbox-vm"
port = 22
volume_mode = "sync"
```
:::

`host` 可以是 OpenSSH 配置中的主机别名。指定身份文件时，使用 `identity_file` 或 `identityFile`，路径指向宿主受信文件。不要把私钥内容放在 TOML 或挂载卷里。

## 验证预置来宾

在运行 SDK 的同一账户下确认非交互登录成功。来宾需提供所选解释器、Bash 和 [Bubblewrap](./linux)。SDK 在打开会话的执行句柄时通过 SSH [检查并按需上传 Runner](../concepts/protocol#guest-setup)，缓存保留在远端账户的主目录。只读账户可在可信 PATH 中预装同版本的程序。默认使用同步卷，只有在来宾满足挂载条件时才切换到 `fuse`。

用[真实后端探针](../testing#在指定后端运行)验证两次脚本执行和文件传递。主机密钥不匹配时应由基础设施负责人确认变更。保持严格校验，避免将 SSH agent 转发给来宾。

## 生命周期边界

关闭会话会结束此次 SDK 使用的执行句柄，已预置的虚拟机仍存在。此后端提供的实例标识源于会话，不代表云平台的机器 ID。需要按任务创建和销毁 VM 时，在[自定义后端](./custom)中接入自己的调度器。
