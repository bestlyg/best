# BestMemory

假设用户上周说“报告统一按自然月汇总”，今天又改为“按财务月汇总”。Agent 下次生成报告时，该用哪条规则？团队里的其他人是否也能看到它？如果用户撤回原话，之前生成的摘要还能引用吗？

BestMemory 把来源、派生记忆和交付给模型的证据分开保存和校验。应用先给出本次可读、可写的空间，再从这些空间中检索。每条结果能追溯到具体来源版本。

> 当前为源码开发版，请从 [主仓库](https://github.com/bestlyg/best/tree/main/packages/memory) 运行。Python 和 TypeScript 均在本进程执行。接入高级能力前，请核对[双端验证范围](./memory/parity)。

## 一条记忆怎样进入回答

| 步骤 | 应用或引擎做什么 | 对应对象 |
| --- | --- | --- |
| 授权 | 根据登录身份、业务权限和用户选择求交集 | `SpaceRef`、`AccessContext`、`ReadScope` |
| 观察 | 给消息或外部对象标记来源、连接和精确版本 | `Source`、`SourceRef` |
| 形成 | 从原话提取事实，或用多条证据生成摘要 | `MemoryRecord`、`Revision` |
| 召回 | 选出候选，复核版本、权限和有效期，按上下文容量交付 | `Evidence` |
| 更新 | 发布新版本，或明确撤回来源，让后续读取重新核验整条证据链 | `CommitReceipt` |

## 三个包怎样组合

BestVFS 提供通用的文件操作。BestMemory 使用它存放不可变正文，也可以把一个请求有权读取的记忆投影成只读文件树。需要执行脚本时，宿主再把这棵树交给 BestSandbox。仅使用记忆功能无需安装或启动沙箱。

从[快速开始](./memory/guide)写入第一条来源，或直接看[正文卷与授权视图](./memory/vfs)及[版本和权限](./memory/access)。

准备在服务中接入时，先看[配置与服务](./memory/configuration)。
