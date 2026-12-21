---
title: macOS 本机执行 · TOML
pageClass: api-reference toml-detail
---

# macOS 本机执行

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在受信配置文件的 `[sandbox.backend]` 中指定 `type = "macos"`，参数写入 `[sandbox.backend.macos]`。在 macOS 上选择 `local` 时也会读取本表。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-macos-volume-mode" data-path="sandbox.backend.macos.volume_mode" href="#backend-macos-volume-mode"><code>sandbox.backend.macos.volume_mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"webdav"`</small> | 取值 `"webdav"`、`"sync"`、`"fuse"`。WebDAV 用系统客户端按需读取只读服务卷。可写卷使用同步回写。显式选择 `fuse` 需要 macFUSE 5，实时服务卷只支持读取。TypeScript SDK 在此模式需要 `koffi`。 |
| <a class="api-member" id="backend-macos-runtime-paths" data-path="sandbox.backend.macos.runtime_paths" href="#backend-macos-runtime-paths"><code>sandbox.backend.macos.runtime_paths</code></a><br><code class="api-type">字符串数组</code><br><small>可选 · 默认 空数组</small> | 元素不能为空字符串。最多 32 个受信依赖的绝对路径。只读授权给单个文件或目录树，不会自动加入 PATH。 |
| <a class="api-member" id="backend-macos-python" data-path="sandbox.backend.macos.python" href="#backend-macos-python"><code>sandbox.backend.macos.python</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 Python SDK 用 `sys.executable`，Node SDK 用 `"python3"`</small> | 非空。在宿主上解析 Python 解释器名称或路径。用于 Python 脚本，解释器及依赖必须能在 Seatbelt 限制下读取。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.backend]
type = "macos"

[sandbox.backend.macos]
volume_mode = "webdav"
python = "python3"
runtime_paths = []
```

## 使用条件

运行 Python 时，示例会在宿主查找 `python3`。若要使用启动 Python SDK 的虚拟环境，省略 `python`。目录卷使用同步副本，工作区可选[增量传输](../concepts/workspace#传输与提交)。详见 [WebDAV](../volumes/webdav)。

[后端准备与运行示例](../backend/macos) · [选择其他后端](./backend)
