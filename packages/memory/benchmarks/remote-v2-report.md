# 远程独立开发面板 v2 基线

2026-12-11，T440-14 远程服务器完成第二独立开发面板的原 E5 分块时间线与完整上下文配对评估。运行源码为 `436ca1b36214993efbecb839958a14ea37ee810b`，Python、ONNX Runtime、模型网关、答题及评分协议与 [远程 v1](remote-v1-report.md) 一致。评测结束后重新核对了环境指纹。

## 结果

| 基准 | 有效配对 | BestMemory | 完整上下文 | 净提升 | 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 119/120 | 67/119（56.30%） | 61/119（51.26%） | +5.04 pp | 13 / 7 |
| LoCoMo | 120/120 | 94/120（78.33%） | 92/120（76.67%） | +1.67 pp | 7 / 5 |

与第一开发面板相比，两个基准中完整上下文和 BestMemory 的绝对准确率均下降，BestMemory 的配对差值仍为正。两个基准都超过 100 道共同有效题。实际原文字符覆盖率为 Persona 88.37%（109 题可映射）、LoCoMo 99.72%（120 题可映射）。仅继续增加召回原文数量无法保证答题准确率提升。

第二开发面板依据预先冻结的公开题目标识生成。Persona 120 题覆盖 107 位此前未使用的 val-only 用户，LoCoMo 的 120 道题与已评估开发题及冻结留出无交集。第二面板不包含最终官方 benchmark 留出，后者尚未评分。

## 复现

在 [远程 v1 命令](remote-v1-report.md#复现) 的其余参数基础上，替换数据、面板和输出参数。

```sh
--persona "$EVAL_ROOT/data/persona-v2" \
--ledger "$EVAL_ROOT/data/official-val-ledger-v2.json" \
--persona-split val --seed best-memory-dev-v2 --count 120 \
--exclude-panel benchmarks/dev-panel-v2-exclusions.json \
--frozen-panel benchmarks/dev-panel-v2.json \
--output "$EVAL_ROOT/receipts/remote-v2-chunked-timeline-native-thinking.json"
```

v2 使用 `--frozen-panel` 及 `--exclude-panel`，无需 v1 的 `--locomo-panel` 参数。完整的输入数据准备方式见 [开发面板说明](README.md#独立第二开发面板)。

| 文件 | SHA-256 |
| --- | --- |
| `benchmarks/dev-panel-v2.json` | `75855425f56d2275ccaa244378ecf8d8a63c6dcc0cc247f3ccc4f01e1810ad8f` |
| `benchmarks/dev-panel-v2-exclusions.json` | `dbff137e82236e4412a8da7d1cd45ca83bc51b304a40cbb2f6d7e248a4f2bb7f` |
| `data/official-val-ledger-v2.json` | `74068572af4a2d9b4bb7459debd9ccb588d68bab103ab2af0f54809aaebb794a` |
| `receipts/remote-environment-v2.json` | `c854269b5cba8e1e8098f86838daaa7c5a4fa7f3b080b7d0a1cea3f3376899b3` |
| `receipts/remote-v2-chunked-timeline-native-thinking.json` | `64ef9e4cef55f6ad4789a03dbfab4badc6bafabb9f40397373b854e85d60e4be` |
| `receipts/remote-v2-chunked-timeline-summary.json` | `e8138d4c5bcd316948803533ff1488e62a59255e00f034d7eaf689cfa1e4e9d8` |
| `receipts/remote-v2-chunked-timeline-coverage.txt` | `db5085845f1a84726820442537a2b2e16f64770b50255a69777a4b6a723a765f` |

截至本次基线完成，远程实际执行了六轮、1440 次问题评估。公开 SOTA 条件尚未达到，后续候选和实际产品对照仍需远程验证。
