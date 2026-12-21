---
title: AgentENV 模板与客户端 · TOML
pageClass: api-reference toml-detail
---

# AgentENV 模板与客户端

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在受信配置文件的 `[sandbox.backend]` 中指定 `type = "agentenv"`，参数写入 `[sandbox.backend.agentenv]`。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="backend-agentenv-template" data-path="sandbox.backend.agentenv.template" href="#backend-agentenv-template"><code>sandbox.backend.agentenv.template</code></a><br><code class="api-type">字符串</code><br><small>选用此后端时必填 · 无默认值</small> | 非空。交给 `aenv start` 的模板标识。以英文字母或数字开头，后续还允许 `_./:@-`。模板需包含 Bash、Bubblewrap、对应 SDK 的解释器和所用脚本的解释器。SDK 可自动上传执行模块。 |
| <a class="api-member" id="backend-agentenv-cli" data-path="sandbox.backend.agentenv.cli" href="#backend-agentenv-cli"><code>sandbox.backend.agentenv.cli</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 `"aenv"`</small> | 非空。宿主 AgentENV 客户端的名称或路径。由部署方完成认证，SDK 用它启动、执行和回收实例。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.backend]
type = "agentenv"

[sandbox.backend.agentenv]
template = "reports-v1"
cli = "aenv"
```

## 使用条件

客户端在宿主运行，每次会话按模板创建环境并在结束后回收。只支持同步文件传输与宿主侧 Service。

[后端准备与运行示例](../backend/agentenv) · [选择其他后端](./backend)
