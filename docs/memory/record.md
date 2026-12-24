# 派生记忆与修订

一条 `MemoryRecord` 表达「从哪些依据得出了什么结论」。来源消息与结论各自有版本。用户把 `rule-7` 从 `v1` 改到 `v2`，不会把所有引用 `v1` 的结论自动改写成正确的新结论。

## 什么时候需要派生

| 要回答的问题 | 优先使用 | 理由 |
| --- | --- | --- |
| 用户上次原话是什么？ | [Source](./source) | 可以直接引用，避免改写 |
| 哪次会议确认了口径？ | `episode` | 把一次经历与原话关联 |
| 当前适用什么规则？ | `knowledge` 或含条件的 `fact` | 明确主体、适用范围与生效时间 |
| 下次导出应做什么？ | `skill` | 必须有支持这个步骤的依据，不能把计划当成功经验 |

## 发布一条有依据的记录

以下片段接在[来源示例](./source)之后，假设 `app` 已启动，`grant` 可以读写 `space`。宿主已经确认这条消息表达的是项目规则；示例手动发布，不需要模型。

```python
from best_memory import Layer, MemoryRecord, MemoryRef, Revision

await app.engine.observe(grant, space, [message], processors=[])
record = MemoryRecord(
    ref=MemoryRef(space, "monthly-policy", 1),
    layer=Layer.KNOWLEDGE,
    title="报表周期", subject="reports", speaker="user", occurred_at=None,
    content="报表按财务月汇总。", sources=(message.ref,),
)
receipt = await app.engine.publish(
    grant, Revision(record, expected_version=0, operation_id="monthly-policy-create-1")
)
```

第一版的 `version` 是 1，`expected_version` 是 0。后续编辑保持 `memory_id`，按当前版本提交下一版。重试同一操作复用 `operation_id`；新的修订使用新操作 ID。

## 直接来源和父记忆

`sources` 放 `SourceRef`，`parents` 放 `MemoryRef`。非撤回记录至少需要一种同空间依据。若摘要根据经历整理，保存经历的精确父版本；若直接从用户原话提取，保留来源版本，必要时加原文定位。不要只把引用写成一段不可解析的文本。

`layer` 是内容类型，不是存储位置。不同记录能否建立父子关系可由 [types.policy](./plugins/types-policy) 进一步限制。查看[记忆分层与撤回](./layers)或[形成处理器](./formation)。
