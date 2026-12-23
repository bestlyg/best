# 核心数据结构

以[报表规则示例](./sdk)为例，写入时提交 `Source`，写入后收到 `CommitReceipt`，向用户展示时读取 `Evidence`。如果只需要在下次请求重新引用这条规则，保存精确引用即可，不要保存上次请求的权限快照。

## 空间、权限与引用 {#refs}

下表按构造参数顺序列出字段。Python 用 `snake_case`，TypeScript 用 `camelCase`。`Ref` 可以是 `SourceRef` 或 `MemoryRef`，两者的版本类型不同。

| 类型 | Python 字段 | TypeScript 字段 | 约束 |
| --- | --- | --- | --- |
| `SpaceRef` | `tenant_id, space_id` | `tenantId, spaceId` | 两个非空字符串；不同租户的同名空间互不等价 |
| `ReadScope` | `tenant_id, principal_id, read_spaces` | `tenantId, principalId, readSpaces` | 本次读取主体和可读空间，不能跨租户 |
| `AccessContext` | 另加 `write_spaces` | 另加 `writeSpaces` | 写入与读取分开授予。`narrow` 只返回只读范围 |
| `SourceRef` | `space, connection_id, source_id, source_version` | `space, connectionId, sourceId, sourceVersion` | 版本是提供方定义的非空字符串，如 `v2`，不要按字典序判断新旧 |
| `MemoryRef` | `space, memory_id, version` | `space, memoryId, version` | 引擎内派生记忆的版本是从 1 开始的整数 |

例如 `SourceRef(space, "inline", "rule-7", "v2")` 指一条消息的第二版。即使据此形成了第一版偏好记忆，它的 `MemoryRef` 也有独立的 ID 和版本号。

## 来源与派生记录 {#source}

| `Source` 字段 | 含义 | 写入建议 |
| --- | --- | --- |
| `ref` | 精确来源版本 | 同一来源编辑时只换版本，不换连接或对象 ID |
| `locator` | 来源提供方的定位信息 | 内联消息可用空对象。外部来源按提供方校验规则填写，不放访问凭据 |
| `speaker` | 说话人 | 仅用于描述内容，不能作为授权主体 |
| `occurred_at` / `occurredAt` | 实际发生时间 | 未知可传空值；已知时 Python 用带时区的 `datetime`，Node 用带时区的时间字符串 |
| `recorded_at` / `recordedAt` | 系统登记时间 | 默认使用当前时间，与发生时间可不同 |
| `text` | 原始正文 | 受连接策略限制；不留存正文时要考虑如何回读 |
| `withdrawn` | 撤回标记，默认 `false` | 用新版本标记撤回，而不是把正文改成空字符串 |

派生记录 `MemoryRecord` 用 `layer` 区分层次，用 `title`、`subject`、`speaker` 和 `content` 描述内容。`sources` 是直接来源引用，`parents` 是父记忆引用。发布非撤回记录时保留同空间依据，不能仅传一段无法追溯的摘要。`effective_from` / `effectiveFrom` 与 `effective_until` / `effectiveUntil` 限定业务有效期，起点包含、终点不包含。

`Revision` 把 `record`、期望的记忆版本 `expected_version` / `expectedVersion` 和幂等操作 ID `operation_id` / `operationId` 一起提交。它用于 `publish`，不替代来源写入的[前一版本条件](./parameters#observe)。

## 回执与处理进度 {#receipt}

| 对象 | 字段 | 用途 |
| --- | --- | --- |
| `CommitReceipt` | `ref` | 保存本次提交对应的精确版本，供回读 |
| `CommitReceipt` | `operation_id` / `operationId` | 和目标空间一起传给 `status` |
| `CommitReceipt` | `seq` | 空间内的事件序号，不是来源版本，也不能用于跨空间排序 |
| `OperationProgress` | `receipt`、`consumer_offsets` / `consumerOffsets` | `reached(name)` 判断指定消费者的偏移是否已达到回执序号 |

例如回执序号是 12，某处理器偏移为 11，说明该处理器还没处理到这次写入。即使偏移达到 12，也只能说明处理进度，不能保证一定产生了新事实。

## 证据与引用位置 {#evidence}

| `Evidence` 字段 | 使用方式 |
| --- | --- |
| `ref`、`text` | 本次可交付的版本和文字。后续请求用 `ref` 再次回读 |
| `sources`、`layer` | 追查来源和记忆层，区分原话与归纳内容 |
| `score` | 检索排序依据，不是事实正确的概率 |
| `spans` | 表示交付了哪些片段；空表示全文 |
| `source_selectors` / `sourceSelectors` | 定位直接来源中的原文，不要用摘要的片段坐标去切原始消息 |
| `delivery_group` / `deliveryGroup` | 本次需一并交付的引用及顺序，不能只取组内第一项 |
| `request_only` / `requestOnly` | 为真时仅限本次请求使用，不写入长期缓存、聊天历史或日志 |
| `valid_from` / `validFrom`、`valid_until` / `validUntil` | 证据的业务有效期，不代表当前主体的授权期限 |

调用参数见[写入与查询参数](./parameters)，方法和返回类型见[双语言 API](./api)。
