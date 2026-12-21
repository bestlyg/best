---
title: MicroVM 与 SSH 连接 · TOML
pageClass: api-reference toml-detail
---

# MicroVM 与 SSH 连接

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在受信配置文件的 `[sandbox.backend]` 中指定 `type = "microvm"`，参数写入 `[sandbox.backend.microvm]`。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-microvm-host" data-path="sandbox.backend.microvm.host" href="#backend-microvm-host"><code>sandbox.backend.microvm.host</code></a><br><code class="api-type">字符串</code><br><small>选用此后端时必填 · 无默认值</small> | 非空。SSH 目的地址，可写主机名、SSH 别名或 `user@host`。以英文字母或数字开头，后续还允许 `._@:-`。端口使用单独的 `port` 字段。 |
| <a class="api-member" id="backend-microvm-ssh" data-path="sandbox.backend.microvm.ssh" href="#backend-microvm-ssh"><code>sandbox.backend.microvm.ssh</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"ssh"`</small> | 非空。宿主 OpenSSH 客户端的名称或路径。只写单个可执行文件，不在其中拼接参数。 |
| <a class="api-member" id="backend-microvm-port" data-path="sandbox.backend.microvm.port" href="#backend-microvm-port"><code>sandbox.backend.microvm.port</code></a><br><code class="api-type">整数</code><br><small>可选 · 默认 由 SSH 配置决定，通常为 `22`</small> | 1–65535。指定连接端口。设置后以 `-p` 传给 SSH 客户端。 |
| <a class="api-member" id="backend-microvm-identity-file" data-path="sandbox.backend.microvm.identity_file" href="#backend-microvm-identity-file"><code>sandbox.backend.microvm.identity_file</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 由 SSH 客户端选择</small> | 非空。宿主私钥文件路径，以 `-i` 参数传递。建议使用绝对路径，确保启动 SDK 的用户可以读取。 |
| <a class="api-member" id="backend-microvm-volume-mode" data-path="sandbox.backend.microvm.volume_mode" href="#backend-microvm-volume-mode"><code>sandbox.backend.microvm.volume_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"sync"`</small> | 取值 `"sync"`、`"fuse"`。在 SSH 通道上传输文件快照。选择 `fuse` 会通过同一通道处理实时卷回调，需要在虚拟机内配置 FUSE。TypeScript SDK 的实时挂载还需要来宾能加载 Linux 版 `koffi`。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.backend]
type = "microvm"

[sandbox.backend.microvm]
host = "runner@vm.example.org"
port = 2222
ssh = "ssh"
identity_file = "/run/secrets/runner_key"
volume_mode = "sync"
```

## 使用条件

连接已部署的 Linux 来宾。宿主预先登记主机密钥，使用非交互认证。SDK 通过非交互 SSH [检查并按需上传执行模块](../concepts/protocol#guest-setup)。关闭会话不会销毁虚拟机。

[后端准备与运行示例](../backend/microvm) · [选择其他后端](./backend)
