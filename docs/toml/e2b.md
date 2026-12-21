---
title: E2B 模板与实例池 · TOML
pageClass: api-reference toml-detail
---

# E2B 模板与实例池

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在受信配置文件的 `[sandbox.backend]` 中指定 `type = "e2b"`，参数写入 `[sandbox.backend.e2b]`。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-e2b-template" data-path="sandbox.backend.e2b.template" href="#backend-e2b-template"><code>sandbox.backend.e2b.template</code></a><br><code class="api-type">字符串</code><br><small>选用此后端时必填 · 无默认值</small> | 非空。创建实例时使用的模板标识。模板需提供 Bash、Bubblewrap、对应 SDK 的解释器和所用脚本的解释器。SDK 可自动上传 Linux 执行模块。 |
| <a class="api-member" id="backend-e2b-api-key-file" data-path="sandbox.backend.e2b.api_key_file" href="#backend-e2b-api-key-file"><code>sandbox.backend.e2b.api_key_file</code></a><br><code class="api-type">字符串</code><br><small>选用此后端时必填 · 无默认值</small> | 非空。宿主上的密钥文件绝对路径。构建后端时读取文件并去掉首尾空白，剩余内容不能为空。此字段不向脚本注入密钥。 |
| <a class="api-member" id="backend-e2b-volume-mode" data-path="sandbox.backend.e2b.volume_mode" href="#backend-e2b-volume-mode"><code>sandbox.backend.e2b.volume_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"sync"`</small> | 取值 `"sync"`、`"fuse"`。选择 `sync` 在来宾中暂存文件，或选择 `fuse` 通过回调按需访问服务卷。后者需要模板提供 FUSE 环境。TypeScript SDK 的实时挂载还需要来宾能加载 Linux 版 `koffi`。 |
| <a class="api-member" id="backend-e2b-failure-retention-seconds" data-path="sandbox.backend.e2b.failure_retention_seconds" href="#backend-e2b-failure-retention-seconds"><code>sandbox.backend.e2b.failure_retention_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `0`</small> | 0–600。最后一次命令明确返回非零状态后，关闭会话时隔离保留实例的最长秒数。默认关闭。保留实例占用配额，容量不足、关闭后端或提供方回收可提前结束。授权撤销时应调用会话失效接口。 |
| <a class="api-member" id="backend-e2b-idle-seconds" data-path="sandbox.backend.e2b.idle_seconds" href="#backend-e2b-idle-seconds"><code>sandbox.backend.e2b.idle_seconds</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `0`</small> | 0–600。会话结束后保留健康实例的秒数。`0` 立即回收。正数允许相同隔离键和版本的会话复用空闲实例，不保证工作区持久化。 |
| <a class="api-member" id="backend-e2b-max-instances" data-path="sandbox.backend.e2b.max_instances" href="#backend-e2b-max-instances"><code>sandbox.backend.e2b.max_instances</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 `4`</small> | 1–128。单个后端对象的实例总上限，包含使用中和空闲实例。容量不足时先尝试回收空闲实例，仍无容量则报错。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.backend]
type = "e2b"

[sandbox.backend.e2b]
template = "reports-v1"
api_key_file = "/run/secrets/e2b-key"
volume_mode = "sync"
max_instances = 4
failure_retention_seconds = 0
idle_seconds = 30
```

## 使用条件

替换模板和文件路径后使用。示例允许健康实例空闲保留 30 秒，实际默认值为 0。脚本需要持久化结果时请显式保存工作区。详见[实例池与复用](../backend/pool)。

[后端准备与运行示例](../backend/e2b) · [选择其他后端](./backend)
