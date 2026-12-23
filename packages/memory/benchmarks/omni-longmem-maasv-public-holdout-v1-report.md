# LongMemEval-S 与 Maasv 的同题对照

2026-12-12 在 14 服务器完成 v1 面板剩余的 120 道题。两边均取得有效判分的 118 道题中，BestMemory 答对 107 道，Maasv 公开上下文回放答对 109 道。BestMemory 独胜 2 题、独负 4 题，差值为 −1.69 个百分点，双侧精确 McNemar p=0.6875。BestMemory 有 1 次 ValueError，Maasv 回放有 1 次 APITimeoutError。旧回执无法定位具体失败阶段。

| 题类 | 共同有效 | Maasv 回放 | BestMemory |
| --- | ---: | ---: | ---: |
| knowledge-update | 15 | 15 | 15 |
| multi-session | 25 | 23 | 23 |
| single-session-assistant | 14 | 14 | 11 |
| single-session-preference | 7 | 6 | 6 |
| single-session-user | 20 | 20 | 20 |
| temporal-reasoning | 37 | 31 | 32 |

## 隔离与顺序限制

本轮和[开发轮](omni-longmem-maasv-public-dev-v1-report.md)问题标识没有重合。按非空消息的角色与正文重新计算会话指纹，120 道题中只有 75 道通过双向证据隔离检查。另有 23 道的历史包含开发题的标注证据会话，15 道的标注证据会话曾在开发历史中出现，7 道两个方向均重合。复核旧执行规则和实际回执，BestMemory 在 120 题中全部先执行。

因此只报告原始配对，不以该轮证明独立泛化能力，也不从中挑选子集重新评比。[v3 重新冻结的面板](omni-protocol.md#冻结与比较)排除了此前 244 道题和双向证据交叉，按历史均衡安排执行顺序，仍允许共享普通背景。

## 可复核范围

沿用开发轮的 OmniMemEval 原生回答与评分、qwen38_27b_junlian_tp4、60,000 字符预算和 160 条证据上限。答题开启思考，上限 8192 token，裁判关闭思考，上限 512 token。调用 `omni_dialogue.py --kind longmemeval-s --split holdout --count 120 --baseline maasv-public --candidate hybrid --budget 60000 --limit 160`，其余模型、归档和数据路径沿用开发轮。

核对了 [Maasv 发布归档](https://github.com/maasv-ai/omnimemeval-results/releases/tag/lme-20261101-r2) 500 道原始记录的身份、问题、类别和日期。119 份成功回放的上下文指纹及长度与归档一致。共同有效题的上下文长度中位数为 Maasv 15,242.5 字符、BestMemory 59,973.5 字符。BestMemory 召回耗时中位数为 225.47 毫秒。回放不包含 Maasv 线上检索，也没有 BestMemory 当时的正文指纹。未重新调用裁判。

| 项目 | 标识 |
| --- | --- |
| 运行提交 | `cdc1cc2d25ffeef53f99612ec65679441ed1b157` |
| OmniMemEval | `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e` |
| omni-longmemeval-s-panels-v1.json | `310c09a37ac6d6fbd53030484ed95e1152d88eb04dc6d4493ff33c7e0848abce` |
| omni-longmem-maasv-public-holdout-v1.json | `49c56f5277183e1d656c2f81a84ccdca9343c0398f34d127793e9e1c40017481` |
| maasv-omnimemeval-lme-20261101-r2.tar.gz | `a8de7cd36dba930f2dc6518ab0dc7d17f6d1ca569b497c55eba5a1fab030417e` |
