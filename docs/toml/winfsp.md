---
title: Windows 的 WinFsp 实时读写 · TOML
pageClass: api-reference toml-detail
---

# Windows 的 WinFsp 实时读写

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在受信配置文件的 `[sandbox.backend]` 中指定 `type = "winfsp"`，参数写入 `[sandbox.backend.winfsp]`。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-winfsp-volume-mode" data-path="sandbox.backend.winfsp.volume_mode" href="#backend-winfsp-volume-mode"><code>sandbox.backend.winfsp.volume_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"fuse"`</small> | 取值 `"sync"`、`"fuse"`。使用 WinFsp 2.x 实时读写授权卷。宿主需能创建目录符号链接，每个并发实时卷占用一个空闲盘符。选 `sync` 无需驱动或盘符。 |
| <a class="api-member" id="backend-winfsp-python" data-path="sandbox.backend.winfsp.python" href="#backend-winfsp-python"><code>sandbox.backend.winfsp.python</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 在宿主 PATH 查找 `python.exe`</small> | 非空。Windows Python 可执行文件。使用 AppContainer 可读取的系统级安装，建议用 TOML 单引号保留路径中的反斜杠。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.backend]
type = "winfsp"

[sandbox.backend.winfsp]
volume_mode = "fuse"
python = 'C:\Program Files\Python312\python.exe'
```

## 使用条件

实时写入可能在脚本失败后保留。检查本地 NTFS 临时目录，按实际安装位置修改 Python 路径。两种模式都需要 AppContainer 和 Job Object，TypeScript SDK 还需要 Windows 版 `koffi`。脚本不能调用宿主 Command。

[后端准备与运行示例](../backend/winfsp) · [选择其他后端](./backend)
