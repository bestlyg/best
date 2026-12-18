---
title: 后端选择与平台参数 · TOML
pageClass: api-reference toml-detail
---

# 后端选择与平台参数

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

只有第一份配置文件可设置 `[backend]` 及子表。创建后端时，两个 SDK 都检查所有子表的字段名，遇到未知字段会报错。仅对 `type` 选中的后端要求提供必填参数、读取凭据并创建实例。可以在同一份配置里为多个平台分别声明参数。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-type" data-path="backend.type" href="#backend-type"><code>backend.type</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"local"`</small> | 取值 `"local"`、`"macos"`、`"linux"`、`"docker"`、`"wsl"`、`"projfs"`、`"winfsp"`、`"cube"`、`"e2b"`、`"agentenv"`、`"microvm"`。指定后端。选择 `local` 时，macOS、Linux 和 Windows 分别读取 `macos`、`linux` 和 `wsl` 表。其他值直接选择同名表。 |
| <a class="api-member" id="backend-macos" data-path="backend.macos" href="#backend-macos"><code>backend.macos</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 在 macOS 上使用 Seatbelt 隔离本机进程。参见 [macos 字段](./macos)。 |
| <a class="api-member" id="backend-linux" data-path="backend.linux" href="#backend-linux"><code>backend.linux</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 在 Linux 上通过 Bubblewrap 运行脚本。参见 [linux 字段](./linux)。 |
| <a class="api-member" id="backend-wsl" data-path="backend.wsl" href="#backend-wsl"><code>backend.wsl</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 在 Windows 上使用 WSL2 的 Linux 执行环境。参见 [wsl 字段](./wsl)。 |
| <a class="api-member" id="backend-projfs" data-path="backend.projfs" href="#backend-projfs"><code>backend.projfs</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 在 Windows AppContainer 中按需读取只读卷。参见 [projfs 字段](./projfs)。 |
| <a class="api-member" id="backend-winfsp" data-path="backend.winfsp" href="#backend-winfsp"><code>backend.winfsp</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 在 Windows AppContainer 中通过 WinFsp 实时读写。参见 [winfsp 字段](./winfsp)。 |
| <a class="api-member" id="backend-docker" data-path="backend.docker" href="#backend-docker"><code>backend.docker</code></a><br><code class="api-type">表</code><br><small>选用此后端时必填 · 无默认值</small> | 指定已准备的本机容器镜像。参见 [docker 字段](./docker)。 |
| <a class="api-member" id="backend-cube" data-path="backend.cube" href="#backend-cube"><code>backend.cube</code></a><br><code class="api-type">表</code><br><small>选用此后端时必填 · 无默认值</small> | 配置 Cube 控制面、来宾入口和实例池。参见 [cube 字段](./cube)。 |
| <a class="api-member" id="backend-e2b" data-path="backend.e2b" href="#backend-e2b"><code>backend.e2b</code></a><br><code class="api-type">表</code><br><small>选用此后端时必填 · 无默认值</small> | 选择 E2B 云模板、凭据和实例池参数。参见 [e2b 字段](./e2b)。 |
| <a class="api-member" id="backend-agentenv" data-path="backend.agentenv" href="#backend-agentenv"><code>backend.agentenv</code></a><br><code class="api-type">表</code><br><small>选用此后端时必填 · 无默认值</small> | 通过 AgentENV CLI 按模板创建临时环境。参见 [agentenv 字段](./agentenv)。 |
| <a class="api-member" id="backend-microvm" data-path="backend.microvm" href="#backend-microvm"><code>backend.microvm</code></a><br><code class="api-type">表</code><br><small>选用此后端时必填 · 无默认值</small> | 通过 SSH 访问已创建的 Linux 虚拟机。参见 [microvm 字段](./microvm)。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[backend]
type = "local"

[backend.macos]
volume_mode = "webdav"
python = "python3"

[backend.linux]
volume_mode = "sync"

[backend.wsl]
distribution = "Ubuntu 24.04"
volume_mode = "sync"

[backend.projfs]
volume_mode = "projfs"
python = 'C:\Program Files\Python312\python.exe'

[backend.winfsp]
volume_mode = "fuse"
python = 'C:\Program Files\Python312\python.exe'

[backend.docker]
image = "python:3.12-slim"

[backend.microvm]
host = "runner@vm.example.org"
port = 2222
ssh = "ssh"
identity_file = "/run/secrets/runner_key"
volume_mode = "sync"

[backend.agentenv]
template = "reports-v1"
cli = "aenv"

[backend.e2b]
template = "reports-v1"
api_key_file = "/run/secrets/e2b-key"
volume_mode = "sync"
max_instances = 4
failure_retention_seconds = 0
idle_seconds = 30

[backend.cube]
endpoint = "https://api.example.org"
sandbox_url = "https://guest.example.org"
template = "reports-v1"
api_key_file = "/run/secrets/cube-key"
volume_mode = "fuse"
max_instances = 4
failure_retention_seconds = 0
idle_seconds = 0
```

## 如何使用这份配置

示例同时展示所有后端表。实际部署可以只保留要使用的表。`local` 在 macOS 上读取 `[backend.macos]`，在 Linux 上读取 `[backend.linux]`，在 Windows 上读取 `[backend.wsl]`，无需另设参数表。

切换到云端或 SSH 后端之前，先替换示例域名、凭据路径和模板。后端由受信应用选择。各平台安装要求和执行边界见[后端选型](../backends)。
