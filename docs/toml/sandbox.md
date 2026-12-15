---
title: 主配置文件的顶层字段 · TOML
pageClass: api-reference toml-detail
---

# 主配置文件的顶层字段

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

应用通过 [Python 的 from_file](../api/python/sandboxconfig) 或 [TypeScript 的 fromFile](../api/typescript/sandboxconfig) 指定配置文件。文件名可自定。顶层的 `runtimes`、`default_permissions` 要写在第一个表声明之前。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="runtimes" data-path="runtimes" href="#runtimes"><code>runtimes</code></a><br><code class="api-type">字符串数组</code><br><small>可选 · 默认 Python `["bash", "python"]`，Node `["bash", "ts"]`</small> | 取值 `"bash"`、`"python"`、`"ts"`、`"js"`，至少 1 项，不可重复。按顺序启用脚本入口。显式列表整体替换默认值，执行端要安装对应解释器。只有第一份文件能设置。 |
| <a class="api-member" id="env" data-path="env" href="#env"><code>env</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 向脚本和回调传入普通字符串。加载顺序和保留名称见 [env](./env)。 |
| <a class="api-member" id="backend" data-path="backend" href="#backend"><code>backend</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 自动选择本机后端</small> | 选择执行环境并设置各后端参数。只有第一份文件能声明此表及其子表。详见 [backend](./backend)。 |
| <a class="api-member" id="default-permissions" data-path="default_permissions" href="#default-permissions"><code>default_permissions</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 不选命名模板</small> | 非空。填入 [permissions](./permissions) 中的模板名。未选择模板时禁止联网，文件拒绝列表为空。管理员限制仍然生效。 |
| <a class="api-member" id="permissions" data-path="permissions" href="#permissions"><code>permissions</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 `{}`</small> | 按名称组织可复用的权限模板。用 [default_permissions](./sandbox#default-permissions) 或创建时的 `profile` 选择。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
runtimes = ["bash", "python", "ts"]
default_permissions = "reports"

[env]
REPORT_FORMAT = "csv"

[backend]
type = "local"

[permissions.reports.filesystem]
deny_write = ["/workspace/final"]
```

## 配置如何生效

这份配置启用 Bash、Python 和 TypeScript。运行 Python 需要执行端提供 Python 3，运行 TypeScript 需要支持类型擦除的 Node.js。可选的 `js` 入口使用独立的 JavaScript 解析方式。参见[执行脚本](../concepts/execution)。

多份配置按传入顺序合并。只有第一份文件能指定 `runtimes` 和 `backend`。后续文件可修改默认模板、模板内容和环境变量。表递归合并，数组整体替换。管理员通过独立的 [requirements.toml](./requirements) 设置不可放宽的上限。

创建实例时，宿主可显式指定 `runtimes` 或选择其他 `profile`。文件里的键统一使用下划线，例如 `default_permissions`。
