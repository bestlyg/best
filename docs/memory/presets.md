# 预设与模型依赖

预设决定引擎启用哪些处理器和检索组件。第一次接入可先用 `default` 跑通写入、查询和撤回；如果关键词找不到同义改写，再用相同样本比较向量检索的收益。

## 选哪种预设

查当前评估配置，直接打开 [qwen38-27b 插件与参数](./qwen38-27b-plugins)。要比较两套装配，打开[逐项对比](./plugins#compare)查看新增、替换和复用的绑定。切换到[记忆分层](./layers)可以查看写入后实际可能形成哪些记录。

| 预设 | SDK | 宿主提供 | 适合的起点 |
| --- | --- | --- | --- |
| `default` | 两端 | 无需模型 | 保存和查找原消息，离线验证授权与版本 |
| `recommended` | 两端 | `embedding` | 用语义相似度补足关键词召回。更换向量模型时重新验证索引 |
| `advanced` | 两端 | 离线经历处理无需模型 | 从观察形成经历。在线组件及其选项按语言核对，不以同名推断行为一致 |
| `qwen38-27b@1.0.0` | Python 内置 | `model` 与 `embedding`，可注入 `reranker` | 继承在线 `advanced@1.0.0` 的评估预设。名称不包含模型权重、服务地址或凭据 |

Python 的 `BestMemory.advanced()` 可离线运行；要启用在线画像和向量，请成对提供生成与嵌入模型。TypeScript 的 `advanced` 默认启用经历处理，配置 `model` 后会登记事实处理器，登记与在写入时立即运行是两个选择。参考[处理器和等待阶段](./parameters#observe)。

## 每种预设的架构图 {#profiles}

Python 内置四个预设名。`advanced` 因模型依赖不同分两页说明。每页都可以点选绑定、查看直接依赖、跟踪记忆层和调用流程。下表和页面以未指定持久化目录、在线装配注入宿主重排器为例。

| 预设详解 | 绑定数 | 默认即时处理 | 阅读重点 |
| --- | ---: | --- | --- |
| [default](./presets/default) | 5 | 无 | 无模型时全文索引如何找回原话 |
| [recommended](./presets/recommended) | 11 | 无 | 分块、向量索引与词面排名如何汇合 |
| [advanced 离线](./presets/advanced-offline) | 11 | `episodes` | 消息如何形成经历并进入目录 |
| [advanced 在线](./presets/advanced-online) | 29 | `profile` | 画像与执行经验何时真正执行 |
| [qwen38-27b](./presets/qwen38-27b) | 29 | `profile` | 目标模型、宿主依赖、按需任务和查询路由 |

## 持久化与生命周期 {#storage}

默认快速示例用进程内存储。要让应用重启后还能读到以前的规则，可以给每个引擎指定一个由宿主控制的本地目录。下面示例只打开实例并检查预设；把[快速开始](./guide)里的写入和查询放进相应作用域即可。

```python
from best_memory import BestMemory

async def check():
    async with BestMemory(preset="advanced", storage_root="./data/python", environ={}) as app:
        print(app.describe()["preset"])
```

```ts
import { BestMemory } from "best-memory";

const app = await new BestMemory({ preset: "advanced", storageRoot: "./data/node" }).start();
try {
  console.log(app.describe().preset);
} finally {
  await app.close();
}
```

备份时同时保留语义数据库和[正文存储](./vfs)。如果注入自定义 `files`，还要单独确认它的持久性。Node 的 `storageRoot` 不与 `path` 或 `store` 同时使用。

## 核对实际配置

用 `describe()` 看 `preset`、`version` 和 `extends`。Python 还可比较 `plugins`、`changed_bindings`、`config_sha256`，Node 可检查 `processors`、`scheduledProcessors` 和 `views`。相同的预设名不能证明模型服务、数据和运行预算相同。

如需由部署环境选择预设，使用[配置文件与留存策略](./configuration)。对比效果时按[评估与基准](./benchmarks)记录实际使用的模型和配置，避免将实验选项算作默认能力。
