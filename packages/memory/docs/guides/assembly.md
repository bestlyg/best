# 从构造函数到插件配置

```mermaid
flowchart TD
    A[构造参数] --> E[resolve_config]
    B[环境 JSON] --> E
    C[TOML] --> E
    D[内置默认和有版本的预设] --> E
    E --> F[EngineConfig / PluginBinding]
    F --> G[PluginRegistry.prepare]
    G --> H[PluginRuntime 拓扑装配]
    H --> I[MemoryEngine]
    H --> J[可选 processor / recall / view 服务]
```

默认 BestMemory 只装配 InMemory 存储、inline 原始来源与官方基础全文召回。Reviewer、Curator 与文件视图需要显式选择。也可使用 MemoryEngine 直接注入对象，或 `create_memory(formation=True, model=model, embedding=embedding)` 使用官方便捷工厂。

当宿主仅需要核心存储和来源操作时，可用 `core_registry()` 创建仅含基础工厂的注册器，提供只包含 store 与 source 的完整 bindings，并将 recall 设为 null。官方插件可分别调用 `register_formation(registry)`、`register_views(registry)` 和 `register_retrieval(registry)` 注册，或使用 `builtin_registry()` 一次登记。

## 如何选择配置

| 使用方式 | Python 入口 | 边界 |
| --- | --- | --- |
| minimal | `BestMemory()` | 无外部配置时只用进程内存与全文召回，无需模型服务。若进程已有配置且要完全隔离，传 `environ={}` |
| recommended | `BestMemory.recommended(embedding)` | 固定的一套通用插件装配。调用方提供一个 `EmbeddingModel` 实例。关闭时释放内存状态 |
| [Advanced 离线](advanced.md) | `BestMemory.advanced()` | 对话经历、BM25 和长文窗口，默认只用内存 |
| [Advanced 接入模型](advanced.md) | `BestMemory.advanced(embedding, model, reranker=ranker)` | 动态选择画像提取、混合检索、可选重排和原文窗口，可显式沉淀经历、轨迹和技能 |
| 自定义和实验 | `BestMemory(config, registry, ...)` | 用已有插件或注册自定义实现。experimental 是评估分类，不是第二套推荐预设 |

## 按模型选择预设

`qwen38-27b@1.0.0` 的起点是在线 Advanced。省略版本使用当前安装版本。宿主注入生成模型和向量模型，可选重排器。SDK 不会下载模型、猜测网关或读取 API 密钥。评估主候选对生成模型标识执行额外核验。模型别名和 SDK 配置摘要都不能单独证明权重、插件实现或成绩一致。

```python
from best_memory import BestMemory, Preset
from best_memory.runtime import ProcessingSchedule

# 由宿主注入模型适配器、插件注册函数、业务视图和每次执行时的授权函数。
async def run(model, embedding, reranker, register_company, workspace, authorize, space):
    async with BestMemory(
        preset="qwen38-27b",
        model=model, embedding=embedding, reranker=reranker,
        plugins=[register_company],
        views={"workspace": workspace},
        config={"bindings": {"chunker": {"options": {"overlap": 120}}}},
        schedules=[ProcessingSchedule(space, "episodes", 600, "on_change")],
        authorize=authorize,
    ) as memory:
        return memory.describe()
```

每个 `plugins` 元素是接受注册表的函数，在当前实例的独立注册表里登记工厂。要启用插件，用 `config.bindings` 按名替换或补充绑定，并在消费端声明依赖。替换 `plugin_id` 时需重填该插件的选项和依赖。数组整体覆盖。直接传入 `views` 按名覆盖，`schedules` 整体替换。调度器每次执行前重新授权，同一空间同一处理器只配置一项。需要变更唤醒和定时补偿时用 `on_change`。退出后停止任务。

团队要复用覆盖项时，可以定义一个有独立名称的子预设。

```python
company = Preset("company", "1.0.0", extends="qwen38-27b@1.0.0", overrides={
    "bindings": {"chunker": {"options": {"overlap": 120}}},
})
memory = BestMemory(preset="company", presets=[company], model=model, embedding=embedding)
```

