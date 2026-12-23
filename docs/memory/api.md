# Python 与 TypeScript API

这里按任务列出两端常用的公开调用。`app` 是启动后的 `BestMemory` 实例，`engine` 指 `app.engine`。表中的引擎调用都需要 `await`。参数名和选项以各端为准，不将 Python 关键字直接传给 Node。

## 实例与资源 {#runtime}

| 任务 | Python | TypeScript |
| --- | --- | --- |
| 导入 | `from best_memory import BestMemory` | `import { BestMemory } from "best-memory"` |
| 离线启动 | `async with BestMemory(environ={}) as app:` | `const app = await new BestMemory().start()` |
| 使用部署配置 | `BestMemory(config_file=path)` | 从 `best-memory/config` 导入 `openMemory`，使用 `await openMemory({ configFile: path })` 返回的 `session.app` |
| 查看生效配置 | `app.describe()` | `app.describe()` |
| 释放资源 | 退出异步上下文 | `finally` 中 `await app.close()`；用 `openMemory` 创建的会话调用 `await session.close()` |

## 观察、修订与进度 {#write}

| Python | TypeScript | 结果或用途 |
| --- | --- | --- |
| `observe(access, space, events, …)` | `observe(access, space, events, options)` | 来源回执及本次即时处理追加的派生回执，按 `ref` 区分，见[调用链](./call-paths#write) |
| `publish(access, revision)` | `publish(access, revision)` | 提交一条派生记忆修订，返回提交回执 |
| `status(access, space, operation_id)` | `status(access, space, operationId)` | 查询 `OperationProgress`，未找到操作时为空 |
| `run_processor(access, space, name)` | `runProcessor(access, space, name)` | 运行已登记的具名处理器 |
| `sync_index(access, space)` | `syncIndex(access, space)` | 等待指定空间的检索索引同步 |

示例：[更正与撤回](./sdk) · [等待阶段与版本条件](./parameters#observe) · [回执字段](./structures#receipt)

## 召回与精确回读 {#read}

| Python | TypeScript | 返回内容 |
| --- | --- | --- |
| `recall(scope, query, budget, …)` | `recall(scope, query, budget, options)` | 按[预算和数量](./parameters#recall)筛选的证据序列 |
| `read_evidence(scope, ref)` | `readEvidence(scope, ref)` | 单条 `Evidence`；不可交付时为 `None` / `undefined` |
| `read_evidence_batch(scope, refs)` | `readEvidenceBatch(scope, refs)` | 可交付的证据序列，可能缺项 |
| `visible_refs(scope, refs)` | `visibleRefs(scope, refs)` | 只返回可交付引用；Python 为冻结集合，Node 为数组 |
| `query_source(scope, query, source)` | `querySource(scope, query)` | 查询指定来源。Node 的 `query` 是 `SourceQuery` 对象，不是单独的搜索字符串 |

`ref` 的具体结构见[空间与引用](./structures#refs)。需要按路径读取时，在实例上调用 `app.open_view(name, access, None)` / `app.openView(name, access)`，再将结果交给 [BestVFS](./vfs)。

## 查完整实现

查看 [Python 引擎](https://github.com/bestlyg/best/blob/main/packages/memory/python/src/best_memory/engine.py)和 [TypeScript 引擎](https://github.com/bestlyg/best/blob/main/packages/memory/typescript/src/engine.mts)的签名与可选参数。两端各自执行，哪些行为已经逐项对照见[双端验证范围](./parity)。
