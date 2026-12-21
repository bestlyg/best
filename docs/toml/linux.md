---
title: Linux 本机执行 · TOML
pageClass: api-reference toml-detail
---

# Linux 本机执行

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在受信配置文件的 `[sandbox.backend]` 中指定 `type = "linux"`，参数写入 `[sandbox.backend.linux]`。在 Linux 上选择 `local` 时也会读取本表。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-linux-volume-mode" data-path="sandbox.backend.linux.volume_mode" href="#backend-linux-volume-mode"><code>sandbox.backend.linux.volume_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"fuse"`</small> | 取值 `"sync"`、`"fuse"`。通过 FUSE 按需访问服务卷，要求可访问 `/dev/fuse` 且安装 libfuse 2 或 libfuse 3 和卸载工具。TypeScript SDK 的实时挂载还需要 `koffi`。选 `sync` 时在执行前准备文件视图。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.backend]
type = "linux"

[sandbox.backend.linux]
volume_mode = "sync"
```

## 使用条件

示例选用同步模式，适合没有 FUSE 设备的环境。两种模式都需要 Bubblewrap 和可用的命名空间。脚本使用隔离环境里的解释器。

[后端准备与运行示例](../backend/linux) · [选择其他后端](./backend)
