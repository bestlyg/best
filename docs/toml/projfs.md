---
title: Windows 的 ProjFS 按需读取 · TOML
pageClass: api-reference toml-detail
---

# Windows 的 ProjFS 按需读取

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在受信配置文件的 `[sandbox.backend]` 中指定 `type = "projfs"`，参数写入 `[sandbox.backend.projfs]`。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-projfs-volume-mode" data-path="sandbox.backend.projfs.volume_mode" href="#backend-projfs-volume-mode"><code>sandbox.backend.projfs.volume_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"projfs"`</small> | 取值 `"projfs"`、`"sync"`。通过 Windows 可选组件 Client-ProjFS 按需读取只读服务卷。可写卷同步回写。选 `sync` 时无需加载该组件。 |
| <a class="api-member" id="backend-projfs-python" data-path="sandbox.backend.projfs.python" href="#backend-projfs-python"><code>sandbox.backend.projfs.python</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 在宿主 PATH 查找 `python.exe`</small> | 非空。Windows Python 可执行文件。使用 AppContainer 可读取的系统级安装，建议用 TOML 单引号保留路径中的反斜杠。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.backend]
type = "projfs"

[sandbox.backend.projfs]
volume_mode = "projfs"
python = 'C:\Program Files\Python312\python.exe'
```

## 使用条件

适合通过只读服务卷访问远端资源。投影模式需要启用 Client-ProjFS 并使用本地 NTFS。将示例路径替换为实际 Python 安装位置。两种模式都需要 AppContainer 和 Job Object，TypeScript SDK 还需要 Windows 版 `koffi`。脚本不能调用宿主 Command。

[后端准备与运行示例](../backend/projfs) · [选择其他后端](./backend)
