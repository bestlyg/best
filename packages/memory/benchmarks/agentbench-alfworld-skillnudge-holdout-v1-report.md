# AgentMemoryBench ALFWorld 场景隔离留出

2026-12-12 在 `192.168.110.14` 完成。两臂在同一个 Python 3.9.25 环境中使用官方 ALFWorld Task、工具和评分。回答模型为 `qwen38_27b_junlian_tp4`，temperature 为 0，生成上限 256 token，关闭思考。BestMemory 使用 `hybrid`，字符预算 24,000，证据数上限 20。参照使用原生 SkillNudge。

| 尝试游戏 | 共同有效 | SkillNudge | BestMemory | 候选独赢 / 独输 |
| ---: | ---: | ---: | ---: | ---: |
| 109 | 109 | 88/109（80.73%） | 83/109（76.15%） | 4 / 9 |

BestMemory 的配对差值为 −4.59 个百分点，双侧精确 McNemar `p=0.2668`。正式开发轮为 BestMemory 83/120、SkillNudge 87/120。两轮都由同一冻结提交运行。 [开发报告](agentbench-alfworld-skillnudge-dev-v1-report.md)

独立留出覆盖 `new_std` 的 109 个游戏和 4 个场景，与官方 `train_valid` 的 3,150 个游戏、108 个场景均无交集。两臂恢复开发结束时的记忆并保持固定。结算时核对了游戏顺序、原生运行日志中的 109 条双臂判分、参照冻结状态以及数据、环境、运行器和适配器指纹。

## 复现

仓库冻结在 `8d9ea5ad4fb904535743e94542572397a29b0226`，官方任务冻结在 `9dfda8dede15bf16518524e4614ed89344795413`。沿用开发轮的环境、种子和预算，指定 `--baseline skill_nudge --split new_std --count 109 --training-receipt "$B/receipts/alfworld-skillnudge-train-v1.json" --output "$B/receipts/alfworld-skillnudge-holdout-v1.json"`。 [原生入口](README.md#交互任务-alfworld-接入)

| 文件或组件 | SHA-256 |
| --- | --- |
| `alfworld-skillnudge-train-v1.json` | `d21942d901706fdc218814e3e394a23a302a65d8fbbbe487555fed6464a605f4` |
| `alfworld-skillnudge-holdout-v1.json` | `d5c272b42cee6a432805d1e046c85b826f69e58591de58c7ee801673d5cbf5ea` |
| `alfworld-skillnudge-holdout-v1.log` | `14a563da36b2fed2cd7dd6be71558ba2e39ca4bbe9d4caf9ed1a1dab9602a962` |
| 官方 `new_std.json` | `679592b9e5c2ff26ebfe5b7556ef1b6c0ba60d1f0b172c7420b11c86d83b9bbf` |
| ALFWorld 资源清单 | `df9a898d6575ff9a11aeec111664a049841121bdf10ec2da60ad2aa3ff39bcea` |
| `official_alfworld.py` | `b9dfa9cf92303d26a4dea36b3e83e9dc5839e1dd0e579668b1d63e11fd07e6b8` |
| `agentmemorybench_adapter.py` | `1febe7064d0b9ffdf26eca06653e37daeb809bbaa7837ea378f5f4bd3b8307c3` |
