# 写入与查询参数

这里列出最常用的调用选项。Python 在必填参数之后使用关键字参数，TypeScript 把选项放进最后一个对象。实例级的模型、目录和预设见[预设与模型依赖](./presets)。

## 写入 observe {#observe}

两端都按 `observe(access, space, events)` 传入可写上下文、目标空间和来源序列。每个来源的 `ref.space` 必须等于目标空间。引擎逐项提交，发生错误时不要假定整批都没写入。

| Python | TypeScript | 省略时 | 作用 |
| --- | --- | --- | --- |
| `wait_for` | `waitFor` | `published` | 选择返回时已完成的阶段 |
| `processors` | `processors` | 实例配置的即时处理器 | 指定处理器名称列表。传 `[]` 表示此次不选处理器 |
| `expected_previous_versions` | `expectedPreviousVersions` | 不附加前一版条件 | Python 映射或 Node `Map`；键是本次提交的**新引用**，值是期望的上一版字符串或空值 |

| Python 枚举 | Node 字符串 | 等到什么阶段 | 适用情况 |
| --- | --- | --- | --- |
| `WaitFor.ACCEPTED` | `accepted` | 来源提交，不执行本次即时处理 | 另有任务负责运行处理器和同步索引 |
| `WaitFor.PUBLISHED` | `published` | 选定的处理器运行完成 | 写入后要读取已形成的记忆 |
| `WaitFor.INDEXED` | `indexed` | 在发布后继续同步索引 | 写完立即做向量查询，可接受额外等待 |

需要运行处理器时还需目标空间可读。传入前一版为 `None` / `null` 表示要求此前不存在，并非无条件覆盖。恢复已撤回来源时必须明确指定撤回版本。参见[完整更正示例](./sdk)。

## 召回 recall {#recall}

`recall(scope, query, budget)` 的三个必填项依次是有效读范围、查询字符串、交付字符预算。比如最多取 3 条、总计不超过 2,000 字符，且只允许当前规则版本：

```python
items = await app.engine.recall(scope, "财务月", 2000, limit=3, allowed_refs=frozenset([current]))
```

```ts
const items = await app.engine.recall(scope, "财务月", 2000, { limit: 3, allowedRefs: [current] });
```

此处 `scope` 和 `current` 沿用 [SDK 示例](./sdk)撤回前的变量。命中数可能少于 3。若已知唯一引用且只想取正文，直接[精确回读](./api#read)更合适。

| Python | TypeScript | 默认或限制 | 用途 |
| --- | --- | --- | --- |
| `budget` | `budget` | 必填，正整数 | 限制交付字符，不是模型 Token 上限 |
| `limit` | `limit` | `40`，正整数 | 限制返回条数，不改变读权限 |
| `allowed_refs` | `allowedRefs` | 不额外限制 | 精确版本白名单。空集合或空数组表示不允许任何引用 |
| `historical` | `historical` | `false` | 请求历史读取，仍需授权，不恢复撤回内容 |
| `at` | `at` | 当前时间 | 指定校验时点；传带时区的时间 |
| `source_queries` | `sourceQueries` | 无 | 向来源提供方发起请求内查询。使用当前读取，不与历史或指定时点组合 |
| `overhead` | `overhead` | 无自定义开销 | 回调接收证据和位置，返回标题、分隔符等额外字符开销 |
| `trace` | `trace` | 不传 | 传入跟踪对象查看处理过程，两端字段不完全相同 |

## 精确回读 {#read}

`read_evidence` / `readEvidence` 接受读范围和一个 `Ref`，可指定 `query`、白名单、`historical` 和 `at`。`query` 用于适用性校验，不是让引擎改找相似记录。引用失效时返回空结果。

批量回读按返回项的 `ref` 对应原请求，不能把结果按数组位置直接拼回去。Python 的 `read_evidence_batch` 和 `visible_refs` 只接受 `query` 和 `allowed_refs` 两个可选关键字；要按历史时点逐条核查，使用单条接口。
