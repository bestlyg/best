---
title: Windows 的 WinFsp 实时读写 · TOML
pageClass: api-reference toml-detail
---

# Windows 的 WinFsp 实时读写

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在第一份配置文件的 `[backend]` 中指定 `type = "winfsp"`，参数写入 `[backend.winfsp]`。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-winfsp-volume-mode" data-path="backend.winfsp.volume_mode" href="#backend-winfsp-volume-mode"><code>backend.winfsp.volume_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"fuse"`</small> | 取值 `"sync"`、`"fuse"`。通过 WinFsp 2.x 实时访问服务卷，允许在卷权限内写入。选 `sync` 时不需要安装驱动。 |
| <a class="api-member" id="backend-winfsp-python" data-path="backend.winfsp.python" href="#backend-winfsp-python"><code>backend.winfsp.python</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 在宿主 PATH 查找 `python.exe`</small> | 非空。Windows Python 可执行文件。使用 AppContainer 可读取的系统级安装，建议用 TOML 单引号保留路径中的反斜杠。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[backend]
type = "winfsp"

[backend.winfsp]
volume_mode = "fuse"
python = 'C:\Program Files\Python312\python.exe'
```

## 使用条件

实时写入可能在脚本退出前生效。请按实际安装位置修改 Python 路径，检查 WinFsp 驱动和 NTFS 临时目录。两个原生 Windows 后端均为实验性支持。

[后端准备与运行示例](../backend/winfsp) · [选择其他后端](./backend)
