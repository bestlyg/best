# MemoryAgentBench EventQA 64K 官方配对评估

2026-12-11，远程服务器 192.168.110.14（T440-14），Linux x86_64、Python 3.12.13。

- best-memory `c2782ab8142b491881e7e1885e6ac60fd5052b98`；MemoryAgentBench `538026089d1a8a8eff05121d0db89b388f360eba`。官方 Parquet revision `7ea066982b140a19337e17e60d45d4076e042faf`，数据 SHA256 `56c3cd80fb6731a3e53cd1a6be3148f54df60ff2d290ee50e28f8acebf9655c1`，配置 SHA256 `c622321b2c16eb4a7374db8663f2cdb1db2c6e3a33702e93189d989b00911374`。
- 开发与留出共 240 道冻结题，按完整阅读历史分隔，面板 SHA256 `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610`。本次仅运行开发面板的 120 道题。
- 两臂共用官方 4096 token 分块、RAG 答题模板和 `post_process`，Qwen3.8 27B、temperature=0、非思考、40 token 生成上限、48,000 字符预算、limit=10。参考为 rank-bm25 0.2.2，候选为 E5 加全文融合的 `hybrid`（E5 清单 SHA256 `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091`）。
- 原始回执 `$HOME/best-memory-eval/receipts/memoryagentbench-eventqa-dev-v1.json`，SHA256 `3ff9d815c979f78e34e52415f1b33c7d6779e4c378c59640f3b125e05a055306`。

## 同环境配对

120 道尝试题，120 道共同有效，0 道无效。主指标为官方 `substring_exact_match`。

| 指标 | BM25 | best-memory hybrid |
| --- | ---: | ---: |
| 准确率 | 118/120 (98.33%) | 113/120 (94.17%) |
| EventQA Recall | 118/120 | 113/120 |
| Exact Match | 118/120 | 113/120 |
| 平均实际上下文字符数 | 34,683 | 8,100 |
| 平均入选来源数 | 2 | 10 |

候选独胜 1 道、独负 6 道，差值 -4.17 pp，双侧精确 McNemar p=0.1250。初始混合召回没有达到同环境 BM25 的准确率。分块匹配区间在统一字符上限下只使用约 8,100 字符，原始片段周边证据可能没有被充分保留。

新增向量完整来源召回配置 `project_matches=False`，分块向量用于原始段落级排序，候选回读完整来源并继续经过核心使用限制、版本和预算校验。第二轮通过 `--candidate hybrid-full-source` 独立反复执行两臂；原始分块、模型、答题和评分协议保持一致。最终留出尚未运行，当前未达到可验证的 SOTA。

[评估复现协议](omni-protocol.md)
