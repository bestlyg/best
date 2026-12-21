---
title: Cube 服务地址与实例池 · TOML
pageClass: api-reference toml-detail
---

# Cube 服务地址与实例池

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在受信配置文件的 `[sandbox.backend]` 中指定 `type = "cube"`，参数写入 `[sandbox.backend.cube]`。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-cube-template" data-path="sandbox.backend.cube.template" href="#backend-cube-template"><code>sandbox.backend.cube.template</code></a><br><code class="api-type">字符串</code><br><small>选用此后端时必填 · 无默认值</small> | 非空。创建实例时使用的模板标识。模板需提供 Bash、Bubblewrap、对应 SDK 的解释器和所用脚本的解释器。SDK 可自动上传 Linux 执行模块。 |
| <a class="api-member" id="backend-cube-api-key-file" data-path="sandbox.backend.cube.api_key_file" href="#backend-cube-api-key-file"><code>sandbox.backend.cube.api_key_file</code></a><br><code class="api-type">字符串</code><br><small>选用此后端时必填 · 无默认值</small> | 非空。宿主上的密钥文件绝对路径。构建后端时读取文件并去掉首尾空白，剩余内容不能为空。此字段不向脚本注入密钥。 |
| <a class="api-member" id="backend-cube-volume-mode" data-path="sandbox.backend.cube.volume_mode" href="#backend-cube-volume-mode"><code>sandbox.backend.cube.volume_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"fuse"`</small> | 取值 `"sync"`、`"fuse"`。选择 `sync` 在来宾中暂存文件，或选择 `fuse` 通过回调按需访问服务卷。后者需要模板提供 FUSE 环境。TypeScript SDK 的实时挂载还需要来宾能加载 Linux 版 `koffi`。 |
| <a class="api-member" id="backend-cube-failure-retention-seconds" data-path="sandbox.backend.cube.failure_retention_seconds" href="#backend-cube-failure-retention-seconds"><code>sandbox.backend.cube.failure_retention_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `0`</small> | 0–600。最后一次命令明确返回非零状态后，关闭会话时隔离保留实例的最长秒数。默认关闭。保留实例占用配额，容量不足、关闭后端或提供方回收可提前结束。授权撤销时应调用会话失效接口。 |
| <a class="api-member" id="backend-cube-idle-seconds" data-path="sandbox.backend.cube.idle_seconds" href="#backend-cube-idle-seconds"><code>sandbox.backend.cube.idle_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `0`</small> | 0–600。会话结束后保留健康实例的秒数。`0` 立即回收。正数允许相同隔离键和版本的会话复用空闲实例，不保证工作区持久化。 |
| <a class="api-member" id="backend-cube-max-instances" data-path="sandbox.backend.cube.max_instances" href="#backend-cube-max-instances"><code>sandbox.backend.cube.max_instances</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `4`</small> | 1–128。单个后端对象的实例总上限，包含使用中和空闲实例。容量不足时先尝试回收空闲实例，仍无容量则报错。 |
| <a class="api-member" id="backend-cube-endpoint" data-path="sandbox.backend.cube.endpoint" href="#backend-cube-endpoint"><code>sandbox.backend.cube.endpoint</code></a><br><code class="api-type">字符串</code><br><small>选用此后端时必填 · 无默认值</small> | 非空。Cube 控制面 API 地址，用于分配、续租和删除虚拟机。使用带主机名的 HTTP 或 HTTPS URL，不含账号、密码、查询参数或片段。 |
| <a class="api-member" id="backend-cube-sandbox-url" data-path="sandbox.backend.cube.sandbox_url" href="#backend-cube-sandbox-url"><code>sandbox.backend.cube.sandbox_url</code></a><br><code class="api-type">字符串</code><br><small>选用此后端时必填 · 无默认值</small> | 非空。来宾服务地址，用于命令和回调通信。使用带主机名的 HTTP 或 HTTPS URL，不含账号、密码、查询参数或片段。确保宿主能访问来宾入口。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.backend]
type = "cube"

[sandbox.backend.cube]
endpoint = "https://api.example.org"
sandbox_url = "https://guest.example.org"
template = "reports-v1"
api_key_file = "/run/secrets/cube-key"
volume_mode = "fuse"
max_instances = 4
failure_retention_seconds = 0
idle_seconds = 0
```

## 使用条件

将两个地址分别换成控制面和来宾入口，并替换模板名与密钥路径。能分配实例只表明控制面可达，执行脚本还需要来宾入口可用。详见[实例池与复用](../backend/pool)。

[后端准备与运行示例](../backend/cube) · [选择其他后端](./backend)
