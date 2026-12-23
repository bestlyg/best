# ALFWorld 分层整理开发评估

2026-12-12 在 192.168.110.14 完成。BestMemory 的 Curator 为同类型支持记录和可修订目标分别预留相关候选。使用与[早期执行反馈轮次](agentbench-alfworld-feedback-dev-v1-report.md)一致的原生任务、题序、SkillNudge 参照、模型、执行环境和预算。两轮协议字段中仅引擎源码指纹不同。

| 开发轮次 | 共同有效游戏 | SkillNudge | BestMemory | 候选独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| 早期执行反馈 | 120 | 77 | 93 | 21 / 5 |
| 分层整理 | 120 | 83 | 82 | 4 / 5 |

本轮候选 68.33%，参照 69.17%，差值 −0.83 个百分点，双侧精确 McNemar p=1。BestMemory 每题耗时中位数 16.91 秒，SkillNudge 18.95 秒。已核验全部 120 条日志、双臂结果与冻结顺序。两轮的 SkillNudge 有 14 题结果发生变化，BestMemory 有 17 题结果发生变化。在线轨迹彼此影响，跨轮的 11 题差距无法直接归因于候选分层。

## 形成诊断

| 开发轮次 | 形成响应 | 空提案响应 | 总提案 | 修订提案 | 最终技能记录 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 早期执行反馈 | 120 | 4 | 221 | 2 | 219 |
| 分层整理 | 120 | 62 | 65 | 57 | 8 |

在冻结代码上禁用外部生成，顺序重放 120 条形成响应，逐条核对请求指纹，恢复 120 条经历和 8 条当前技能，其中 6 条已被修订。该观察提出一个可检验的问题，开放旧目标是否造成过度合并。技能条数本身不能证明质量，暂不根据新轮次启用留出复验。

## 复现与后续对照

- 冻结提交 `286977c26b27d72c062551223c87536428793f69`，按 [ALFWorld 原生运行说明](README.md) 使用 `--split train_valid --seed alfworld-online-v1 --count 120 --baseline skill_nudge --memory-profile trajectory-feedback --formation-max-tokens 4096`。模型 qwen38_27b_junlian_tp4，动作温度 0，关闭思考，输出上限 256 token。记忆上限 24000 字符、20 条。
- 回执 `alfworld-feedback-layered-dev-v1.json` SHA-256 `d46f22fc83c60507a4d43ed030d2aac0f8be6209324fe5731a888b898e23d564`，日志 `alfworld-feedback-layered-dev-v1.log` SHA-256 `d8783dfdab798c11eead1dfec3e057ea83875f35566191307ca72e175f00e74d`。
- 后续固定提交 `9f77bf7511e5e02db8d1b42f2849de28f5e7aa76`。在同一开发顺序上分别传入 `--allow-revisions` 与 `--no-allow-revisions`，对应独立回执 `alfworld-feedback-revisable-dev-v2.json` 与 `alfworld-feedback-independent-dev-v2.json`。每轮均以原生 SkillNudge 为参照。关闭修订后同类型支持记录可使用原先给修订候选的名额，因此对比的是完整形成策略。两组使用相同的形成模型、生成契约和官方提示。[关闭修订的 v2 开发轮](agentbench-alfworld-independent-dev-v2-report.md) 已完成 120 局。允许修订的 v2 仅完成 71 局，无法据此比较两种策略。
