# SQLite 表结构与正文存储

以 `rule-7` 从 `v1` 改到 `v2` 为例：系统要能找到当前规则，还要知道旧摘要引用的是哪一版。只把一行正文改成新值会丢失这个区别。两端都保留版本，但用于查找当前版本的表结构不同。

## 持久化目录 {#layout}

下表描述只指定本地存储根目录时的内置配置。覆盖存储绑定或自行传入 `files` 后，以实际配置为准。

| 用途 | Python `storage_root` | Node `storageRoot` |
| --- | --- | --- |
| 语义数据、全文检索和消费进度 | `memory.sqlite3` | `memory.node.sqlite3` |
| 派生正文 | `bodies/` | `bodies/` |
| 向量 | 预设绑定 `vectors` 时使用 `vectors.sqlite3` | 同一语义数据库的 `vectors` 表 |

两个 SDK 不共用数据库。可交换的不可变正文也不包含完整的版本关系或权限。跨进程共享一份在线记忆时，优先让应用调用同一个 [HTTP 服务](./http)。

## Python：当前指针与版本分表 {#python}

| 表 | 定位字段与内容 | 排查用途 |
| --- | --- | --- |
| `spaces` | `tenant, space` | 其余关系所属的租户和空间 |
| `source_versions` | 空间、`connection, source, version`；保存定位、说话人、时间、撤回标志和允许留存的正文 | 确认指定来源版本是否登记 |
| `sources` | 空间、连接、来源 → `version` | 找当前版本，不对版本字符串取最大值 |
| `memory_versions` | 空间、`memory, version`；层、主体、有效期、限制、正文或 `file_key, digest` | 定位派生记录和正文引用 |
| `memories` | 空间、记忆 ID → 当前整数版本 | 判断旧修订是否已被替换 |
| `source_evidence` | 记忆版本 → 来源版本，含 `selector, ordinal` | 找直接原文及其顺序 |
| `memory_parents` | 记忆版本 → 父记忆版本，含 `ordinal` | 沿摘要、经历逐层回溯 |
| `memory_claims` | 记忆版本、序号、谓词、值和限定条件 | 查结构化断言，不替代原文验证 |
| `search_fts` | FTS5 文本和引用 | 解释词面命中，不作为授权依据 |
| `changes` | `seq`、事件类型、操作 ID、当前与前一引用、指纹 | 复核幂等操作，按空间重放变更 |
| `processor_offsets` | `tenant, space, consumer` → `seq` | 找处理器或索引已消费的位置 |

假设经历 `E@1` 依据 `rule-7@v1`，摘要 `S@1` 的父记录是 `E@1`。回读 `S@1` 时通过 `memory_parents` 找到 `E@1`，再由 `source_evidence` 找到 `v1`。更正后 `sources` 指向 `v2`，旧关系不会自动改指 `v2`。即使旧正文文件仍存在，它也不能充当新规则的证据。

## Node：统一版本表 {#node}

| 表 | 用途 |
| --- | --- |
| `versions` | `id` 定位精确版本，`data` 保存来源或记录。按 `space, object` 取 `seq` 最大的行判断当前版本，撤回也是新行 |
| `operations` | `(space, op)` 标识操作，保存序号、指纹和回执数据 |
| `offsets` | 每个空间、消费者各自的进度 |
| `lexical` | FTS5 词面检索，关联精确版本 ID |
| `vectors` | 以空间和版本 ID 保存分块向量数据 |

**不要把 `最新序号 − 偏移` 当成通用积压条数。** Python 的 `changes.seq` 在整张表自增，单个空间可能跳号；Node 的消费者按空间校验下一序号。判断某次提交是否处理完，使用 `progress.reached(consumer)`。

## 事务外的资源

数据库事务无法同时回滚模型请求和独立卷写入。写入派生正文时，文件存在不代表语义修订已成功发布。恢复时应一起核对数据库、正文、向量和偏移，不能根据目录中有几个文件推断可用记忆数。不要直接改表推进进度或把目录作为用户视图。

建表语句：[Python 语义存储](https://github.com/bestlyg/best/blob/main/packages/memory/python/src/best_memory/storage/sqlite.py) · [Node 语义存储](https://github.com/bestlyg/best/blob/main/packages/memory/typescript/src/storage.mts) · [增量索引](./indexing) · [备份和恢复](./deployment#backup)
