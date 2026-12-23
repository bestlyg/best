# AgentMemoryBench ALFWorld 原生 SkillNudge 开发评估

2026-12-12 在 `192.168.110.14` 完成。两臂运行同一官方 ALFWorld Python 3.9 环境、原生 Session 工具和 Qwen3.8 27B。从官方 `train_valid` 以固定题序抽取 120 道游戏，两臂都从空记忆开始，并按已完成轨迹更新记忆。

| 尝试游戏 | 共同有效 | SkillNudge | BestMemory | 候选独赢 / 独输 |
| ---: | ---: | ---: | ---: | ---: |
| 120 | 120 | 87/120（72.50%） | 83/120（69.17%） | 8 / 12 |

候选配对差值为 −3.33 个百分点。独立留出使用官方 `new_std` 的 109 道游戏和 4 个未见场景，评价过程使用两臂各自冻住的训练记忆。训练集与留出的游戏路径和场景均无交集。本轮分数衡量在线形成过程，留出分数单独结算。

## 复现

冻结提交 `8d9ea5ad4fb904535743e94542572397a29b0226`。使用 [ALFWorld 原生入口](README.md)，开发参数为 `--baseline skill_nudge --split train_valid --count 120`。留出参数为 `--baseline skill_nudge --split new_std --count 109 --training-receipt "$B/receipts/alfworld-skillnudge-train-v1.json"`，使用独立输出。两轮沿用相同模型、预算、worker、题序种子和资源清单。

| 文件或执行组件 | SHA-256 |
| --- | --- |
| `alfworld-skillnudge-train-v1.json` | `d21942d901706fdc218814e3e394a23a302a65d8fbbbe487555fed6464a605f4` |
| ALFWorld 资源 manifest | `df9a898d6575ff9a11aeec111664a049841121bdf10ec2da60ad2aa3ff39bcea` |
