# 双语言 API 与调用参数

`app` 是启动后的 `BestMemory` 实例，`engine` 指 `app.engine`。以下引擎调用均需 `await`。Python 在必填参数后使用关键字参数，TypeScript 将可选项放入最后一个对象。实例级预设与持久化目录见[预设选型](./presets)。

> 本页列出面向应用调用的 **应用层与核心引擎 API**；如需查看 **插件策略层** 与 **底层三底座（数据源 / 存储索引 / 外部模型）** 的抽象契约与边界差异，请参阅[四层代码架构与核心 API](./architecture#tiers)。
>
> 左侧导航已按模块分组拆出全部 **55 个公开符号的独立 API 详页**（完整参数表、数据类字段、枚举成员与源码行号），可从 [`BestMemory`](./api/bestmemory)、[`MemoryEngine`](./api/memoryengine)、[`Evidence`](./api/evidence)、[`AccessContext`](./api/accesscontext) 或左侧目录直接查阅。

## 实例生命周期 {#runtime}

| 任务 | Python | TypeScript |
| --- | --- | --- |
| 导入 | `from best_memory import BestMemory` | `import { BestMemory } from "best-memory"` |
| 离线启动 | `async with BestMemory(environ={}) as app:` | `const app = await new BestMemory().start()` |
| 加载配置文件 | `BestMemory(config_file=path)` | `openMemory({ configFile: path })`（来自 `best-memory/config`） |
| 查看生效配置 | `app.describe()` | `app.describe()` |
| 释放资源 | 退出异步上下文 | `finally` 中 `await app.close()` / `await session.close()` |

## 写入、修订与进度 {#write}

| Python | TypeScript | 作用 |
| --- | --- | --- |
| `observe(access, space, events, …)` | `observe(access, space, events, options)` | 提交带版本来源；返回来源回执及本次即时处理追加的派生回执 |
| `publish(access, revision)` | `publish(access, revision)` | 手动提交一条派生记忆修订 |
| `status(access, space, operation_id)` | `status(access, space, operationId)` | 查询 `OperationProgress`，未找到时为空 |
| `run_processor(access, space, name)` | `runProcessor(access, space, name)` | 显式运行已登记的具名处理器 |
| `sync_index(access, space)` | `syncIndex(access, space)` | 同步指定空间的向量检索索引 |

### `observe` 调用参数 {#observe}

`events` 中每个来源的 `ref.space` 必须等于目标 `space`。

| Python | TypeScript | 默认值 | 说明 |
| --- | --- | --- | --- |
| `wait_for` | `waitFor` | `published` | `accepted`（仅提交来源）/ `published`（等待选定处理器）/ `indexed`（再同步向量索引） |
| `processors` | `processors` | 实例 `eager_processors` | 指定本次运行的处理器列表；传 `[]` 跳过即时处理 |
| `expected_previous_versions` | `expectedPreviousVersions` | 无 | Python 映射或 Node `Map`；键为本次提交的**新引用**，值为预期上一版字符串或 `None`/`null`（要求此前不存在） |

> 恢复已撤回来源时必须显式指定撤回版本号；需要运行处理器或同步索引时，目标空间还须具备读权限。完整示例见 [SDK：写入、更正与撤回](./sdk)。

## 召回与精确回读 {#read}

| Python | TypeScript | 返回内容 |
| --- | --- | --- |
| `recall(scope, query, budget, …)` | `recall(scope, query, budget, options)` | 按预算与权限复核后的 `Evidence` 序列 |
| `read_evidence(scope, ref, …)` | `readEvidence(scope, ref, options)` | 单条 `Evidence`，不可交付时返回 `None` / `undefined` |
| `read_evidence_batch(scope, refs, …)` | `readEvidenceBatch(scope, refs, options)` | 批量回读当前有效证据；可能省略失效项，应按 `ref` 对齐 |
| `visible_refs(scope, refs, …)` | `visibleRefs(scope, refs, options)` | 仅返回仍可交付的引用集合 |
| `query_source(scope, query, source, …)` | `querySource(scope, query)` | 查询指定动态来源（Node 的 `query` 为 `SourceQuery` 对象） |

### `recall` 调用参数 {#recall}

必填三项：有效读范围 `scope`、查询串 `query`、交付字符预算 `budget`（正整数，**按字符计，不是 Token 上限**）。

| Python | TypeScript | 默认或限制 | 说明 |
| --- | --- | --- | --- |
| `limit` | `limit` | `40`（正整数） | 限制返回条数，不扩大读权限 |
| `allowed_refs` | `allowedRefs` | 不额外限制 | 精确版本白名单；空集合 / 空数组表示不允许任何引用 |
| `historical` | `historical` | `false` | 请求历史读取；仍需授权，且不恢复已撤回内容 |
| `at` | `at` | 当前时间 | 指定业务有效期校验时点（须带时区） |
| `source_queries` | `sourceQueries` | 无 | 向动态提供方发起请求内查询；不可与 `historical` 或 `at` 组合 |
| `overhead` | `overhead` | 无 | 回调 `(evidence, index) => int`，计入标题/分隔符等额外字符开销 |
| `trace` | `trace` | 无 | 传入跟踪对象查看各阶段计数与耗时（详见[观测与排错](./deployment#trace)） |

### `read_evidence` 精确回读参数

接受 `query`（仅用于使用限制校验，不会改搜相似词）、`allowed_refs` / `allowedRefs`、`historical` 与 `at`。Python 的 `read_evidence_batch` 和 `visible_refs` 仅支持 `query` 和 `allowed_refs`；按历史时点核查请逐条调用单条接口。

查阅完整字段定义见[数据结构与返回值](./structures)，按路径打开目录见[视图层](./views)与 [BestVFS](./vfs)。

源码签名：[Python 引擎](https://github.com/bestlyg/best/blob/main/packages/memory/python/src/best_memory/engine.py) · [TypeScript 引擎](https://github.com/bestlyg/best/blob/main/packages/memory/typescript/src/engine.mts)
