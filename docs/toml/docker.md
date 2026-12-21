---
title: Docker 镜像执行 · TOML
pageClass: api-reference toml-detail
---

# Docker 镜像执行

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在受信配置文件的 `[sandbox.backend]` 中指定 `type = "docker"`，参数写入 `[sandbox.backend.docker]`。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-docker-lifecycle" data-path="sandbox.backend.docker.lifecycle" href="#backend-docker-lifecycle"><code>sandbox.backend.docker.lifecycle</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"execution"`</small> | 取值 `"execution"`、`"session"`。execution 每次运行使用独立容器。session 在同一会话内复用容器，失败、超时或视图变化时回收。 |
| <a class="api-member" id="backend-docker-image" data-path="sandbox.backend.docker.image" href="#backend-docker-image"><code>sandbox.backend.docker.image</code></a><br><code class="api-type">字符串</code><br><small>选用此后端时必填 · 无默认值</small> | 非空。Docker 已有的本地镜像引用，支持标签和摘要。至少两个字符，首字符为英文字母或数字，其余可用英文字母、数字和 `./_:@-`。镜像需包含所选解释器。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.backend]
type = "docker"

[sandbox.backend.docker]
image = "python:3.12-slim"
lifecycle = "session"
```

## 使用条件

此示例在 Python SDK 下使用镜像里的 Python。Node SDK 执行 TypeScript 时请选择带对应版本 Node.js 的镜像。如需每条命令从干净容器开始，省略 lifecycle。复用模式要求镜像带有 /bin/sleep。目录卷还可以[直接挂载](../volumes/bind)。

[后端准备与运行示例](../backend/docker) · [选择其他后端](./backend)
