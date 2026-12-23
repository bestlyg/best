# AgentMemoryBench 官方 LoCoMo 第一轮远程评估

日期 2026-12-11，远程服务器 192.168.110.14。

- best-memory 评估提交 `102c9dd1474bf8917c6998e89f932b3bb979cbbc`
- 官方仓库提交 `9dfda8dede15bf16518524e4614ed89344795413`，直接调用官方 Task/Session 和判分逻辑。
- 开发面板固定 120 题，按会话隔离留出；开发面板 SHA256 `78006ec15674e65341efb9d0f10aa3cae1f81422e9cebec314cfe5d5c3125c39`，留出面板 SHA256 `2baf671289d2c26bc8c30b0b9fc9622038d7300a94be319395763e31ea9bb0b2`。
- 模型为 qwen38_27b_junlian_tp4，temperature=0，作答原生思考与 8192 输出 token 上限，官方裁判同一模型、关闭思考。候选使用 E5 混合召回，内部预算 48,000 字符、limit=160。参考组为官方完整可见历史，不具有同等字符预算限制；原适配器还额外呈现了前 20 条相关摘录，实际序列化开销没有被计入内部预算。
- 原始回执保存在服务器 `$HOME/best-memory-eval/receipts/agentbench-locomo-dev-v1.json`，SHA256 `976a2004962f5804299a79ca6ed86437240aec35fdd57bed6d8801b5b22ce98d`。

## 结果

已尝试 120 道，共同有效 120 道，无效 0 道。

| 官方题类 | 共同有效 | 完整历史 | best-memory | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 120 | 98 / 120 (81.67%) | 94 / 120 (78.33%) | 5 / 9 |
| 1 | 14 | 9 / 14 | 6 / 14 | 0 / 3 |
| 2 | 26 | 24 / 26 | 26 / 26 | 2 / 0 |
| 3 | 6 | 3 / 6 | 3 / 6 | 0 / 0 |
| 4 | 74 | 62 / 74 | 59 / 74 | 3 / 6 |

候选相对完整历史差值 -3.33 pp。双侧精确 McNemar p=0.4240。此轮没有达到公开 SOTA；下一轮将采用通用顺序窗口形成与证据来源投影，同时保证序列化上下文预算，沿用相同开发面板及官方问题、评分和模型配置。最终留出不参与候选选择。

## 重现

从该评估提交运行以下入口。面板文件由服务器保存，模型凭据由终端交互输入。

```sh
B="$HOME/best-memory-eval"
PYTHONPATH=src python benchmarks/official_locomo.py \
  --agentbench "$B/upstream/AgentMemoryBench" \
  --panel "$B/receipts/agentbench-locomo-dev-panel-v1.json" \
  --output "$B/receipts/agentbench-locomo-dev-v1.json" \
  --count 120 --seed best-memory-agentbench-v1 --budget 48000 --limit 160 \
  --embedding-dir "$B/models/multilingual-e5-small" \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" \
  --answer-thinking --answer-max-tokens 8192 --concurrency 1
```

原始回执基于当轮源码执行，留出仍未评分。ALFWorld 等其他官方任务分别评估，不能由本表推断表现。
