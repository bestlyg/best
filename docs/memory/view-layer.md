# 视图层：从记忆到目录

把团队经历放进 `/team` 是一个展示决定，不是一次文件复制。**视图是按请求构造的目录投影**。给它换一条路径，底层 `MemoryRef`、证据链和空间授权都不会改变。

## 从一次打开操作看边界

```text
宿主认证 → ReadScope ───────────────┐
业务请求 → ViewStrategy → ViewPlan ─┴→ 过滤挂载来源 → MemoryView
                                                ├─ list → 可见条目
                                                ├─ read → 动态索引或正文
                                                └─ search → 目录范围内的证据
```

以 Python 视图为例，`ViewStrategy.resolve` 接收只读范围与请求，输出 `ViewPlan`。一个 `Mount` 用路径把一个或多个 `DirectoryRef` 组合起来。打开时只保留可读、存在提供方的来源；内容仍要在读取时校验。

| 想改变什么 | 应该改哪里 | 不会因此得到什么 |
| --- | --- | --- |
| 把 `/team` 改名为 `/weekly` | `Mount.path` | 不会改变空间或记录归属 |
| 从分类目录切成只看经历 | `DirectoryRef.locator="episode"` | 不会生成缺失的经历 |
| 合并多个空间的同名目录 | [recursive.union](./plugins/recursive-union) 和 [source.qualified](./plugins/source-qualified) | 不会扩大当前主体可读的空间 |
| 生成目录简介 | [markdown.index](./plugins/markdown-index) 或 [summary.index](./plugins/summary-index) | 不是持久摘要库，也不能为外部模型放宽留存策略 |
| 根据任务选择检索入口 | `Mount.tasks` 和本次请求的 `task` | 不授予读写权限 |

## 读路径、查内容还是写入

Python 的 `find` 按虚拟路径找文件，`search` 先取得可见引用，再调用引擎检索正文。访问 `index.md` 会根据当时的目录条目生成文档。模型生成目录介绍期间若依据失效，原页面不应继续交付。

通过视图观察新消息需要显式 `write_space`、匹配的 `sql-memory` 挂载及宿主授予的读写权限；提供精确版本白名单时，Python 视图不开放写目标。`MemoryViewVolume` 是给文件消费者的只读适配器，不提供任意文件写入。

接下来：[切换身份，运行 Python 和 Node 示例](./views#example) · [查看七个视图插件](./views#plugins) · [挂载到 BestVFS](./vfs) · [按规则注入上下文](./context)。
