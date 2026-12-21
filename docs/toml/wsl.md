---
title: Windows 的 WSL2 执行 · TOML
pageClass: api-reference toml-detail
---

# Windows 的 WSL2 执行

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在受信配置文件的 `[sandbox.backend]` 中指定 `type = "wsl"`，参数写入 `[sandbox.backend.wsl]`。在 Windows 上选择 `local` 时也会读取本表。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-wsl-distribution" data-path="sandbox.backend.wsl.distribution" href="#backend-wsl-distribution"><code>sandbox.backend.wsl.distribution</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 系统默认发行版</small> | 填写 `wsl.exe --list --quiet` 显示的 WSL2 注册名。限 1–128 个字符，以英文字母或数字开头，还可含点、下划线、连字符和非末尾空格。 |
| <a class="api-member" id="backend-wsl-volume-mode" data-path="sandbox.backend.wsl.volume_mode" href="#backend-wsl-volume-mode"><code>sandbox.backend.wsl.volume_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"fuse"`</small> | 取值 `"sync"`、`"fuse"`。在 WSL2 发行版内挂载服务卷。使用 `fuse` 需要发行版内的 FUSE 设备、libfuse 2 或 libfuse 3 和卸载工具。TypeScript SDK 还需要 Linux 版 `koffi`。选 `sync` 可跳过这些挂载依赖。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.backend]
type = "wsl"

[sandbox.backend.wsl]
distribution = "Ubuntu 24.04"
volume_mode = "sync"
```

## 使用条件

将示例名称换成本机发行版注册名。两种模式都需要发行版内的 Bash、Bubblewrap 和对应 SDK 的解释器。TypeScript SDK 还需 util-linux。

[后端准备与运行示例](../backend/wsl) · [选择其他后端](./backend)
