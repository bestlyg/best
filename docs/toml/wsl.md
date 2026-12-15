---
title: Windows 的 WSL2 执行 · TOML
pageClass: api-reference toml-detail
---

# Windows 的 WSL2 执行

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在第一份配置文件的 `[backend]` 中指定 `type = "wsl"`，参数写入 `[backend.wsl]`。在 Windows 上选择 `local` 时也会读取本表。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-wsl-distribution" data-path="backend.wsl.distribution" href="#backend-wsl-distribution"><code>backend.wsl.distribution</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 系统默认发行版</small> | 填写 `wsl.exe --list --quiet` 显示的 WSL2 注册名。限 1–128 个字符，以英文字母或数字开头，还可含点、下划线、连字符和非末尾空格。 |
| <a class="api-member" id="backend-wsl-volume-mode" data-path="backend.wsl.volume_mode" href="#backend-wsl-volume-mode"><code>backend.wsl.volume_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"fuse"`</small> | 取值 `"sync"`、`"fuse"`。在 WSL2 发行版内挂载服务卷。使用 `fuse` 需要来宾中的 FUSE 设备和库。选 `sync` 可仅使用文件快照。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[backend]
type = "wsl"

[backend.wsl]
distribution = "Ubuntu 24.04"
volume_mode = "sync"
```

## 使用条件

将示例名称换成本机发行版注册名。发行版内需要安装 `/usr/local/bin/best-sandbox-runner` 和 Bubblewrap。选择 `sync` 仍需要 WSL2。

[后端准备与运行示例](../backend/wsl) · [选择其他后端](./backend)