继承顺序固定，重名、循环继承、未安装版本会被拒绝。也可以在 TOML 顶层写 `preset = "qwen38-27b"`，或把 `preset` 放入 `BEST_MEMORY_CONFIG` 的 JSON 对象。直接传入的 `preset=` 优先。完整的 `EngineConfig` 自行选择组件集合，叠加预设时请改传局部映射。传 `environ={}` 可隔离机器上的隐式配置。

`memory.describe()` 展示名称、版本、父预设、插件标识、视图、定时处理器、变更字段及配置摘要，不返回选项值。启动后还可查看模型适配器和它公开的模型名。归档同一版本时还要保留代码提交、模型环境及运行时装配指纹。

### 直接接入推荐版

以下代码可以保存为 Python 文件运行。玩具模型仅演示 `EmbeddingModel` 的形状，评估模型和预算见[产品基线](../../benchmarks/product-baseline.md)。接入真实服务时按输入顺序返回等长向量。模型要求查询前缀时重写 `embed_query(text)`。切换向量空间后需重建索引。

```python
import asyncio

from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, WaitFor
from best_memory.ports import EmbeddingModel


class ExampleEmbedding(EmbeddingModel):
    """用两个词频演示接口。生产中换成宿主的同一版本嵌入服务。"""

    async def embed(self, texts):
        return [(1 + text.count("会议"), 1 + text.count("进度")) for text in texts]


async def main():
    space = SpaceRef("tenant1", "project-a")
    spaces = frozenset({space})
    access = AccessContext("tenant1", "user1", spaces, spaces)
    source = Source(
        SourceRef(space, "inline", "m1", "v1"),
        {"session": "meeting-01", "ordinal": 0},
        "user", None, "周五的会议讨论施工进度。",
    )
    async with BestMemory.recommended(ExampleEmbedding()) as app:
        await app.engine.observe(access, space, [source], wait_for=WaitFor.INDEXED)
        hits = await app.engine.recall(access, "会议", budget=48000, limit=160)
        print([hit.text for hit in hits])


if __name__ == "__main__":
    asyncio.run(main())
```

宿主在入口计算本次请求可读空间。例如用户有 A/B 权限，本次只选择 A，就只把 A 放入 `AccessContext.read_spaces`。示例中写入空间也只有 A。通用检索无需挂载目录，具体组合参阅[读取范围与视图](views.md)。`WaitFor.INDEXED` 让第一个查询看到刚写入的向量。没有可靠的会话标识或序号时可以省略相应定位信息。

### 实际装配与扩展

`recommended_config()` 返回普通的 `EngineConfig`。内置全文通道和向量通道共同提供候选，滑窗按 800 字符切分、重叠 160，向量命中交付完整来源版本。RRF 的 k 为 60，通道候选上限为请求 limit 的 4 倍。预算排序和组装保留入选顺序。无额外形成、LLM 重排、来源扩展、视图或后台调度。以下用公开注册表显式绑定同一个向量模型，适合宿主需要注入事件总线或进一步替换插件时使用。

```python
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.runtime import EmptyConfig


def make_host(embedding, events):
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    return BestMemory(recommended_config(), registry, environ={}, events=events)
```

推荐工厂固定设置 `environ={}`，不读取环境变量或文件。普通构造依然按显式构造参数、环境变量、TOML、内置默认值的先后顺序合并。要使用自己的配置层，可把插件选项放在下一节的普通构造入口。修改绑定、参数或交付行为即属于自定义装配，产品评估会拒绝沿用原指纹。

### 组件归属

SDK 的构造、运行时装配、配置合并与类型化配置 `EngineConfig` 位于 `best_memory.config`（`loader.py` / `sources.py` / `schema.py` / `factory.py`）。官方配置与版本化预设在 `best_memory.presets`（`builtin.py` / `catalog.py` / `qwen38_27b.py`），`best_memory.plugin_registry` 汇集各插件组的注册入口。宿主仍可从 `best_memory` 直接导入构造方法、配置对象和注册表。

