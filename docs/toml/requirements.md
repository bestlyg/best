---
title: 管理员权限上限 · TOML
pageClass: api-reference toml-detail
---

# 管理员权限上限

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/requirements.schema.json)

管理员文件只包含顶层 `[network]` 与 `[filesystem]`。通过 `requirements` 参数独立传入。以下默认值适用于已提供此文件的情况。省略整个文件时，SDK 不叠加管理员策略。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="network" data-path="requirements.toml · network" href="#network"><code>network</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 禁止联网</small> | 规定应用可获得的最大网络权限。只要提供了管理员文件，即使省略该表，管理员网络策略也默认为 `deny`。 |
| <a class="api-member" id="network-mode" data-path="requirements.toml · network.mode" href="#network-mode"><code>network.mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"deny"`</small> | 取值 `"deny"`、`"allowlist"`、`"allow"`。`deny` 禁止联网，`allow` 不增加网络限制，`allowlist` 仅允许列表内的域名。内置后端只接受最终网络策略为 `deny` 的会话。 |
| <a class="api-member" id="network-allowed-domains" data-path="requirements.toml · network.allowed_domains" href="#network-allowed-domains"><code>network.allowed_domains</code></a><br><code class="api-type">字符串数组</code><br><small>allowlist 模式必填 · 默认 `[]`</small> | 元素不能为空字符串。模式为 `allowlist` 时必须提供非空列表。其余模式应省略或留空。多个白名单按完全相同的域名条目求交集，交集为空时禁止联网。 |
| <a class="api-member" id="filesystem" data-path="requirements.toml · filesystem" href="#filesystem"><code>filesystem</code></a><br><code class="api-type">表</code><br><small>可选 · 默认 无额外拒绝规则</small> | 管理员拒绝路径与应用拒绝路径合并。子模板和会话都不能撤销管理员的限制。 |
| <a class="api-member" id="filesystem-deny-read" data-path="requirements.toml · filesystem.deny_read" href="#filesystem-deny-read"><code>filesystem.deny_read</code></a><br><code class="api-type">字符串数组</code><br><small>可选 · 默认 `[]`</small> | 拒绝读取指定逻辑路径及其子路径，同时禁止写入。按完整路径段匹配，`/workspace/raw` 不会匹配 `/workspace/raw2`。 |
| <a class="api-member" id="filesystem-deny-write" data-path="requirements.toml · filesystem.deny_write" href="#filesystem-deny-write"><code>filesystem.deny_write</code></a><br><code class="api-type">字符串数组</code><br><small>可选 · 默认 `[]`</small> | 拒绝在指定逻辑路径及其子路径下创建、修改和删除文件。读取仍取决于卷能力和读权限。 |

<!-- /fields -->

## requirements.toml 示例

```toml
[network]
mode = "deny"
allowed_domains = []

[filesystem]
deny_read = ["/workspace/secrets"]
deny_write = ["/workspace/managed"]
```

## 应用管理员限制

::: code-group
```python [Python]
from best_sandbox import SandboxConfig

config = SandboxConfig.from_file("sandbox.toml", requirements="requirements.toml")
assert config.permissions().denies("/workspace/managed", write=True)
```

```ts [TypeScript]
import { SandboxConfig } from "best-sandbox"

const config = await SandboxConfig.fromFile("sandbox.toml", {
  requirements: "requirements.toml",
})
console.log(config.permissions().denies("/workspace/managed", true)) // true
```
:::

应用与管理员的[网络权限](./network)取交集，[文件拒绝路径](./filesystem)取并集。上例会阻止对 `/workspace/managed` 的写入，且禁止联网。管理员提供空文件时网络也默认为 `deny`。这里不能设置 `permissions`、`extends`、`env` 或 `backend`。
