---
title: 模板的文件权限 · TOML
pageClass: api-reference toml-detail
---

# 模板的文件权限

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在 `[sandbox.permissions.模板名.filesystem]` 中使用沙箱逻辑绝对路径。拒绝规则对指定路径以及它下面的所有目录和文件生效。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="permissions-profile-filesystem-deny-read" data-path="sandbox.permissions.*.filesystem.deny_read" href="#permissions-profile-filesystem-deny-read"><code>sandbox.permissions.&#42;.filesystem.deny_read</code></a><br><code class="api-type">字符串数组</code><br><small>可选 · 默认 `[]`</small> | 拒绝读取指定逻辑路径及其子路径，同时禁止写入。按完整路径段匹配，`/workspace/raw` 不会匹配 `/workspace/raw2`。 |
| <a class="api-member" id="permissions-profile-filesystem-deny-write" data-path="sandbox.permissions.*.filesystem.deny_write" href="#permissions-profile-filesystem-deny-write"><code>sandbox.permissions.&#42;.filesystem.deny_write</code></a><br><code class="api-type">字符串数组</code><br><small>可选 · 默认 `[]`</small> | 拒绝在指定逻辑路径及其子路径下创建、修改和删除文件。读取仍取决于卷能力和读权限。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox]
default_permissions = "reports"

[sandbox.permissions.reports.filesystem]
deny_read = ["/workspace/private"]
deny_write = ["/workspace/final"]
```

## 路径与生效范围

使用 `/` 分隔路径，禁止空路径段、`.`、`..`、反斜杠、控制字符和末尾斜杠。路径第一段必须对应会话中的[挂载](../volumes/vfs#bindings)。上例使用内置工作区，禁止读取或写入 `/workspace/private/data.csv`，允许读取但禁止修改 `/workspace/final/report.csv`。

模板继承时同名数组被整体替换。模板与[管理员限制](./requirements)及会话权限合并时，拒绝路径取并集。清空数组不能撤销管理员的限制，也不会赋予卷额外的写能力。
