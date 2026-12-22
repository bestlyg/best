---
title: 目录挂载 · TOML
pageClass: api-reference toml-detail
---

# 目录挂载

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

每个子表对应一个[目录卷](../volumes/directory)。应用显式指定受信源目录。分层时整表替换，空的 [sandbox.mounts] 清空挂载。下例中脚本能读项目，能写缓存，成果仍放在独立工作区。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="mounts" data-path="sandbox.mounts" href="#mounts"><code>sandbox.mounts</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 受信宿主目录映射。分层时整表替换，目标名不能和程序提供的挂载重复。 |
| <a class="api-member" id="mounts-name" data-path="sandbox.mounts.*" href="#mounts-name"><code>sandbox.mounts.&#42;</code></a><br><code class="api-type">表</code><br><small>声明此挂载时必填 · 无默认值</small> | 星号替换为顶级目录名，如 project 对应 /project。以小写字母开头，后续可用小写字母、数字、下划线和短横线。最多 255 个字符。可使用 /workspace，不能覆盖临时目录或系统路径，也不能使用 Windows 设备名。 |
| <a class="api-member" id="mounts-name-type" data-path="sandbox.mounts.*.type" href="#mounts-name-type"><code>sandbox.mounts.&#42;.type</code></a><br><code class="api-type">字符串</code><br><small>声明此挂载时必填 · 无默认值</small> | 取值 `"directory"`。指定目录卷。服务卷通过程序构造。 |
| <a class="api-member" id="mounts-name-path" data-path="sandbox.mounts.*.path" href="#mounts-name-path"><code>sandbox.mounts.&#42;.path</code></a><br><code class="api-type">字符串</code><br><small>声明此挂载时必填 · 无默认值</small> | 非空。宿主机已存在的专用目录的绝对路径，不能使用文件系统根目录。 |
| <a class="api-member" id="mounts-name-mode" data-path="sandbox.mounts.*.mode" href="#mounts-name-mode"><code>sandbox.mounts.&#42;.mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"sync"`</small> | 取值 `"sync"`、`"bind"`。sync 使用同步副本。bind 直接挂载整个目录，限本地 Linux 和 Docker。 |
| <a class="api-member" id="mounts-name-writable" data-path="sandbox.mounts.*.writable" href="#mounts-name-writable"><code>sandbox.mounts.&#42;.writable</code></a><br><code class="api-type">布尔值</code><br><small>可选 · 默认 `false`</small> | 开启全部修改能力，仍受会话权限限制。bind 会立即修改源文件，退出失败也不撤销。 |

<!-- /fields -->

## sandbox.toml 示例

把两个路径换成 Docker 可以访问的两个独立目录。Python 和 TypeScript 都可以用此配置执行 Bash。

```toml
[sandbox.backend]
type = "docker"
[sandbox.backend.docker]
image = "python:3.12-slim"
lifecycle = "session"

[sandbox.mounts.project]
type = "directory"
path = "/srv/report/input"
mode = "bind"
writable = false

[sandbox.mounts.cache]
type = "directory"
path = "/srv/report/cache"
mode = "bind"
writable = true

[sandbox.env]
XDG_CACHE_HOME = "/cache"
```

## 权限检查

`deny_write = ["/cache"]` 可以把整个缓存目录降为只读。要屏蔽单个文件或要求手动提交修改，请选 `sync`。直接挂载的权限条件和缓存清理责任见[原生目录挂载](../volumes/bind)。
