# OmniMemEval LoCoMo 与 EverOS 原生产品配对评估

2026-12-11，远程服务器 192.168.110.14（T440-14），Linux、Python 3.12.13。

- best-memory `e786eccd5ed55266b799e963e9206a1d873fe665`；OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`。数据 SHA256 `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`，冻结面板 SHA256 `151cff6c7b9703c4275b2d06ce96baad9d0651a61b9ef6caf5b3fdd248ab3f03`。
- EverOS 原生服务 `1406d94c90975cc8b97dc32695f68ac1f76ad68e`，agentic 检索 limit=20，嵌入模型和重排模型清单 SHA256 分别为 `27055bdaa2ce4737414746c09c17df7cd3a228692be8f6f5e346e1ed05fb68f7` 与 `12bff7ba1a198c7d56291c868298c58bdedaf4b61d002b438845962206ece12d`。
- best-memory 使用 hybrid，E5 清单 SHA256 `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091`。两臂重新写入同一原始历史，共用官方回答和判分函数、qwen38_27b_junlian_tp4，8192 token 原生思考回答、512 token 非思考判分、48,000 字符预算和 concurrency=1。
- 原始回执 `$HOME/best-memory-eval/receipts/omni-locomo-everos-dev-v1.json`，SHA256 `be4289f015006ffaf498178d920e6b01dfcfb98b0397bf5f5b96a4c941b83a78`。

## 同环境配对

120 道尝试题中，118 道共同有效，2 道无效。

| 官方题类 | 共同有效 | EverOS | best-memory | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 118 | 99/118 (83.90%) | 101/118 (85.59%) | 13/11 |
| 1 | 25 | 22/25 | 20/25 | 1/3 |
| 2 | 24 | 20/24 | 21/24 | 4/3 |
| 3 | 10 | 9/10 | 8/10 | 0/1 |
| 4 | 59 | 48/59 | 52/59 | 8/4 |

配对差值 +1.69 pp，双侧精确 McNemar p=0.8388。best-memory 本轮准确率略高，但差异不足以证明稳定优势。仍需冻结候选、执行独立留出及追加高分公开方法的同环境复验。

按 [评估协议](omni-protocol.md) 使用 `--baseline everos --candidate hybrid --everos-method agentic --everos-limit 20 --concurrency 1` 及原生服务参数可复现本轮。两臂采用各自原生检索组织，EverOS 未返回可直接对应原始消息的标识，因此未计算其标注证据覆盖率。
