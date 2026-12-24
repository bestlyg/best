# 部署、调度、观测与排错

本页覆盖 BestMemory 在单机/私有化环境中的上线、后台消费、指标观测以及常见「写入后搜不到」问题的排查顺序。

## 1. 私有化部署与备份恢复 {#backup}

| 场景 | 推荐形态 | 必须核对的边界 |
| --- | --- | --- |
| 单应用进程内使用 | SDK + 独立 `storage_root` | 重启回读、目录权限（0700）、单进程独占本地库 |
| 多客户端共享记忆 | 单受控 [HTTP 服务](./http) 管理存储 | TLS、凭据认证、租户隔离、优雅停机顺序 |
| 长历史后台整理 | `WaitFor.ACCEPTED` 写入 + 后台调度 | 定时刷新宿主授权、模型并发上限、积压告警 |
| 交付给代码执行环境 | 按请求打开 [BestVFS 只读视图](./sandbox) | 不挂载数据库或底层正文卷；控制副本与会话时限 |

- **数据出境核查**：仅将 SQLite 放在内网不等于原文留在内网，须逐一核对生成、嵌入、重排服务地址及每条连接的留存/出站策略。
- **一致备份**：停新写入 → 等待后台任务结束并关闭引擎 → 同步备份语义库、`bodies/` 正文目录和向量库。恢复到独立目录后，抽检有效、已更正、已撤回三类引用以及索引偏移再切流量。

### 在线延迟调优 {#performance}

将在线请求（含必须等待的写入、索引和模型调用）与后台形成分开计量，记录冷/热运行的 P50、P95、P99：

- **写入慢**：将非强一致的形成与向量同步移出在线路径（`accepted` + 后台调度）。
- **召回尾延迟高**：用 `RecallTrace(timing=True)` 拆分向量编码、回读、重排与组装耗时，避免只优化单环节。
- **生成首字慢**：控制组装预算与重复片段，注意预留标题与引用开销。

## 2. 后台调度与并发控制 {#scheduling}

`WaitFor.ACCEPTED` 不会自动创建后台任务。可在启动 `BestMemory` 时传入 `schedules` 和异步 `authorize(space)` 授权函数：

| 行为 | Python `IntervalScheduler` | Node `BestMemory.start()` |
| --- | --- | --- |
| 触发方式 | `trigger="interval"`（定时）或 `"on_change"`（变更事件唤醒 + 兜底超时） | `mode="always"` 或 `"on_change"`（定时对比偏移与空间序号） |
| 并发控制 | 按 `(space, consumer)` 异步锁串行；可配 `max_concurrent_runs` | 同计划忙时跳过；消费者按 `(space, consumer)` 链式串行 |
| 授权安全 | 取得并发名额后重新调用 `authorize` | 每次定时回调重新调用 `authorize` |
| 优雅停机 | 默认排空在途任务（可选 `cancel_on_close`） | 清理定时器并等待在途 Promise 结束 |

> 这些锁是**单实例内**约束，不是跨进程分布式租约；多进程共享本地存储前应由单一服务负责后台任务。

## 3. 事件通知、操作进度与召回跟踪 {#trace}

| 手段 | 可靠性 | 适用问题 |
| --- | --- | --- |
| `EventBus` / `onEvent`（进程内通知） | 不持久化、重启不补发 | 统计吞吐指标（`source.observed`、`memory.published` 等），避免在回调里做慢网络调用 |
| `status(access, space, op_id)` | 持久化消费偏移 | 用 `progress.reached("processor:episodes")` 确认某次写入是否已被处理 |
| `RecallTrace`（单次查询跟踪） | 请求级 | Python `RecallTrace(timing=True, composition=True)` 记录 `stages`（`candidates → fused → resolved → eligible → ranked → composed → delivered`）与 `timings_ms`；Node 记录 `channels`、`delivered`、`used` |

## 4. 写入和召回排错 {#troubleshooting}

遇到「写入成功却搜不到」时，先用写入返回的 `receipt` 做**直接回读**（绕过关键词与向量排名）：

```python
progress = await app.engine.status(access, space, receipt.operation_id)
item = await app.engine.read_evidence(access, receipt.ref)
print(progress is not None, item is not None)
```

| 现象 | 优先排查 | 处理方式 |
| --- | --- | --- |
| `status` 报无权 | 只有写权限或用户已退出空间 | 由宿主核对读授权，写权限不隐含读权限 |
| `status` 返回空 | 进程重启丢了内存库，或空间与 `operation_id` 不匹配 | 配置 `storage_root` 并核对目标空间 |
| 有回执但 `read_evidence` 为空 | 来源已被更正/撤回、`allowed_refs` 为空集合、外部提供方版本不匹配 | 检查连接策略与版本，不要回退到旧缓存 |
| 可回读但关键词搜不到 | 连接关闭了 `index_content`、查询无共享词、或字符预算过小 | 先用原文独特词与充足预算测试，再逐项收紧 |
| 搜得到原话但找不到派生记忆 | 写入只等 `accepted`、未配处理器、或说话人/连接不符合画像条件 | 检查 `progress.reached(...)` 与预设的 `eager_processors` |
| 全文命中但向量未命中 | 未绑定嵌入模型，或向量索引偏移尚未追上 | 显式调用 `sync_index` / `syncIndex` 后重试 |
| 能召回正文但模型答错 | 关键否定词/时间被分块裁掉，或新旧规则同时入模 | 区分召回缺失、截断丢失与生成理解问题，再看[评估与基准](./benchmarks) |
