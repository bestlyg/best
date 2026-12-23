# MemoryArena 组团旅行原生开发配对

2026-12-12 在 `192.168.110.14` 合并四个已完成分片。原生合并器重新读取提交，逐人核对双方完全通过判分，并调用官方评价重算 PS、SPS 和 SR。20 个冻结旅行组、145 位旅行者均有双臂结果。

| 原生指标 | 官方长上下文 | BestMemory |
| --- | ---: | ---: |
| PS，个人完全通过 | 40/145（27.59%） | 43/145（29.66%） |
| SPS，部分通过 | 92.40% | 90.39% |
| SR，完整旅行组通过 | 0/20（0.00%） | 0/20（0.00%） |

在逐人完全通过判分上，BestMemory 独赢 32 位、独输 29 位。人物共享组内历史和安排，组内结果相关。[历史留出](native-holdout-20261212.md#memoryarena)包含另外 21 个任务组、142 位旅行者，沿用相同冻结候选、模型与工具。两个划分共享 6 份起始行程。按本批 18 份起始行程成组抽样，逐人通过率差的描述性 95% 区间为 [−19.18, +23.72] 个百分点。

## 复现

双臂共用官方 `run_travel.py`、原生规划 Agent、完整旅行组顺序、航班等工具数据以及 Qwen3.8 27B。模型温度为 0，每人最多 30 步，关闭 step-level memory。长上下文和候选的记忆上下文均使用 120,000 token 预算。候选使用 `--memory-profile hybrid-full-source --budget 2000000 --memory-token-budget 120000 --limit 160`，在检索后回读完整来源。

运行提交 `ee0dc3366ed3ce2d162818d203464cca3fa630fa`，合并器提交 `c946c8f8459a63ac58c2aec2d92b2e7ce178aced`。从 [原生旅行协议](omni-protocol.md#memoryarena-旅行规划原生配对) 运行四个 `--split dev --shard-count 4 --shard-index N` 分片，再用 `merge_memoryarena_shards.py --task travel` 重算。留出使用 `--split holdout` 与独立回执路径。论文的发布分数使用其他模型，保留为单独的公开参照。

| 14 服务器回执目录下的文件 | SHA-256 |
| --- | --- |
| `memoryarena-travel-panels-v1.json` | `638e9f1f67570619b4ede62efe8609d0734dadcecfdc28eedeeaaee63c4acf9f` |
| `memoryarena-travel-full-source-dev-shard0.json` | `64e300a88484adf206f155149f339bf7d88affd3629daf1cfccba09196ad8522` |
| `memoryarena-travel-full-source-dev-shard1.json` | `98392c8ede8831ea91bf653656af919c7ae40fcf63ca2e3f06fdaec61e5da34b` |
| `memoryarena-travel-full-source-dev-shard2.json` | `a7cb5a8ecaa1f938d89e40afccb721481c8237cee98fc2efff5f84dc44ecd0b9` |
| `memoryarena-travel-full-source-dev-shard3.json` | `1f1633255de9569a18f28b738b72809d1656e5acffdfaa92f1d46ac328cae2a8` |
| `memoryarena-travel-full-source-dev-v1.json` | `6e53cbccbc04e4cff2764a556bf99f935e3a5f3f8e40d0417cff5347887270a7` |
