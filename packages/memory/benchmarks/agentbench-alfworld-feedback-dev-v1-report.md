# AgentMemoryBench ALFWorld 执行反馈开发评估

2026-12-12 在 192.168.110.14 完成。两臂从空记忆开始，在同一题序下执行官方 `train_valid` 的 120 道游戏。任务 Agent 使用 `qwen38_27b_junlian_tp4`、温度 0、关闭思考、动作输出上限 256 token，沿用官方 ALFWorld 工具、任务环境和评分。BestMemory 的 `trajectory-feedback` 按原生反馈整理成功及失败轨迹，参照为原生 SkillNudge。两臂形成模型上限均为 4096 token。BestMemory 召回上限为 24,000 字符和 20 条证据。

| 尝试游戏 | 共同有效 | SkillNudge | BestMemory | BestMemory 独胜 / 独负 |
| ---: | ---: | ---: | ---: | ---: |
| 120 | 120 | 77/120（64.17%） | 93/120（77.50%） | 21 / 5 |

候选配对差值为 +13.33 个百分点，逐题双侧精确 McNemar p=0.0025。两臂沿题序持续更新各自的记忆，这一差值反映本轮开发顺序下的在线形成表现。109 道留出游戏来自 `new_std` 的 4 个未见场景，游戏路径与开发数据无交集，评估使用两臂在本轮结束后的冻结记忆。

在 14 上离线重放全部 120 条形成响应，逐条核验生成请求指纹，恢复了 219 条当前技能。重放中有 118 道题注入了已形成的记忆。

## 复现

BestMemory 冻结提交为 `81ba9a48594907eec84e58914bfcb90cfa91a73a`，AgentMemoryBench 固定版本为 `9dfda8dede15bf16518524e4614ed89344795413`。开发传入 `--split train_valid --seed alfworld-online-v1 --count 120 --baseline skill_nudge --memory-profile trajectory-feedback --formation-max-tokens 4096`。留出切换为 `--split new_std --count 109`，加 `--training-receipt "$B/receipts/alfworld-feedback-dev-v1.json"`，输出为 `alfworld-feedback-holdout-v1.json`。 [原生入口与依赖](README.md)

| 文件或组件 | SHA-256 |
| --- | --- |
| `alfworld-feedback-dev-v1.json` | `c46f081457c929730c472e03fcb2b841fddcdbc761ae95476e4b7ddfcc5cbea5` |
| ALFWorld 资源 manifest | `df9a898d6575ff9a11aeec111664a049841121bdf10ec2da60ad2aa3ff39bcea` |
| 评估入口 | `91b1ea4d2278ed5ebc4c75424514addb94217e7725dd2263bbf69b70d6cfcaa6` |
