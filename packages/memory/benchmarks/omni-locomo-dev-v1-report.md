# OmniMemEval LoCoMo 第一轮远程开发评估

2026-12-11，远程服务器 192.168.110.14（T440-14），Linux、Python 3.12.13。

- best-memory `62ac7a902aab5266f3a92e79fd7ccd914e6c90e5`，OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`。使用官方回答和评分函数。
- 原始官方数据 SHA256 `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`；冻结面板 SHA256 `151cff6c7b9703c4275b2d06ce96baad9d0651a61b9ef6caf5b3fdd248ab3f03`。
- Runner SHA256 `8f7ab4d829d362f0aa727ffa9910fa30f31b28d8e77bb2538cbc5647c05eef2d`，E5 模型清单 SHA256 `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091`。
- 两臂使用 qwen38_27b_junlian_tp4、temperature=0、原生思考回答（8192 输出 token）、关闭思考判分（512 输出 token）、48,000 字符证据预算、limit=160 和相同官方提示。基线采用全文召回，候选加入 E5 向量混合召回。
- 原始回执 `$HOME/best-memory-eval/receipts/omni-locomo-dev-v1.json`，SHA256 `5ec5fd917a957d1f1f78770c64fe9fc131dcfa6f364e9d2c9e73981ca1c08683`。

## 配对结果

已尝试 120 道，共同有效 118 道，无效 2 道。

| 官方题类 | 共同有效 | 全文召回 | 混合召回 | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 118 | 95/118 (80.51%) | 106/118 (89.83%) | 14/3 |
| 1 | 24 | 16/24 | 20/24 | 5/1 |
| 2 | 25 | 20/25 | 22/25 | 2/0 |
| 3 | 10 | 8/10 | 10/10 | 2/0 |
| 4 | 59 | 51/59 | 54/59 | 5/2 |

配对差值 +9.32 个百分点，双侧精确 McNemar p=0.0127。

## 开发集证据分析

用官方来源标注对已结算回执进行离线诊断。证据标签仅供此处分析，不进入运行时召回、形成或回答。

| 指标 | 全文召回 | 混合召回 |
| --- | ---: | ---: |
| 命中至少一条标注证据 | 101/118 | 111/118 |
| 命中全部标注证据 | 85/118 | 94/118 |
| 标注证据条目覆盖 | 128/176 | 145/176 |
| 回答正确且证据完整 | 76 | 86 |
| 回答错误且证据完整 | 9 | 8 |
| 回答错误且证据不完整 | 14 | 4 |

混合召回的十二道错题中有八道已获得全部标注证据。后续考察通用顺序窗口与来源投影能否改善上下文组织，同时继续同模型的真实产品配对。此开发集成绩不能与使用不同生成模型、裁判或评估面板的公开成绩直接等同比较，尚未确认 SOTA。冻结留出对话 conv-30、conv-41 尚未评分。

## 重现

在远程 checkout 切换到上述评估提交，使用 `benchmarks/omni-protocol.md` 第一轮命令及同一冻结面板。分析脚本位于新版分支：

```sh
B="$HOME/best-memory-eval"
python benchmarks/paired_round_report.py "$B/receipts/omni-locomo-dev-v1.json" \
  --baseline lexical --candidate hybrid
python benchmarks/omni_evidence_diagnostics.py \
  --receipt "$B/receipts/omni-locomo-dev-v1.json" \
  --dataset "$B/upstream/OmniMemEval-ff13e4a5/data/locomo/locomo10.json"
```
