# AgentENV 环境服务

此处针对 [kvcache-ai/AgentENV](https://github.com/kvcache-ai/AgentENV) 的 `aenv` CLI。适配器按 [v0.2.3 的命令定义](https://github.com/kvcache-ai/AgentENV/tree/v0.2.3/crates/aenv/src/commands) 实现。按照官方说明安装 CLI 并执行 `aenv auth`，PyPI 上的同名 `aenv` 属于另一个项目。模板应提供 `/bin/true`、`/bin/sh`、所选解释器、Bash 和 Bubblewrap。就绪检查通过后，SDK 通过 CLI [检查并按需上传 Runner](../concepts/protocol#guest-setup)。准备程序的上传和每次执行的输入文件分别传输。

## 优势与限制

- **优势**　已有 AgentENV 模板和服务账户时，可沿用 CLI 的认证和调度流程。SDK 在打开执行句柄时申请环境，同一会话的多次调用可以使用同一环境。
- **限制**　每次调用都要先上传请求再启动脚本。当前通道只支持同步卷，不支持 [FUSE](../volumes/fuse)、脚本命令回调和增量工作区。反复传递大文件会增加等待时间。
- **如何选择**　输入在执行前就能确定的批处理任务可用此后端。若脚本需要根据中间结果临时查询宿主，考虑 [E2B](./e2b)、[Cube](./cube) 或 [MicroVM](./microvm)。

## 启动、执行与回收

SDK 使用 `start --detach` 获取实例 ID。此时来宾服务可能尚未就绪，SDK 通过 `exec <id> -- /bin/true` 等待，最多 30 秒，调用方的超时也会生效。随后用 `upload` 传递临时输入，调用 `exec` 执行来宾程序，最后用 `delete` 释放本次创建的实例。只有就绪检查会重试，上传和用户脚本都只执行一次。CLI 的 exec 通道未提供交互式 stdin，因此当前支持同步卷与宿主侧 Service，不提供 FUSE 和脚本回调。

## 初始化

::: code-group
```python [Python]
from best_sandbox import AgentEnvBackend
backend = AgentEnvBackend("my-template")
```
```ts [TypeScript]
import { AgentEnvBackend } from "best-sandbox"
const backend = new AgentEnvBackend("my-template")
```
```toml [TOML]
[backend]
type = "agentenv"

[backend.agentenv]
template = "my-template"
cli = "aenv"
```
:::

`cli` 可以是宿主上的绝对可执行路径。模板名和 CLI 路径应来自部署配置。准备环境时用实际服务账户完成登录，不能依赖开发机的交互式环境。

## 验收与故障处理

先验证该账户有启动、上传、执行和删除环境的权限。分配成功却卡在就绪检查时，核对来宾服务和 `/bin/true` 是否存在。执行失败后检查服务端实例列表，避免长期保留无主资源。

[Linux 来宾测试](../testing#本地验证远程协议)模拟 CLI 的启动和传输，验证冷启动等待、调用顺序和清理。独立服务的认证、调度和配额仍需在部署环境确认。
