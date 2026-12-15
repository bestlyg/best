---
title: Docker 镜像执行 · TOML
pageClass: api-reference toml-detail
---

# Docker 镜像执行

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在第一份配置文件的 `[backend]` 中指定 `type = "docker"`，参数写入 `[backend.docker]`。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-docker-image" data-path="backend.docker.image" href="#backend-docker-image"><code>backend.docker.image</code></a><br><code class="api-type">字符串</code><br><small>选用此后端时必填 · 无默认值</small> | 非空。Docker 已有的本地镜像引用，支持标签和摘要。至少两个字符，首字符为英文字母或数字，其余可用英文字母、数字和 `./_:@-`。镜像需包含所选解释器。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[backend]
type = "docker"

[backend.docker]
image = "python:3.12-slim"
```

## 使用条件

此示例在 Python SDK 下使用镜像里的 Python。Node SDK 执行 TypeScript 时请选择带对应版本 Node.js 的镜像。每次执行使用临时容器，仅支持同步文件视图。

[后端准备与运行示例](../backend/docker) · [选择其他后端](./backend)
