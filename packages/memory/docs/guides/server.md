# 独立 HTTP 服务

Python SDK 可以直接导入。需要跨进程接入时，安装同一发行包的 `server` 依赖。HTTP 入口为一个进程持有一个 `BestMemory` 实例，启动和退出均走 SDK 生命周期。

```mermaid
sequenceDiagram
  participant C as HTTP 调用方
  participant H as HTTP 服务
  participant A as 宿主访问策略
  participant M as BestMemory
  H->>M: 生命周期启动并装配插件
  C->>H: Bearer + 空间选择 + 写入或召回
  H->>A: 解析凭据
  A-->>H: 可信主体与空间授权
  H->>M: 传入收窄后的本次范围
  M-->>H: 提交回执或已核验证据
  H-->>C: 返回精确版本与证据
  H->>M: 排空请求后关闭
```

```bash
export BEST_MEMORY_SERVER_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uv run --extra server best-memory serve --port 8000
```

也可先执行 `pip install '.[server]'`，再直接运行 `best-memory serve`。省略配置时使用 InMemory，监听回环地址。默认凭据映射到 `local` 租户的 `default` 空间，同一进程内的后续请求可读到之前的提交。

```bash
curl --fail http://127.0.0.1:8000/healthz

curl --fail http://127.0.0.1:8000/v1/observations \
  -H "Authorization: Bearer $BEST_MEMORY_SERVER_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"space_id":"default","sources":[{"source_id":"note","source_version":"1","speaker":"user","text":"发票统一使用 PDF。"}]}'

curl --fail http://127.0.0.1:8000/v1/recall \
  -H "Authorization: Bearer $BEST_MEMORY_SERVER_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"spaces":["default"],"query":"发票","budget":2000,"limit":10}'
```

`POST /v1/evidence` 接收 `{"ref": ...}`，其中 `ref` 直接取写入回执或召回证据的引用。回执里有精确来源版本，每条证据包含正文、原文区间、出处、分数及 `request_only`。省略 `spaces` 时使用权限策略为该凭据计算出的上限。显式空集合或 `"allowed_refs":[]` 返回空结果。请求越出可读或可写空间时返回 403，无法回读的精确引用返回 404。状态接口 `GET /v1/status` 只展示当前授权主体及其空间。

已保存一组有序摘要或原文引用时，可在一个请求中调用 `POST /v1/evidence/batch`。将精确引用依次放入 `ordered_refs`。返回的 `evidence` 保留首次出现的顺序，逐项复核当前版本、来源和数据策略。缺失、失效及不可读的条目均省略。需要完整交付时，先核对返回的引用与去重后的请求清单，再把正文交给下游。

下面的 `ordered-evidence.json` 由宿主从 SDK 返回的引用生成，格式为 `{"ordered_refs":[...]}`。可选的 `spaces` 和 `allowed_refs` 继续收窄范围，`query` 用于本次证据使用策略。

```bash
curl --fail http://127.0.0.1:8000/v1/evidence/batch \
  -H "Authorization: Bearer $BEST_MEMORY_SERVER_TOKEN" \
  -H 'Content-Type: application/json' \
  --data-binary @ordered-evidence.json
```

召回、精确回读及上下文中的证据均以 `occurred_at` 表示来源时间，以 `valid_from` 和 `valid_until` 表示记忆版本的业务有效期。起点包含，终点排除。未声明的端点和原始来源的两个端点均为 `null`。按历史时点读取时，通过请求的 `at` 选择证据，并使用证据的有效期向下游解释该版本为何适用。

## 观察写入与处理阶段

`POST /v1/observations` 的每个 `sources` 元素可带 `expected_previous_version`。省略字段允许普通修订，`null` 要求此前未登记，字符串要求当前头与该版本完全相同。例如将撤回版本 `withdrawn-r` 恢复为新版本，提交：

```json
{
  "space_id": "inbox",
  "sources": [{
    "source_id": "preferences",
    "source_version": "upstream-c",
    "expected_previous_version": "withdrawn-r",
    "speaker": "user",
    "text": "For this workspace, export in CSV."
  }],
  "wait_for": "accepted"
}
```

