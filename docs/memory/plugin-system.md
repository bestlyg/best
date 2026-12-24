# 插件化：注册、绑定与运行

插件化的目的，是让应用替换某个处理环节，而不必自行接管鉴权、版本和证据校验。以「给自述形成画像」为例，`review.processor` 管理消费进度，`profile.review` 判断来源里有哪些事实，生成模型由宿主提供。三者是不同职责。

## 把一个名字追到底

```text
即时处理列表 eager_processors = [profile]
  └─ 绑定 profile              → 工厂 review.processor
       ├─ reviewer: statements → 工厂 profile.review
       │    └─ model: model    → 宿主 host.model
       └─ routing: routing     → 工厂 adaptive.routing
```

这是 [qwen38-27b](./presets/qwen38-27b) 配置中的一段依赖关系。引擎按绑定名运行 `profile`，而不是按工厂 ID 运行 `profile.review`。同一个 `review.processor` 还可以命名为 `episodes`，改用 `episode.review`。两个实例的消费者进度也不同。

| 抽象 | 问题 | 例子 |
| --- | --- | --- |
| 接口 | 要实现什么方法？ | `SpaceProcessor.run` |
| 端口 | 提供哪种能力？ | `processor` |
| 注册 | 有哪些实现可以选择？ | `PluginRegistry` 保存 `PluginSpec` 与工厂 |
| 绑定 | 本次使用哪个实例？ | `PluginBinding` 指定 `name`、`plugin_id`、`options`、`dependencies` |
| 调用 | 何时真的执行？ | `observe` 选择即时处理器，或显式运行具名任务 |

## 最小可核对示例

以下程序只解析 Python 的在线配置，不发起网络请求，也不要求部署真实模型。它打印画像处理器的工厂、审查器绑定和即时处理列表。

```python
from best_memory import resolve_config

config = resolve_config(preset="qwen38-27b", environ={}, host_ranker=True)
bindings = {item.name: item for item in config.bindings}
processor = bindings["profile"]
print(processor.plugin_id)
print(bindings[processor.dependencies["reviewer"]].plugin_id)
print(",".join(config.eager_processors))
```

预期依次输出 `review.processor`、`profile.review`、`profile`。解析成功只说明配置可读取，不说明宿主模型已可用。

## 启动失败时查哪一层

注册表拒绝重复插件和不兼容契约。准备绑定时检查配置模型、依赖名、集合依赖和环路；实例化后还要检查接口类型。替换插件时先核对工厂的必选依赖，不要把旧插件的选项照搬过去。退出时由运行时逆序清理已创建的资源。

TypeScript 主要通过 `EngineConfig` 直接注入实现对象，不应把上述 Python 注册表当作跨语言运行时。要自己写一个组件，参阅[双语言重排教程](./extensions#example)；要找已有组件，打开[插件目录](./plugins#catalog)或[抽象接口地图](./abstractions#ports)。
