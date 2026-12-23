# AgentMemoryBench 官方 LoCoMo 第二轮远程评估

2026-12-11，远程服务器 192.168.110.14。

- best-memory `0f6c48f207f3f4edf432e8cc8c7731cbc0e20d7d`，官方仓库 `9dfda8dede15bf16518524e4614ed89344795413`。官方 Task、Session、回答和判分入口沿用第一轮。
- 开发面板仍为相同的 120 道题，SHA256 `78006ec15674e65341efb9d0f10aa3cae1f81422e9cebec314cfe5d5c3125c39`。独立留出仍未执行。
- 候选启用 `hybrid-window`，使用 E5 混合召回、确定性窗口形成、来源链展开、投影排序。此次将序列化后的来源时间和说话人等开销纳入 48,000 字符预算，limit=160。参考组仍为官方完整可见历史。
- 两臂使用相同 qwen38_27b_junlian_tp4、temperature=0、原生思考回答（8192 输出 token），官方判分使用同一模型并关闭思考。
- Adapter SHA256 `259b9e580628cd412508224c79190f9838ae584a9568470cbcd960fd85aee5c5`，harness SHA256 `46aa38dd966a464cc88d41cd929c7f50a27ba2539c14eb6fb20d8ec9ded5014b`，engine tree SHA256 `ea8ea45b27b9882c5e94ac94dbebba3a25d21b024a4a11edbc5315b2d21e0593`。
- 原始回执 `$HOME/best-memory-eval/receipts/agentbench-locomo-dev-v2.json`，SHA256 `91f09a5281b8fac03fd4fe63b2b6342bb57a70aa2379d0bfd22d2b8402d1e6db`。

## 结果

120 道尝试题，116 道共同有效，4 道运行或裁判无效。

| 官方题类 | 共同有效 | 完整历史 | 记忆窗口 | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 116 | 94/116 (81.03%) | 89/116 (76.72%) | 5/10 |
| 1 | 14 | 9/14 | 6/14 | 1/4 |
| 2 | 25 | 23/25 | 24/25 | 1/0 |
| 3 | 5 | 4/5 | 3/5 | 0/1 |
| 4 | 72 | 58/72 | 56/72 | 3/5 |

配对差值 -4.31 pp，双侧精确 McNemar p=0.3018。此轮候选仍低于同环境完整历史参照，也没有达到公开 SOTA。第一轮候选为 78.33%，同时使用不同的序列化上下文预算和有效题分母，不能据两轮百分比将差异直接归因于窗口形成。下一轮在修正后的统一预算下重新执行未经窗口形成的 hybrid 路径，并保留原始面板与回答、判分配置。独立留出只在冻结候选后执行。

## 重现

使用同一远程面板和 [第一轮命令](agentbench-native-v1-report.md)，将评估提交改为本报告版本，输出路径改为 `agentbench-locomo-dev-v2.json`，追加 `--memory-profile hybrid-window`。
