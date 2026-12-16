# Docker 容器

每次脚本调用都会启动一个临时容器。适合把解释器和业务依赖固定到镜像版本。两次调用之间由 SDK 传递已提交的文件，容器内临时目录和进程状态不会保留。

## 优势与限制

- **优势**　把 Python 包、Node.js 版本和系统库固定在同一个镜像中，便于在多台机器复现同一批处理任务。每个容器都可以单独限制进程数和内存。
- **限制**　宿主需要可用的 Docker 服务和预装镜像。容器共享 Docker 运行环境的内核。服务卷只能同步传递，连续提交许多短命令时，容器启动和文件准备可能占用大部分时间。
- **如何选择**　可以将紧密相关的步骤合并为一次脚本调用。若脚本需要调用宿主命令或按需读取大目录，可选 [Linux](./linux) 或支持双向通信的[远程后端](../backends#远程执行)。

## 选择镜像

镜像必须预先拉取，并包含选定的解释器。Python 端默认启用 Bash 和 Python，Node 端默认启用 Bash 和 TypeScript。运行时关闭网络、根目录只读、临时目录内存挂载、去除 capabilities 并以普通 UID 运行。默认限制 96 个进程和 1 GiB 内存。使用本机可挂载宿主临时目录的 Docker daemon。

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
const backend = new DockerSandboxBackend("node:24-bookworm-slim")
```
:::

推荐在 macOS 或 Linux 上运行。Windows 尚未实机验证。Docker 不提供宿主回调管道，注册 Command 时会提前报错。宿主 Service 仍可使用。

## 用配置切换到容器

```toml
[backend]
type = "docker"

[backend.docker]
image = "python:3.12-slim"
```

进入 `examples/probe-py` 或 `examples/probe-ts`，按[单独启动示例](../testing#单独启动示例)准备依赖。把配置保存到当前目录的 `docker.toml`，执行 `uv run --locked python main.py docker.toml` 或 `pnpm start docker.toml`，预期得到 `docker ok`。SDK 通过宿主上的 Docker CLI 启动容器，宿主运行 Rust Runner。上面的镜像适用于 Python 探针，Node 探针请把 image 换成已准备好的 `node:24-bookworm-slim`。

## 只执行 JavaScript

先运行 `docker pull node:24-bookworm-slim`，再加载下面的配置。用 [JavaScript 示例](../concepts/execution#javascript) 中的 `s.js` 验证。要在同一工作区交替执行三种语言，请选用同时提供 Bash、Python 和 Node.js 的镜像，并将三种入口都写入 `runtimes`。

```toml
runtimes = ["js"]

[backend]
type = "docker"

[backend.docker]
image = "node:24-bookworm-slim"
```

## 常见失败

- 拉取策略为 `never`。镜像不存在时，先在受信部署阶段准备镜像，正式使用建议固定镜像摘要。
- 挂载源路径需要在 Docker daemon 所在机器上可见。远程 daemon 通常看不到客户端的临时目录。
- 需要宿主业务数据时，可在执行前调用 [Service](../plugins/service) 再挂载[内存卷](../volumes/memory)。不要向脚本提供 Docker socket 或宿主凭据。
