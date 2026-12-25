# 核心对象：空间、来源、记忆与证据

BestMemory 围绕一条核心原则设计：**每条用于回答的记忆都必须能追溯到授权范围内的有效来源版本**。理解整套系统只需抓住两组概念——**四个核心数据对象**与**四个运行机制**，它们分别落在[四层代码架构](./architecture#tiers)的不同位置。

用户说「报表按自然月汇总」。聊天记录是**来源（`Source`）**；从多条消息归纳出的规则是**派生记忆（`MemoryRecord`）**；本次回答里能引用的那段文字是**证据（`Evidence`）**；而谁能读到它，由**空间与请求授权（`SpaceRef` / `ReadScope`）**决定。关键词问答可以直接从来源得到证据，不必先生成画像。

## 一图看懂对象关系

| 对象 | 例子 | 职责与变化方式 |
| --- | --- | --- |
| `SpaceRef` / `ReadScope` | 租户 `demo`，空间 `reports` | 宿主认证后授予本次读写范围，不是目录路径 |
| `Source` | 消息 `rule-7`，版本 `v1` | 编辑原消息时保持 ID，提交 `v2`；更正与新增消息语义不同 |
| `MemoryRecord` | 从 `rule-7@v1` 归纳的汇总偏好 | 通过修订发布；旧依据失效后不能继续当作当前结论 |
| `Evidence` | 本次可引用的「按财务月汇总」 | 随请求身份、当前版本、有效期与字符预算动态变化 |

## 空间与请求授权 {#space}

一个报表助手可能同时访问个人草稿和团队规则，但运行周报任务时用户只选了团队规则。**最终可读范围是宿主授权与本次选择的交集**。

| 标识 | 示例 | 边界 |
| --- | --- | --- |
| 租户 | `demo` | 隔开同名空间，同一授权范围不能跨租户 |
| 主体 | `alice` | 本次操作者，由可信宿主认证 |
| 空间 | `reports` | 读写授权与版本归属的单位 |
| 说话人 | `user` | 原话由谁说出，供画像筛选，**不授予权限** |

- 读权限与写权限分开授予。用 `access.narrow([team])` 缩小范围时返回只读 `ReadScope`，空集合表示无可读空间。
- `allowed_refs` / `allowedRefs` 可进一步锁定精确版本；省略与传空集合含义不同。详细权限与并发冲突规则见[版本控制与权限模型](./access)。

## 来源、连接与提供方 {#source}

`Source` 是一次带版本的原始观察。连接名决定提供方与留存策略，来源版本决定究竟引用哪一次观察。

| 字段 | 谁决定 | 建议与注意 |
| --- | --- | --- |
| `ref` | 宿主 / 提供方 | 包含 `space`、`connection_id`、`source_id`、`source_version`；版本为非空字符串，不按字典序比新旧 |
| `locator` | 提供方解释 | 携带会话、序号等定位信息，**不放访问凭据** |
| `speaker` | 业务数据 | 仅描述原话来源，不能替代授权主体 |
| `text` / `withdrawn` | 内容与状态 | 撤回时写新版本并显式标记 `withdrawn=True`，不要把正文改空冒充撤回 |

- **内联来源**：内置 [inline.source](./plugins/inline-source) 读取记录保留的正文；若连接策略禁止留存正文，则无法回读。
- **外部提供方**：实现 `SourceProvider` 并绑定连接；回读必须返回请求的精确版本，若源站已更新不能把新版塞进旧引用。详见[配置文件与留存策略](./configuration)。

## 派生记忆与修订 {#record}

一条 `MemoryRecord` 表达「从哪些同空间依据得出了什么结论」。来源消息和派生记忆各有独立版本；把 `rule-7` 从 `v1` 改到 `v2`，不会自动改写引用 `v1` 的旧结论。

- **直接来源与父记忆**：`sources` 存 `SourceRef`，`parents` 存 `MemoryRef`。非撤回记录至少保留一种同空间依据。
- **修订发布**：通过 `publish(access, Revision(record, expected_version, operation_id))` 提交。首次发布 `version=1`、`expected_version=0`，重试复用 `operation_id`。
- **三种时间不混用**：`occurred_at`（事件发生时间）用于还原顺序，`recorded_at`（系统登记时间）描述入库时间，`effective_from` / `effective_until`（业务有效期，左闭右开）决定派生规则适用区间。

关于 `episode`、`knowledge`、`skill`、`fact` 等记录类型，见[记忆分层](./layers)。

## 证据与精确回读 {#evidence}

`Evidence` 是引擎复核权限、版本和依赖后交给调用方的最终结果。**上一次有权读取，不代表下一次仍有权展示。**

```text
Candidate（引用 + 检索分数 + 命中区间）
  ↓ 检查 ReadScope、allowed_refs、当前版本与依赖链
可用正文（检查有效期、使用限制及模型合规性）
  ↓ 选片、重排、按字符预算组装并再次复核
Evidence（本次可交付正文 + 精确引用 + 出处坐标）
```

- `score` 仅用于排序，不是事实正确的概率。
- `spans` 定位交付正文的片段，`source_selectors` 定位直接来源原文，二者坐标系不可混用。
- `request_only=True` 表示正文仅限本次请求使用，禁止写入长期缓存、日志或二次画像。
- 展示旧回答中的引文前，用 `read_evidence` / `readEvidence` 或 `visible_refs` 重新校验；批量回读按 `ref` 对齐，不按数组下标硬配。

## 区分三个常见概念

- **[记忆层](./layers)**：记录的是什么内容（经历、知识、技能、事实）。
- **[空间](./access)**：谁有权读写这些记录。
- **[视图](./views)**：调用方从哪个虚拟目录路径打开它。

## 四个关键运行机制

除数据对象外，在阅读[架构](./architecture)和[预设](./presets)时还会频繁遇到这四个概念：

| 概念 | 解决什么问题 | 落在哪一层 | 详细文档 |
| --- | --- | --- | --- |
| **留存策略（`SourcePolicy`）** | 控制外部来源能否落库正文、建索引、派生记忆或送入外部模型 | [底层数据源适配器](./architecture#tier-infra) | [配置文件与留存策略](./configuration) |
| **消费偏移（`Offset`）** | 记录每个处理器或向量索引已经处理到空间的哪条变更事件，支持断点续跑与进度查询 | [底层存储](./architecture#tier-infra) / [核心引擎](./architecture#tier-engine) | [部署、调度与观测](./deployment#trace) |
| **插件与端口（`Plugin` / `Port`）** | 把形成、检索、融合、重排、组装解耦为可替换组件；受核心引擎权限与版本约束 | [开放插件策略层](./architecture#tier-plugins) | [插件化与抽象接口](./plugin-system) |
| **预设（`Preset`）** | 把一整套验证过的插件组合与参数打包命名（如 `default`、`qwen38-27b`），开箱即用 | 跨全部架构层装配 | [预设选型与架构](./presets) |

继续阅读：[四层代码架构与每层 API](./architecture#tiers) · [数据结构与返回值](./structures) · [双语言 API 与调用参数](./api)。
