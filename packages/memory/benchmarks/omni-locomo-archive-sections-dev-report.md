# LoCoMo 会话归档章节交付

2026 年 12 月 16 日，在 14 服务器从产品开发回执的固定顺序取前五份不同的完整对话历史，每份取第一道已登记的问题。归档保留所有消息、时间和角色，使用带会话日期的章节标题，相邻完整会话装入最多 16,000 字符的归档块。两侧读取相同归档，使用同一 E5、BM25、RRF、48,000 字符及 160 条交付上限。唯一变化是在预算分配前是否提供相关章节。题型、参考答案和标注位置不参与检索。

## 离线交付

| 装配 | 完整交付的标注消息 | 标注全部交付的请求 | 上下文中位数（字符） |
| --- | ---: | ---: | ---: |
| 归档全文 | 5/7 | 4/5 | 42,970 |
| 每来源提供一节 | 6/7 | 4/5 | 34,185 |
| 每来源提供两节 | 6/7 | 4/5 | 47,010 |

首轮离线索引和两侧交付用时 97.175 秒，10 份原文区间和上下文指纹逐项复核。全文版漏掉的两条消息位于未入选的归档，单章节版漏掉的一条位于已入选的归档。两章节版复用索引后用时 5.424 秒，逐题验证单章节交付与旧提交完全一致。两章节版在这五例未找回剩余消息。事后记录显示，该消息所属章节按原始词项相关度在这一份归档中排第四。

原产品回执使用逐条消息索引，按相同标注口径完整交付 6/7 条。这个统计说明归档后的覆盖可与逐条索引相当，原产品回执的采样时间及物理布局不同。这里的五道题均来自已使用的开发历史。两章节配置留作宿主可用的选项，现有推荐装配保持原配置。

## OmniMemEval 原生答题

归档全文对单章节候选的五对均有效。原生全文答对 **4/5**，章节候选答对 **5/5**，候选 1 胜、0 负、4 平。唯一变化的题在档案全文侧没有交付两条标注消息中的任意一条，章节侧交付一条。小样本不能分离标注消息、其他上下文和回答变化各自的作用。两章节配置只做了离线区间诊断。

沿用固定 OmniMemEval 提交的 LoCoMo 回答模板、评分函数和既有 Qwen3.8 27B 协议。回答开思考，最多 8,192 token，裁判关闭思考，最多 512 token。共 10 次回答与 11 次裁判请求，按五份历史平衡先行顺序。此次用时 287.291 秒，最慢一侧含一次裁判请求重试，用时 200.470 秒。原生入口启动时的两个依赖错误保留日志，均发生在任何模型请求之前。随后使用冻结 OmniMemEval 环境完成，无需改动评分。离线复算重建 10 份上下文、回答和判分，用时 9.137 秒。

原生小样本来自已使用的历史，当前结果没有晋升到统一推荐配置或独立留出成绩。

## 扩大到 120 道冻结开发题

沿用同一来源分块和策略重放产品开发面的完整 120 题，涵盖八份完整历史。两臂均未调用答题或裁判服务。逐题复核 240 份原文交付及上下文指纹，180 条标注均能定位到原始会话。

| 方法 | 完整交付标注消息 | 完整交付本题所有标注 | 交付字符中位数 |
| --- | ---: | ---: | ---: |
| 归档全文 | 149/180 | 98/120 | 43,132 |
| 每来源提供一节 | 123/180 | 84/120 | 34,264.5 |
| 离线试算，保留全文再补章节 | 151/180 | 100/120 | 46,650 |

单章节版逐题覆盖增加 10 次、减少 27 次、相同 83 次。八份历史中，完整标注消息总数六份下降、两份持平。此轮离线用时 63.476 秒，新增 488 段向量并复用 2,158 段。五题答题信号没有得到扩大覆盖检查的支持，因此没有在该面板启动全量重新答题。

最后一行是离线试算。先保留全文版的全部引用、次序和原文，再按冻结章节版顺序，尝试把来自其他已授权档案块的完整章节追加到余量。只按实际字符成本及上限决定是否追加。89 题的交付发生变化，加入 115 条章节引用，仅在 2 题新增 2 条完整标注消息，没有挤掉原有证据。该结果用于判断增量交付的收益和成本，未启用为推荐策略。

在 14 可用下列命令离线核对扩大面板与余量试算。两者都读取已冻结证据和原文。

