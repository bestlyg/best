# 双端验证范围

开发中的 Python 与 Node 引擎分别运行。两端可以交换经过校验的不可变正文，语义数据库采用独立的表结构。不要将两端指向同一个数据库文件。

## 按能力验收

| 能力 | 本地已验证 | 仍需核对 |
| --- | --- | --- |
| 内置插件注册表 | [TypeScript 插件与双端覆盖](./typescript-registry)按当前注册表列出两端插件、端口和测试 | 持续随新增研究插件同步跨语言对照 |
| 观察、发布、读取 | 双端覆盖幂等、版本冲突、空授权、来源撤回与证据链失效 | 历史查询、长依赖链和并发交错的完整用例 |
| BestVFS | 两端用同一份样本验证条件创建、正文校验、目录索引与撤回后的可见性 | 不同远端卷的条件写入保证、已复制快照的保留策略 |
| 检索 | BM25、四种融合、四种分块以及 Unified v2 核心链（`long_source` + `cross_encoder` + `linked`、`source_projection`、`session_cohesion`、`retained_neighbor`、`session`、`action.example`）均已通过 `test_memory_parity.py` 跨语言对照 | 真实大模型与重排服务的长会话端到端质量对照 |
| 形成和更新 | 两端均实现经历、画像、事实提取/更正/有效期消解、语义场景、树形摘要、执行经验与层契约校验（`layerContracts`） | 复杂多轮批量模型提示词的线上质量对照 |
| 事实路径读取 | Python 的 `FactReader.paths` 与 TypeScript 的 `factPaths` 支持同一空间内的正向和反向关系。TypeScript 可传入事实解析器，并按完整路径数量及访问次数限制遍历 | 自然语言路径规划、整条证据交付及其原生评分分别验证 |
| 上下文与视图 | 作用域规则、SQL/本地目录提供方、递归合并、Markdown/摘要索引与精确版本过滤 | 自定义目录提供方的高并发性能压测 |
| 运行时与 DSH 接入 | SQLite、向量库、OpenAI 兼容模型/向量/重排客户端、预设、[共享 TOML](./configuration)、[DSH 侧边配置插件](./dsh) | 长时间后台调度的故障恢复压测 |
| 服务与评测 | 两端均有原生 HTTP 服务。基础鉴权、观察、精确读取、召回和撤回已对照请求与响应 | 双端线上基准质量评估 |

## 怎样验证

`cross_encoder.passages` 的最短片段门槛和前后扩展距离在两端均按 Unicode 码点计算。扩展限定在本次召回已提供的同一原文区间内。跨语言用例用汉字和补充平面字符覆盖门槛前后，直接对比两端交付的原文。TypeScript 召回回归同时核对 UTF-16 与码点引用。

`long_source.passages` 的可用区间和原始来源长度同样按码点计算。TypeScript 的 `PassageChunk.sourceChars` 和传给 `passagesFromEvidence` 的原始长度使用码点，片段的 `startChar` 与 `endChar` 使用 UTF-16 坐标。SDK 回归同时覆盖完整来源和已摘录来源的长文门槛。

内置内存和 SQLite 向量索引在授权空间没有索引分块时跳过查询向量编码。TypeScript 回归覆盖默认召回、配置召回、历史读取和评估桥接。增加可见索引后，查询使用原嵌入模型，服务错误沿用原错误回执。

从仓库根目录运行以下命令。共享用例覆盖同一条来源在观察、记忆发布、文件读取和撤回前后的行为。单端用例侧重故障处理、授权和并发。

```sh
pnpm run test:memory
pnpm run test:memory:integration
pnpm run examples:memory
```

跨包测试通过真实的 Sandbox 会话读取同一棵文件树，验证权限、写入拒绝和撤回后的再次列举。该测试只使用会话文件 API。

测试使用本地样例和可控的模型替身。它们能验证数据流与边界，对真实模型的召回、排序、事实准确率和任务完成质量需要独立评估。发布前应逐项对照 Python 回归场景，保留运行结果和不一致清单。