- 通用能力包括空间范围、版本与撤回、来源策略、依赖和区间校验、索引提交及 `RecallPipeline` 契约。推荐版用官方内存存储、全文、向量和融合插件落实。
- 可选插件包括外部来源、持久化存储、目录视图、Reviewer、Curator、调度器、`SessionComposer`、交叉编码重排、证据选择与反馈整理。宿主通过注册表绑定依赖，按生命周期启动和关闭。
- 研究方案包括多轮规划、补查、模型复核、轨迹示例和特定组合的阈值实验。只在研究协议中比较。宿主可以显式声明任务对应的视图目录。基准身份不参与运行时决策。

## 配置合并

优先级 **构造参数 > 环境变量 > TOML > 所选预设 > 内置默认值**。构造参数接收 EngineConfig 或同形的局部 Mapping。环境变量 BEST_MEMORY_CONFIG 是 JSON 对象；BEST_MEMORY_CONFIG_FILE 或 config_file 指定 TOML 文件。逐键合并字典，列表整体覆盖，空列表和 null 表示明确覆盖。bindings 和 connections 支持按名称局部修改，切换 plugin_id 时使用新插件独立的选项契约。

```python
from best_memory import BestMemory
async with BestMemory({"bindings": {"store": {"plugin_id": "sqlite.store",
                                                "options": {"path": "memory.sqlite3"}}}},
                      config_file="memory.toml") as runtime:
    engine = runtime.engine
```

```toml
# memory.toml
[bindings.store]
plugin_id = "sqlite.store"
[bindings.store.options]
path = "default.sqlite3"
```

```sh
export BEST_MEMORY_CONFIG='{"bindings":{"store":{"options":{"path":"env.sqlite3"}}}}'
```

上面构造参数的路径最终生效。类型化 EngineConfig 选择完整组件集合，文件和环境可为同名、同插件的绑定补足没有显式传入的 options/dependencies。

## 注册第三方插件

插件声明稳定 ID、端口、配置模型、必选依赖、可选依赖和集合依赖。配置模型可以是 dataclass 或有 model_validate 的对象。工厂支持同步、异步及上下文管理返回值。

```python
from dataclasses import dataclass
from best_memory import BestMemory, builtin_registry
from best_memory.ports import Ranker
from best_memory.runtime import PluginSpec

@dataclass(frozen=True)
class RankOptions:
    max_items: int = 12

class CappedRanker(Ranker):
    """在基础排序后限制证据数量。"""
    def __init__(self, options, base):
        self.options, self.base = options, base
        self.uses_model = base.uses_model

    async def rank(self, query, candidates, budget):
        return (await self.base.rank(query, candidates, budget))[:self.options.max_items]

registry = builtin_registry()
registry.register(
    PluginSpec("app.capped-rank", 1, "ranker", RankOptions, requires=("base",)),
    lambda opts, base: CappedRanker(opts, base),
)
config = {"bindings": {
    "capped": {"plugin_id": "app.capped-rank", "options": {"max_items": 2},
               "dependencies": {"base": "ranker"}},
    "recall": {"dependencies": {"ranker": "capped"}},
}}
# async with BestMemory(config, registry) as runtime: ...
```

包装器要声明底层是否接触模型。这个例子必须经过包装器才能执行数量限制，因此沿用 `Ranker.include_unranked = False`。当底层需要模型且批次含受限来源时，整个排序阶段返回空结果，防止跳过包装器的限制。默认绑定的本地排序器可正常处理这些来源。详见[模型重排与受限来源](retrieval.md#模型重排与受限来源)。

在 TOML 中可用以下具名绑定。

```toml
[bindings.capped]
plugin_id = "app.capped-rank"
[bindings.capped.options]
max_items = 2
[bindings.capped.dependencies]
base = "ranker"
[bindings.recall.dependencies]
ranker = "capped"
```

PluginSpec.requires 声明必选依赖名，optional 声明允许省略的依赖，many 声明接收有序绑定名集合的依赖。集合依赖在工厂中解析成实例元组；单实例解析成对象。装配器检查缺失、重复和循环依赖，按拓扑顺序创建。退出时逆序释放资源。官方 recall.pipeline 的 retrievers 和 expanders、view.service 的 providers 都是集合依赖。

可独立运行的第三方形成与完整召回组合见 [optional_plugins.py](../../examples/optional_plugins.py)。配置表及核心契约见 [总接入指南](../integration.md)。
