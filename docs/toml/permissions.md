---
title: 命名权限模板与继承 · TOML
pageClass: api-reference toml-detail
---

# 命名权限模板与继承

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

用 `[sandbox.permissions.模板名]` 声明模板。下表的 `*` 表示模板名。模板字段列出未继承时的默认值，继承后缺省字段沿用父模板。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="permissions-profile" data-path="sandbox.permissions.*" href="#permissions-profile"><code>sandbox.permissions.&#42;</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 无预设模板</small> | 星号代表自定义模板名，如 `reports`。每个模板可以独立配置网络与文件规则，也可以继承一个父模板。 |
| <a class="api-member" id="permissions-profile-extends" data-path="sandbox.permissions.*.extends" href="#permissions-profile-extends"><code>sandbox.permissions.&#42;.extends</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 无父模板</small> | 非空。从一个已定义的模板继承规则。先合并父模板，再覆盖子模板中的同名键。不存在的父级和循环引用会导致加载失败。 |
| <a class="api-member" id="permissions-profile-network" data-path="sandbox.permissions.*.network" href="#permissions-profile-network"><code>sandbox.permissions.&#42;.network</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 禁止联网</small> | 设置[网络模式与域名列表](./network)。存在父模板时先继承父级设置。 |
| <a class="api-member" id="permissions-profile-filesystem" data-path="sandbox.permissions.*.filesystem" href="#permissions-profile-filesystem"><code>sandbox.permissions.&#42;.filesystem</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 无额外拒绝规则</small> | 限制[逻辑路径的读取与写入](./filesystem)。同名数组会替换父模板中的整个列表。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox]
default_permissions = "reports"

[sandbox.permissions.base.network]
mode = "deny"

[sandbox.permissions.base.filesystem]
deny_read = ["/workspace/private"]
deny_write = ["/workspace/raw"]

[sandbox.permissions.reports]
extends = "base"

[sandbox.permissions.reports.filesystem]
deny_write = ["/workspace/final"]
```

## 结果与选择方式

`reports` 继承禁止联网和禁止读取 `/workspace/private`。它的 `deny_write` 替换父级数组，只有 `/workspace/final` 留在写入拒绝列表中。需要一直保护 `/workspace/raw` 时，将它放进[管理员文件](./requirements)。

`default_permissions` 可以省略。只有声明模板并不会自动选中它。要选择 `base`，Python 使用 `config.create(profile="base")`，TypeScript 使用 `await config.create({ profile: "base" })`。加载时会检查所有模板，包括没有选中的模板。