当前头与预期不符时返回 `409`。重新登记已撤回的来源也须明确指定当前撤回版本。相同版本和正文的原请求可安全重试，并返回原回执。

## 配置与部署

下面的 `memory.toml` 使用持久化 SQLite，按服务账号划分空间。先给 `ACCOUNTS_MEMORY_TOKEN` 设置随机凭据，再执行 `uv run --extra server best-memory serve --config memory.toml --port 8000`。

```toml
access = "http_access"

[bindings.store]
plugin_id = "sqlite.store"
options = { path = "./memory.sqlite3" }

[bindings.http_access]
plugin_id = "http.bearer"

[[bindings.http_access.options.grants]]
token_env = "ACCOUNTS_MEMORY_TOKEN"
tenant_id = "company"
principal_id = "accounts"
read_spaces = ["accounts", "shared"]
write_spaces = ["accounts"]
```

使用 `best-memory serve --preset qwen38-27b --factory your_app:build --config memory.toml` 时，可信工厂接收 `config_file` 和 `preset`，并将它们连同模型、向量和授权插件传给 `BestMemory`。在 `GET /v1/status` 核对预设名称及版本。HTTP 请求不能指定 Python 工厂或切换预设。

配置优先级为 Python 显式配置、环境、TOML、所选预设、内置默认值。启动器只从本机加载配置和插件。凭据读取环境变量，客户端提供的空间或引用只是缩小选择。给多个租户发凭据时添加多项 `grants`，每项使用不同的环境凭据。使用企业认证时，通过 `--factory your_app:memory` 载入 `memory(config_file=...)` 返回的 SDK 实例，在其 `access` 插件中处理 `best_memory_server.BearerRequest`。返回只读 `ReadScope` 或含写入授权的 `AccessContext`，后台任务仍使用宿主在构造时传入的调度授权。

默认 InMemory 和进程内向量索引各自属于单进程。CLI 固定单 worker。SQLite 让同一实例重启后保留版本和偏移。多实例部署须由宿主选择可共享的语义、正文和向量后端，验证跨实例一致性，并控制调度的消费归属。对外监听时在受信入口终止 TLS，并按宿主部署策略限制请求体、并发和超时。

## 调用已配置的处理器与视图

除健康检查外，所有接口使用相同的 Bearer 授权。目录、上下文、处理器和反馈需要在 SDK 配置中启用相应插件。

| 端点 | 请求字段与返回 |
| --- | --- |
| `POST /v1/recall` | `query`、`budget`、`limit`、可选 `spaces`、`allowed_refs` 和 `attributes`。本次动态查询使用 `source_queries` 数组，每项指定已注册的 `space_id`、`connection_id` 和提供方参数 `parameters` |
| `POST /v1/evidence` | 接收精确 `ref`。显式 `historical` 和带时区的 `at` 沿用 SDK 的历史查询规则。同一对象再次登记或发布后，撤回之前的证据版本仍无法交付 |
| `POST /v1/evidence/batch` | 接收 `ordered_refs`、可选 `spaces`、`allowed_refs` 和 `query`，返回按首次出现顺序核验过的当前 `evidence` |
| `POST /v1/summaries/compact` | 接收 `ordered_refs`、`limit`、`budget` 和可选 `subject`，返回有序 `refs`。需要配置一个摘要插件，并对这些引用所在的同一空间拥有读写权限 |
| `POST /v1/context` | `view`、`budget`、`query`，返回 `items` 和 `missing`。可选 `request_id`、`session_id`、`task`、`data` 由宿主视图策略按认证主体解释，`attributes` 传给召回触发规则 |
| `POST /v1/views/{name}/list` | `path`、可选 `spaces`、`allowed_refs` 与业务选择，返回当次可见的子项 |
| `POST /v1/views/{name}/search` | `query`、`budget`、可选的 `limit`、`path`、`task` 与读取范围。未提供路径时按任务选目录 |
| `POST /v1/views/{name}/observations` | 必填 `path` 和 `sources`，版本条件与普通观察接口相同。服务端选择唯一写目标，客户端不能指定 `space_id` |
| `POST /v1/views/{name}/file` | 与列目录共用输入，返回虚拟文件正文。请求 `index.md` 会重新生成当前目录介绍 |
| `POST /v1/processors/run` | `space_id`、已配置的 `processor`，返回本轮形成回执。需要同一空间的读写权限 |
| `POST /v1/operations/status` | `space_id`、`operation_id`，按可读范围返回提交回执和消费者偏移 |
| `POST /v1/feedback` | `target` 为使用过的记忆引用，另传 `stage`、`execution_id`、`succeeded`、`observations`。可选 `reward` 和 `environment_id` 保存在执行结果断言。配置一个 `feedback` 端口实例 |
| `POST /v1/executions` | `messages` 为按顺序记录的原始来源引用，另提供 `execution_id`、`succeeded`、`observations` 和可选 `reward`。可选 `task_intent` 为首条用户请求中的原文目标。可选 `execution_receipts` 从 `messages` 中选出宿主确认含 `executed_call` 的精确工具返回版本。启用带范围的历史观察时，宿主可传入 `environment_id`。配置一个 `execution_memory` 端口实例 |

