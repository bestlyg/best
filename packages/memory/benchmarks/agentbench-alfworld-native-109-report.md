# AgentMemoryBench ALFWorld 原生在线配对评估

2026-12-12 在 192.168.110.14（T440-14）完成。官方 `new_std` 的 109 道任务按种子 `alfworld-online-v1` 固定顺序评估。每题两臂使用独立重置的官方环境、同一工具与评分、qwen38_27b_junlian_tp4、256 token 非思考回答。每道题完成配对后，候选仅将自己的成功轨迹纳入后续召回，字符预算为 24,000，证据上限为 20。

- best-memory `3e0b97a5fd32dbedc9e70dbf6380767b79b8dcaa`，AgentMemoryBench `9dfda8dede15bf16518524e4614ed89344795413`。宿主 Python 3.12.13，原生隔离 worker Python 3.9.25。
- 官方 `new_std.json` SHA256 `679592b9e5c2ff26ebfe5b7556ef1b6c0ba60d1f0b172c7420b11c86d83b9bbf`，资产清单 SHA256 `df9a898d6575ff9a11aeec111664a049841121bdf10ec2da60ad2aa3ff39bcea`，harness SHA256 `3438cc0a3a40b651f8892db612f24140ebebc48b90f842482b66aaf4753f2076`。
- 原始回执 `$HOME/best-memory-eval/receipts/alfworld-native-109.json`，SHA256 `90e866b1fe95ed8201604c94266f3af666e48649284731bbe70fa6b020919b0e`。已逐题核对回执身份、顺序和官方场景数据。

| 官方任务类型 | 共同有效 | 无记忆 | best-memory | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 109 | 70/109（64.22%） | 83/109（76.15%） | 13/0 |
| look_at_obj | 18 | 11/18 | 14/18 | 3/0 |
| pick_and_place | 9 | 8/9 | 8/9 | 0/0 |
| pick_cool_then_place | 29 | 24/29 | 24/29 | 0/0 |
| pick_heat_then_place | 27 | 16/27 | 19/27 | 3/0 |
| pick_two_obj | 21 | 9/21 | 13/21 | 4/0 |
| pick_clean_then_place | 5 | 2/5 | 5/5 | 3/0 |

109 道题两臂均有官方有效判分。配对差值 +11.93 个百分点，双侧精确 McNemar p=0.00024。该轮是按固定顺序更新的在线学习结果。冻结留出需要先完成与 SkillNudge 的 `train_valid` 对照，再恢复两臂训练状态到 `new_std` 的未见场景。 [原生运行与复现命令](README.md#交互任务-alfworld-接入)
