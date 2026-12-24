# 证据与精确回读

`Evidence` 表示本次请求可以用的内容。它可以来自原消息，也可以来自派生记忆。引用能保存下来供下次核对，**上一次有权读取，不代表下一次仍有权展示**。

## 一条候选怎样变成证据

```text
Candidate：引用、检索分数、可能的命中区间
  ↓ 检查读范围、引用限制、版本和依赖
可用正文：检查有效期、使用限制及模型使用条件
  ↓ 选择片段、排序、按预算组装，再次复核
Evidence：本次可展示的文字、精确引用和出处
```

`score` 用于排序，不是答案的置信度。`spans` 定位交付正文的片段，`source_selectors` 定位直接来源原文；如果正文是摘要，两个坐标不能混用。存在 `delivery_group` 时不要独立拆取其中一条。`request_only` 为真时，正文仅用于此次请求。

## 搜索和回读分别用在哪

| 需要 | Python | TypeScript |
| --- | --- | --- |
| 按问题找依据 | `recall` | `recall` |
| 打开原回答中的某一条引文 | `read_evidence` | `readEvidence` |
| 再次检查多条引文 | `read_evidence_batch` | `readEvidenceBatch` |
| 不需要正文，只检查可见性 | `visible_refs` | `visibleRefs` |

例如旧回答引用 `rule-7@v1`，来源已被更正为 `v2`。当前回读旧版为空时，应当提示该依据已变化，再检索并引用新版。不能用新文字替换旧引文，同时保留旧引用。批量回读可能省略失效项，应按 `ref` 匹配，不要按返回顺序硬配。

查阅[字段定义](./structures#evidence)、[历史与白名单参数](./parameters#read)和[上下文注入](./context)。
