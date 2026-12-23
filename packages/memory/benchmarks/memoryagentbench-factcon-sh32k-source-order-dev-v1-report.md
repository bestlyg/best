# MemoryAgentBench FactConsolidation 单跳 32K 证据顺序对照

2026-12-12 在 `192.168.110.14` 完成，覆盖官方单跳 32K 的一份原始历史和全部 100 道开发题。两臂每题共用一次 `hybrid-full-source` 召回，按相关度在 48,000 字符预算及 10 个来源内选取分块。两臂分别按召回排名和原始分块序号呈现。同用 Qwen3.8 27B、temperature=0、关闭思考、官方 4096 token 分块、10 token 生成上限、官方答题模板和 `substring_exact_match` 判分。

| 范围 | 共同有效 | 召回顺序 | 原文顺序 | 原文顺序独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 100 | 67/100 | 66/100 | 4 / 5 |
| 实际改变顺序 | 55 | 36/55 | 35/55 | 4 / 5 |
| 两臂顺序相同 | 45 | 31/45 | 31/45 | 0 / 0 |

全部配对的来源集合与上下文字符数在两臂间相同。原文顺序的逐题配对差值为 −1 个百分点，双侧精确 McNemar `p=1.0000`。100 道题共享同一历史，结果适用范围限于该上下文。本轮没有观察到准确率收益，预留的多跳 64K 独立历史保持未评分。

## 复现

冻结提交 `87202b11e1f913c8e8093bf5deb4a08720c29570`，runner SHA-256 `850cb83d4f88b9910036d38ea4a8fe1aab149e0f91eb658b55c0d30571e98d62`。使用 [评估协议](omni-protocol.md#memoryagentbench-官方-eventqa-对照) 的官方运行环境、`Conflict_Resolution-00000-of-00001.parquet` 和上游 `configs/data_conf/Conflict_Resolution/Factconsolidation_sh_32k.yaml`，传入 `--official-full --split dev --candidate hybrid-full-source --compare-source-order`。

| 14 服务器 `$HOME/best-memory-eval/receipts/` 下的文件 | SHA-256 |
| --- | --- |
| `memoryagentbench-factcon-sh32k-source-order-panel-v1.json` | `88ad45225ab320f48c3b890f5d567be693fa5ad51ea9711a2ad0432b10943dc0` |
| `memoryagentbench-factcon-sh32k-source-order-dev-v1.json` | `754de78b37cc83dbd58d2dd3e52c4308b95315a41e03d635be3dd7ce09c416e7` |
