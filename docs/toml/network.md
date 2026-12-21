---
title: 模板的网络权限 · TOML
pageClass: api-reference toml-detail
---

# 模板的网络权限

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在 `[sandbox.permissions.模板名.network]` 中设置。下表示例同时定义两个模板，默认选择可用于内置后端的 `offline`。数组和网络模式需要一起考虑。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="permissions-profile-network-mode" data-path="sandbox.permissions.*.network.mode" href="#permissions-profile-network-mode"><code>sandbox.permissions.&#42;.network.mode</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"deny"`</small> | 取值 `"deny"`、`"allowlist"`、`"allow"`。`deny` 禁止联网，`allow` 不增加网络限制，`allowlist` 仅允许列表内的域名。内置后端只接受最终网络策略为 `deny` 的会话。 |
| <a class="api-member" id="permissions-profile-network-allowed-domains" data-path="sandbox.permissions.*.network.allowed_domains" href="#permissions-profile-network-allowed-domains"><code>sandbox.permissions.&#42;.network.allowed_domains</code></a><br><code class="api-type">字符串数组</code><br><small>allowlist 模式必填 · 默认 `[]`</small> | 元素不能为空字符串。模式为 `allowlist` 时必须提供非空列表。其余模式应省略或留空。多个白名单按完全相同的域名条目求交集，交集为空时禁止联网。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox]
default_permissions = "offline"

[sandbox.permissions.offline.network]
mode = "deny"

[sandbox.permissions.docs.network]
mode = "allowlist"
allowed_domains = ["docs.example.org", "assets.example.org"]
```

## 网络限制如何合并

`docs` 模板描述允许访问的域名。管理员只允许 `docs.example.org` 时，交集只保留这一项。任一层选择 `deny` 都会禁止联网。内置后端无法执行白名单过滤，最终策略允许联网时会拒绝打开会话。详见[网络策略的交集](../concepts/permissions#网络策略的交集)。

子模板从 `allowlist` 切换到 `deny` 或 `allow` 时，要同时设置 `allowed_domains = []` 清空继承的列表。
