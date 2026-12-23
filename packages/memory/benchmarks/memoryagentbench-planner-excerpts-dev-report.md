# 补查模型的原文摘录对照

## FactCon 单跳 32K

新策略让规划模型看到了更多查询词，但最终少答对 3 题。保留两种可选的[原文摘录插件](../docs/guides/retrieval.md#选择补查模型看到的原文)，不修改默认策略。

| 指标 | 首个命中居中 | 按查询词选窗 |
| --- | ---: | ---: |
| 共同有效题中的正确数 | 78/100 | 75/100 |
| 该臂先执行 | 50 | 50 |
| 实际发起第二轮检索 | 52 | 48 |
| 召回中位数 | 512.59 毫秒 | 517.36 毫秒 |
| 最终回答上下文中位数 | 47,908 字符 | 47,873.5 字符 |
| 规划摘录覆盖至少一个最低频查询词 | 92/100 | 100/100 |
| 规划摘录覆盖的查询词 | 571/582 | 582/582 |

按查询词选窗独胜 2 题、独负 5 题，差值为 −3 个百分点，双侧精确 McNemar p=0.4531。100 题共享一份开发历史，不能据此推断对其他历史的效果。

## 从模型输入到交付证据

离线重建了两臂各 100 份规划请求，按系统提示、序列化输入及返回结构核对 SHA-256。原始模型响应只验证已记录指纹之间的关系，离线复核没有重新生成补查问题或答案。

| 规划请求 | 规划响应 | 最终上下文 | 题数 |
| --- | --- | --- | ---: |
| 不同 | 相同 | 相同 | 64 |
| 不同 | 不同 | 不同 | 23 |
| 不同 | 不同 | 相同 | 8 |
| 相同 | 不同 | 相同 | 1 |
| 相同 | 相同 | 相同 | 4 |

23 道交付内容发生变化的题目中，候选独胜 1 题、独负 5 题。另有 1 题上下文相同但只有候选答对。仅凭规划输入变化无法推断召回质量，生成波动也会影响判分。

词频诊断按题对查询分词去重，只统计历史中出现过的词。对每份完整历史统计词频，最低频并列时命中任意一个都计入。摘录可见词取规划模型实际收到的所有片段的分词并集。诊断不读标准答案，选窗策略只看单条证据的获准命中区间。两者统计范围不同。

## 复现

在 14 的 `69fcf93ca129bbb856045ed078df19459ee5a4f6` 使用[补查摘录策略对照](omni-protocol.md#补查摘录策略对照)。官方配置 `Conflict_Resolution/Factconsolidation_sh_32k.yaml`，两侧均使用 qwen38_27b_junlian_tp4。原面板 SHA-256 为 `88ad45225ab320f48c3b890f5d567be693fa5ad51ea9711a2ad0432b10943dc0`。

首次运行的基线有一道召回超时，只有 99 对有效，合并器按预期拒绝正式结算。将原回执复制到独立路径，用同一版本和参数重跑唯一无效配对。逐题按历史和题号核对另外 99 行不变，失败尝试保留在 previous_attempts 中。最终用 `0a2904619636d6393fa8d08295d8696b59300b26` 重建规划输入，复算 200 份原生 substring_exact_match，并从原始分块逐条重建交付区间和上下文指纹。

| 14 服务器 receipts 目录中的文件 | SHA-256 |
| --- | --- |
| memoryagentbench-factcon-sh32k-query-excerpts-dev-v1.json | `a577498d46a94dd0e1d534e813edc616ce6254fe61e76ccfe97a77592a2edbe6` |
| memoryagentbench-factcon-sh32k-query-excerpts-dev-v1-audit.json | `f0ca75dc7d7713da3718a05ac8f9639723cd7c331aabc793f979b06229f430ca` |
| memoryagentbench-factcon-sh32k-query-excerpts-dev-v1-retry.json | `bca43506eeb9cd170eb0f165a9fa37d58acce0f1ced20453a12408753128305e` |
| memoryagentbench-factcon-sh32k-query-excerpts-dev-v1-retry-audit.json | `30bf186e72ec3bb4c778c1b4b24a4b474716954a4d865589a6537802269b1934` |

## EventQA 64K

同样的选窗策略在另一个开发面板多覆盖了 757 个查询词次，答对数少 1 题。按查询词选窗独胜 0 题、独负 1 题，双侧精确 McNemar p=1。继续保留可选配置。两组开发结果分开解读，均不足以支持修改默认策略。

| 指标 | 首个命中居中 | 按查询词选窗 |
| --- | ---: | ---: |
| 共同有效题中的正确数 | 119/120 | 118/120 |
| 该臂先执行 | 60 | 60 |
| 实际发起第二轮检索 | 120 | 120 |
| 召回中位数 | 987.79 毫秒 | 963.38 毫秒 |
| 最终回答上下文中位数 | 47,888.5 字符 | 47,882 字符 |
| 规划摘录覆盖至少一个最低频查询词 | 92/120 | 91/120 |
| 规划摘录覆盖的查询词 | 5,399/10,241 | 6,156/10,241 |

两侧规划请求指纹在 120 题上都有差异。逐行比较响应和上下文指纹，两者同时变化 49 题，同时相同 71 题。证据区间变化 49 题，相同上下文没有判分差异。审计中的 `summary.planning` 只计第一个出现差异的环节，不能用其中的零推断响应没有变化。

沿用上文两次提交与[对照协议](omni-protocol.md#补查摘录策略对照)，官方配置为 `Accurate_Retrieval/EventQA/Eventqa_64k.yaml`。面板 `memoryagentbench-eventqa-panels-v1.json` 的 SHA-256 为 `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610`。首次运行 118 对有效，居中 117、选窗 116。单独复制回执，只重试两道无效配对，保留失败尝试并核对其他 118 行不变。最终从历史重建 240 份规划输入，核对交付区间和上下文指纹，并复算 240 份原生判分。

| 14 服务器 receipts 目录中的文件 | SHA-256 |
| --- | --- |
| memoryagentbench-eventqa-query-excerpts-dev-v1.json | `f37ea16d9f34e88b3d18365a76fd67ca6a2e3e8b7d7595a72e7099c7a9b9da3c` |
| memoryagentbench-eventqa-query-excerpts-dev-v1-audit.json | `bb1861b0fb9665b45ed59727b9140c41c4e9b88b4aa1b0d6ee6fb6f9de40fe7c` |
| memoryagentbench-eventqa-query-excerpts-dev-v1-retry.json | `e528ffc328626301643c1dc3baa1df6994f885dfc5c3ab0fbd848e0f58bedf6e` |
| memoryagentbench-eventqa-query-excerpts-dev-v1-retry-audit.json | `37662808f57a01fb9d34130486e7da1daa26fdcfd085e266b5292c7cd1892e92` |