配置了[带条件的画像](advanced.md#按业务条件形成和使用画像)时，HTTP 复用 SDK 的匹配逻辑。应用可以在 `/v1/recall` 的请求体中传入 `{"query":"发票格式","budget":4000,"attributes":{"shift":"夜班"}}`。条件值与引文中保存的值精确匹配，已形成事实的正文包含其条件。`attributes` 为空对象时只选通用事实，省略时允许浏览各条件下的可见事实。宿主也可将相同属性传给由召回触发的 `/v1/context` 规则。

`/v1/context` 按视图选择长期、会话和请求规则。应用应在策略里校验会话归属和业务选择，使用收到的 `ReadScope.principal_id` 与空间范围。列表与文件只能指定虚拟路径。动态来源是否保存引用、原文、索引和派生结果，按连接配置应用至 HTTP 入口。证据响应带 `Cache-Control: no-store`。调用方取得 `request_only` 证据后应只在本次请求中使用。

将[执行状态示例](../../examples/execution_checkpoint.py)中的 `execution_memory(space, runs)` 实例交给 `create_app`，并绑定宿主的身份解析器后，可从具名 `execution` 规则获取最新确认的工具状态和待满足的约束。示例不需要目录挂载。

```bash
curl --fail http://127.0.0.1:8000/v1/context \
  -H "Authorization: Bearer $MEMORY_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"view":"execution","spaces":["operations"],"request_id":"second","query":"继续导出","data":{"run_id":"monthly-export","step":2},"budget":640}'
```

按响应的 `missing` 检查必带证据。出现 `required: true` 的缺项时，宿主可等待工具回执或重新提交当前序号。正文与待满足条件随工具版本一起为一次请求读取。

在 `POST /v1/context` 加 `"include_trace": true` 可取得 `timings_ms`。它记录宿主策略 `context.view`、目标范围解析 `context.targets` 及规则组装 `context.compose`。触发召回和证据回读时，分别记录 `context.trigger_recall` 与 `context.read_evidence`。后两项计在组装内。未执行的阶段省略。时序里只记录阶段名和毫秒数。

普通召回和由召回触发的上下文规则支持如 `"attributes": {"shift": "night"}` 的字符串属性。启用 `fact.resolve.compose` 后，组装器按该属性检查事实是否适用；授权仍由服务端认证主体和有效读取范围决定。[组装配置和 Python 示例](evolution.md#在召回组装时解析已入选候选的事实冲突)

宿主启用[带范围的失败观察](formation.md#整理技能时读取工具返回)时，从执行器取当前环境的标识，用 `{"attributes":{"execution_environment":"workspace:state-17"}}` 传入召回。历史提醒及依赖它的记忆只在标识精确匹配时进入召回结果。缺少标识时仍能按正常授权审计精确历史版本。

确认宿主已在 `workbench` 上挂载目录后，可以直接读取动态索引页。

```bash
curl --fail http://127.0.0.1:8000/v1/views/workbench/file \
  -H "Authorization: Bearer $ACCOUNTS_MEMORY_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"spaces":["accounts","shared"],"path":"/reports/index.md"}'
```

Python 插件、路由、事件和定时任务的接入参见[读取范围与视图](views.md)、[生命周期](lifecycle.md)及[执行反馈](advanced.md#在宿主确认任务结束后整理经验)。

### 通过 HTTP 在后台生成摘要

服务端使用 `BestMemory.advanced(..., summary=SummaryConfig(...), summary_model=background_model)`，或在本地配置一个 `tree.summary` 绑定。由宿主后台任务调用 `/v1/summaries/compact`。请求在摘要形成完成后返回，普通召回无需等待此任务。摘要插件会复核正文留存、模型使用规则和精确来源版本。

`compact-input.json` 的例子使用两个写入回执中的 `ref`。依赖的原文已有顺序时，按该顺序提交。

```json
{
  "ordered_refs": [
    {"kind": "source", "space_id": "accounts", "connection_id": "inline", "source_id": "meeting-01", "source_version": "1"},
    {"kind": "source", "space_id": "accounts", "connection_id": "inline", "source_id": "meeting-02", "source_version": "1"}
  ],
  "subject": "Monday meeting",
  "limit": 1,
  "budget": 4000
}
```

```bash
curl --fail http://127.0.0.1:8000/v1/summaries/compact \
  -H "Authorization: Bearer $ACCOUNTS_MEMORY_TOKEN" \
  -H 'Content-Type: application/json' \
  --data-binary @compact-input.json
```

保存响应中的 `refs`，再将其作为 `ordered_refs` 交给 `/v1/evidence/batch`。满足预算的原文引用可随摘要一同返回。原来源更正或撤回后，回读仍按当次授权与当前版本状态复核。SDK 直调和分段、扇出、并发及重试配置见[后台摘要](evolution.md#从-advanced-装配后台摘要)。


需要在 `POST /v1/recall` 自动优先使用已发布摘要时，按[有序证据召回插件](retrieval.md#在普通召回中优先读取已形成的摘要)构造同一个 `BestMemory` 实例，再交给 `create_app`。服务侧的提供方按认证上下文、实际可读空间和最新文档代际查找已完成的引用。下面的 `attributes` 只选择业务文档。`include_trace` 用于观察命中或回退。

```json
{
  "query": "回顾这次会议",
  "spaces": ["accounts"],
  "budget": 4000,
  "attributes": {"document_summary": "meeting-2026-12-21"},
  "include_trace": true
}
```

`POST /v1/recall` 可单独传入 `"include_composition": true`，在 `composition_decisions` 读取匿名候选名次、组装原因、预算和最终交付状态。若候选中有仅能用于当前请求的来源，该字段返回 `null`，调用方应跳过明细归档。阶段计数和耗时仍由 `include_trace` 控制。

## 使用 HTTP 通道运行 Omni 原生评估

Omni 对话运行器支持在已选的 SDK 工厂或预设后加 `--candidate-http`。在原生评估器使用的 Python 环境安装 `.[evaluation,server]`。日常也可通过 `scripts/eval.py --remote <评估主机> --tier l2-3 --panels locomo --candidate-factory examples.evaluation_candidate:build --candidate-http` 启动，统一入口的回执会记录并核对实际传输。每份独立历史启动一个随评估关闭的回环 HTTP 实例，使用真实的观察和召回端点。候选的插件、向量模型、授权范围和原生答题评分保持同一协议。按时间和发言人渲染时，服务以 `layout="timestamped_lines"` 计入标签和换行，同一候选不加开关时仍走 SDK 快速路径。回执保存 HTTP 适配器指纹。

本地归档模式从 HTTP 响应保存实际阶段耗时和匿名组装判断。若接口因来源留存策略返回 `null`，回执使用 `retention_blocked`。

按[原生全量复测命令](../../benchmarks/omni-protocol.md#使用-sdk-装配复测官方全量)准备评估机上的资产、模型授权和两组独立输出目录。先在开发面板使用如下通道做一致性筛查。两次使用同一个 `--rotation`，分别写入新回执。模型对同一输入独立作答仍可能给出不同结果，先核对双方交付证据、版本和上下文摘要。

```bash
export PYTHONPATH=src:benchmarks:.
"$V" benchmarks/omni_dialogue.py \
  --kind locomo --dataset "$OMNI/data/locomo/locomo10.json" --omni "$OMNI" \
  --panels "$B/receipts/omni-locomo-panels-v1.json" \
  --split dev --screen l2-3 --rotation http-transport-v1 --concurrency 1 \
  --baseline cachly-public --published-archive "$B/assets/omni-top-contexts/cachly-omnimemeval-locomo-20261030.tar.gz" \
  --candidate configured --candidate-factory examples.evaluation_candidate:build --candidate-http \
  --budget 48000 --limit 160 --embedding-dir "$B/models/multilingual-e5-small" \
  --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 --output "$OUT/locomo-http.json"
```

此评估入口为每份历史注入独立的评估凭据。带有自身 `access` 绑定的真实应用仍可按此指南独立部署，需要自行提供认证后的业务评估通道。

### 14 服务器验证记录

在 `938c276` 的检出使用就绪、鉴权、写入、停止与重新启动命令验证持久化配置。健康检查返回 200，缺少凭据返回 401。重启前的写入回执与重启后召回的精确版本一致。原始证据只包含测试数据，存放在 14 的 `$HOME/best-memory-eval/receipts/http-service-yezGxIIo/cli-restart-cljYIaZb`。

| 原件 | SHA-256 |
| --- | --- |
| `health.json` | `31bf75f4c0a97cc1f7b60df824fa390b3be9ba014f29b63c87c698ba63d9a9fd` |
| `write.json` | `d9be756bf99954966a20b972a0186b630973c8412751df54a9fe4d45a1c25d88` |
| `after-restart.json` | `c54037168b7bed804bba3fefe96015a370ab3474467c3cb8c458baf73c946804` |

14 的服务及 SDK 回归共通过 216 项测试，评估契约通过 42 项，Ruff 通过。真实回环测试通过 `PYTHONPATH=src python -m unittest discover -s tests -p test_server.py` 运行。


在 `938c276` 用相同的 `examples.evaluation_candidate:build` 装配、LoCoMo 原生题单和预算，分别直调 SDK 与通过真实回环 HTTP 运行 3 道开发题。三个请求的引用和版本、投影摘要、条数、阶段计数、字符数和最终上下文摘要逐项相同。候选两轮均答对 2/3。Cachly 发布对照独立重答后分别为 3/3 和 2/3，差异来自同一发布上下文的独立生成与判分。HTTP 回执离线重建了两侧六份实际答题上下文，并核对了六个原生判分。

| 14 原件，位于 `http-service-yezGxIIo` | SHA-256 |
| --- | --- |
| `locomo-sdk.json` | `5efcbce99ce6c091d77f709644ef6215d961569999832bf12bfa5468b58b02b3` |
| `locomo-http.json` | `e4b6996ac7406195afb04a53c06dc2a6976b1aced305cda26a8678dd6cf90dec` |
| `transport-audit.json` | `c7d89eaa1ddfced7b2247df275a30a690a35ef74821aa5823ce7cf14940856cd` |

统一入口在 `ba82d73` 也以 `--candidate-http` 完成了独立轮换 `http-transport-cli-v2` 的 3 道 LoCoMo 开发题。运行汇总正确记录 `loopback-http`，两臂各答对 1/3。复算核对了全部 6 份上下文和 6 个判分。原件位于上述目录的 `locomo-unified-http/`。

| 原件 | SHA-256 |
| --- | --- |
| `summary.json` | `e710432ec85417d1eee34c46563ef79a2c6a12d6f376fc0221e476d6b0ceaf63` |
| `locomo.json` | `d4629a09c56e0b2312ac3dc861509e9323952e084fb9467ade29cfd060d3090d` |
| `native-audit.json` | `1426f532925fc3d336b897372bec7f20c1a8e0b72de5d7ca4fef3a0afa7a358a` |
