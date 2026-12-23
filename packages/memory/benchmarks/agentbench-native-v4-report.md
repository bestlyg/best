# AgentMemoryBench 原生 LoCoMo 交叉编码器开发评估

2026-12-12 在 `192.168.110.14` 完成。开发面板覆盖 8 份官方对话，120 道题保持原评估身份和顺序。两臂使用同一官方可见历史、Task、Session 与裁判，以及 Qwen3.8 27B、temperature=0、8192 token 思考回答和非思考裁判。参考臂使用官方完整可见历史。候选臂使用 E5 混合召回与 BGE 交叉编码器重排，序列化证据预算 48,000 字符，最多 160 条。

| 官方题类 | 共同有效 | 完整历史 | BestMemory | 候选独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 115 | 93/115（80.87%） | 87/115（75.65%） | 3 / 9 |
| 1 | 13 | 9/13 | 5/13 | 0 / 4 |
| 2 | 25 | 22/25 | 23/25 | 2 / 1 |
| 3 | 5 | 3/5 | 4/5 | 1 / 0 |
| 4 | 72 | 59/72 | 55/72 | 0 / 4 |

120 道尝试中有 5 道缺少有效的双臂判分。候选与完整历史的配对差值为 −5.22 个百分点，双侧精确 McNemar `p=0.1460`。该重排配置仍低于完整历史参照，冻结的 2 份独立对话共 120 道留出题保持未评分。

## 复现

用冻结提交 `32f40ecb69d6c5536646b8a2723a52cdbba1f755`。沿用 [原生 LoCoMo 命令](agentbench-native-v1-report.md#重现)，增加 `--memory-profile hybrid-rerank --reranker-dir "$B/models/bge-reranker-base"` 并使用新输出。AgentMemoryBench 固定版本为 `9dfda8dede15bf16518524e4614ed89344795413`，BGE 清单 SHA-256 为 `12bff7ba1a198c7d56291c868298c58bdedaf4b61d002b438845962206ece12d`。

| 14 服务器 `$HOME/best-memory-eval/receipts/` 下的文件 | SHA-256 |
| --- | --- |
| `agentbench-locomo-dev-panel-v1.json` | `78006ec15674e65341efb9d0f10aa3cae1f81422e9cebec314cfe5d5c3125c39` |
| `agentbench-locomo-holdout-panel-v1.json` | `2baf671289d2c26bc8c30b0b9fc9622038d7300a94be319395763e31ea9bb0b2` |
| `agentbench-locomo-rerank-dev-v4.json` | `af8a7acc1892bc5878fe7cff8be25f8c258d2596faba53730d51328f1eb3b069` |
