# AgentMemoryBench Shell OS Interaction 原生开发配对

2026-12-12 在 `192.168.110.14` 完成。两臂共用官方 Shell 任务、交互工具和判分，任务模型为 `qwen38_27b_junlian_tp4`。回答启用思考，最多生成 8,192 token，形成模型上限为 4,096 token。BestMemory 用 `trajectory-feedback` 从成功和失败轨迹形成技能，参照为官方 SkillNudge。每道题的每臂都在独占离线容器中执行。

| 尝试 | 共同有效 | SkillNudge | BestMemory | 候选独赢 / 独输 |
| ---: | ---: | ---: | ---: | ---: |
| 150 | 150 | 131/150（87.33%） | 135/150（90.00%） | 5 / 1 |

候选的配对差值为 +2.67 个百分点，双侧精确 McNemar `p=0.2188`。核验了 150 道题的冻结顺序及每道题的双臂运行日志。BestMemory 的 150 条形成请求及其原始响应已按题序离线重放。独立留出使用官方标准集中的 143 道常规 Shell 任务，恢复两臂各自的冻结记忆。 [原生 Shell 评估协议](omni-protocol.md#agentmemorybench-shell-os-interaction-面板)

## 复现

BestMemory 冻结提交为 `c7d67320c8544ee06e430a3c837dcb6a3ce57e0d`，官方任务冻结提交为 `9dfda8dede15bf16518524e4614ed89344795413`。开发使用 `--split dev`，留出使用 `--split holdout --training-receipt "$B/receipts/agentbench-os-dev-v1.json"` 和独立回执。三份实际 Docker 镜像内容 ID、原生环境依赖和适配器指纹均在回执 `protocol` 中。

| 回执或复现资产 | SHA-256 |
| --- | --- |
| `agentbench-os-panels-v1.json` | `db87e2a244742d1286334c921f34b79ee9dfb722d29f5aeebebdb476ae148d0e` |
| `agentbench-os-dev-v1.json` | `0859bddc8570d7b980af37c8fdb95bb72d317ce509d42924f0890598291dd175` |
| `agentbench-os-dev-v1.log` | `c69fdec0ee136bcc134e087d991a462f0f2c8d1e99ac9e199201ae10886ef079` |
| `official_os_interaction.py` | `9407b69514863ca1e2ff6ed1cb81d691ca31772565c34a0fd5c9e773bd7dfed9` |
