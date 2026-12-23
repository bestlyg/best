# 记忆形成与事实更新

如果用户说「这个项目从七月开始改用财务月」，需要分别回答「用户原话是什么」「七月后用什么规则」「为什么改了」。这三类问题需要的证据不同。先用原话建立基线，再决定要不要引入模型提炼。

## 按产物选择处理器

| 产物 | 输入与处理 | 适用范围与代价 |
| --- | --- | --- |
| 原始观察 | `observe` 提交带版本来源 | 保留逐字依据；无需形成模型，长对话要另做检索 |
| 经历 | 离线 `advanced` 的 `episodes` 从来源生成独立记录 | 保留说话人、发生时间和来源；与原文可能重复，组装时要考虑覆盖 |
| 画像和事实 | Python `profile` 从合格发言提取陈述；Node `FactProcessor` 验证提议的引文 | 能按主体和谓词组织，但引文存在不等于结论适用于所有场景 |
| 演化与更正 | Python `evolution` 结合父记录与相关记忆整理变化 | 需要检查前后关系和适用条件；不是对每条新消息无条件覆盖 |
| 执行经验 | 用工具轨迹、执行结果或反馈整理可复用操作 | 成功经验与失败警示要分开，不能把模型计划当作真实执行回执 |

## Python 的两类扩展点 {#review}

`Reviewer` 面向来源事件。`ReviewProcessor` 将授权收窄到本空间，通过 `read_source_for_derivation` 读取允许派生的输入，再交给 reviewer。批量实现可以分组处理；即使没有产生修订，也要区分「已检查但没有适用记录」和「处理失败」。

`Curator` 面向父记忆及相关记录。它可以按层或主体筛选相关项，再提出下一层修订。例如先从发言产生偏好陈述，再将同一项目的相关陈述整理为变更。若处理器自己查找额外依据，必须在调用模型前一起复核，不能只检查最初的父记录。

### 一次离线经历的生命周期

| 输入 | `EpisodeReviewer` 的判断 | 结果 |
| --- | --- | --- |
| 首次提交 `rule-7@v1` | 由连接 ID 与来源 ID 生成稳定的经历 ID | 新建经历版本 1，依据 `v1` |
| 重放同一来源版本 | 当前经历已经引用这个版本 | 不因重试重复形成 |
| 更正为 `v2` | 沿用经历 ID，以现有经历版本为期望值 | 发布下一版经历，引用 `v2` |
| 撤回为 `v3` | 若已有经历，生成撤回修订 | 清除该修订的正文和直接依据；旧历史并不因此物理删除 |

以上假设每一步都完成处理。若先批量写入再消费，中间版本可能已失效，不要要求每条来源变更都产生一条经历。Node 的 `EpisodeProcessor` 同样以逻辑来源生成稳定 ID，但接收的是 `ProcessorContext`，不能直接移植 Python 的 `Reviewer`。

## 哪些处理器会自动执行

| 配置 | 默认即时处理 | 需要额外选择的能力 |
| --- | --- | --- |
| Python `default` | 无 | 先从原文检索开始 |
| Python 离线 `advanced` | `episodes` | 不提供在线画像与执行经验选项 |
| Python 在线 `advanced` | `profile` | `profile_updates=True` 时还即时执行 `evolution`；`episodes`、`skills`、`lessons` 已登记但不因此每次都运行 |
| Node `advanced` | `episodes` | 注入 `model` 会登记 `facts`，仍需显式选中或调度 |

`processors=[]` 可让本次写入不选即时处理器，不能停掉独立运行的计划任务。Python 默认在线画像配置针对 `inline` 连接的 `user` 发言；把说话人写成实际姓名时应核对配置，而不是假设每条消息都会形成画像。

## 事实冲突怎么验

在同一份开发数据中保留三种情况：编辑原消息、另发一条有未来生效日期的规则、撤回支持某条结论的依据。对每种情况检查直接来源、派生引用和最终正文。若新旧值都在正文中但模型选错，优先检查条件和时间的表达；若新版根本没交付，再查[排序与组装](./ranking)。

实现入口：[形成处理器](https://github.com/bestlyg/best/blob/main/packages/memory/python/src/best_memory/plugins/formation/processors.py) · [画像与演化](https://github.com/bestlyg/best/blob/main/packages/memory/python/src/best_memory/plugins/facts/profile.py) · [Node 经历与引文检查](https://github.com/bestlyg/best/blob/main/packages/memory/typescript/src/formation.mts)