```bash
B="$HOME/best-memory-eval"
A="$B/receipts/locomo-session-archive-Gk2Br95m"
D="$B/receipts/archive-section-count-3a4a4d4-wwDAlAZk"
L="$B/receipts/locomo-packed-full-dev-J16VhqRU"
cd "$D/checkout"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="src:benchmarks:$A:$L"
"$B/venv/bin/python" -P "$L/verify.py" "$B" "$L" | cmp - "$L/full-dev-audit.json"
"$B/venv/bin/python" -P "$L/remainder.py" "$B" "$L" | cmp - "$L/remainder.json"
```

| 14 上的原件 | SHA-256 |
| --- | --- |
| `$L/full-dev.py` | `ea99b3192cf202f57be5530f11211c896779f2e9c2c3933ee06c07a8f5d3b87e` |
| `$L/full-dev.json` | `dfc80bd29abab1d08065108f4605e551a7d257ccf60d710d531035b538928a21` |
| `$L/verify.py` | `86ac0a24af816e5aa6b8f87343fc792fa5717dda21e3e389df124a682abfe555` |
| `$L/full-dev-audit.json` | `52eb79f8b84aa718d8f39e5c973828dbba4a4aaf213dd7d4346eef5c40f31263` |
| `$L/remainder.py` | `b1ea6a92f3cb36faf9b4f68d0ec7783290ee49b3291ae093ffb2d85094302c5f` |
| `$L/remainder.json` | `7052ed04df32261acc8d8679abe02032f86b8147c72a8c49a728f11df7d499d5` |

## SDK 接入与核验

[`3a4a4d4`](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/3a4a4d4dad1e170ac15d00c7267f9906893af472) 在 `relevant.section` 支持宿主配置 `max_sections`，默认仍为一。区间选择器先为不同来源分配可用章节，再按余量追加。通过正常 SDK 入口回归测试了有预算时交付两个不相邻原文区间，以及减少预算后保留首节。14 上的 205 项 SDK 测试、37 项评估契约测试、Ruff 与 mypy 均通过。[接入示例](../docs/guides/retrieval.md#在分节归档中交付相关章节)

```bash
B="$HOME/best-memory-eval"
A="$B/receipts/locomo-session-archive-Gk2Br95m"
D="$B/receipts/archive-section-count-3a4a4d4-wwDAlAZk"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
cd "$A/checkout"
PYTHONPATH="src:benchmarks:$A:$B/arena-deps:$B/memoryagentbench-deps:$B/product-e5-deps" \
  "$B/venv/bin/python" -P "$A/archive.py" "$B" "$A" --verify
cd "$D/checkout"
PYTHONPATH="src:benchmarks:$A:$D:$B/arena-deps:$B/memoryagentbench-deps:$B/product-e5-deps" \
  "$B/venv/bin/python" -P "$A/archive.py" "$B" "$D" --verify
cd "$A/checkout"
PYTHONPATH="src:benchmarks:$A" \
  "$B/omni-venv/bin/python" -P "$A/native.py" "$B" "$A" --verify
```

| 14 上的原件 | SHA-256 |
| --- | --- |
| `$A/archive.py` | `1160b7787042beae22807fe5c73f417182d8d5b4d1995448382ec07cf59dacfa` |
| `$A/panel.json` | `ebc68a9e826f0743bccbd63ca1a443357bd2482fd4d5999159c1d44f392fdef5` |
| `$A/archive.json` | `be363a187b37038e6192854be0b40206c0879af6c95eab66a79447e8e420a21d` |
| `$A/archive-audit.json` | `87c4424506011758c44d8c080e4a4ec4d65368464ddc8f84090e1982e4e5` |
| `$A/native.py` | `668cff2fbaf7b3edbf806d4bf662ada523dab49216e7c3f8ee7798f1e2b9aebf` |
| `$A/native.json` | `45abfcd96fa055bede3becb1cfb795e5e17a13c9966b9f51fb4c89a69976194f` |
| `$A/native-audit.log` | `65092dc94ed634fd63629a514a6d8c00d3293cd6285b8fb8c7761e94a08789ba` |
| `$D/compare.py` | `dfb114ae693df4c4b96b7db1eff1f0624cd467373a119a561a9927ce2c08cf33` |
| `$D/panel.json` | `82ccd4d0017217253174afabfc0f8ada5f08654912ac27e64fb77b35ccc08eb1` |
| `$D/archive.json` | `ae959182e64bc164075987a63fdf72a67f05f2cac1a5f0cb15a7a8d6971c2e7c` |
| `$D/locomo-missing.json` | `ea027814cfc5b71ea493079c388581b2871ff51b39ff9eee851ef75567924fdd` |
