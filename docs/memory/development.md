# 二次开发与测试

以「让批准版规则优先」为例。先用两条原消息复现顺序问题，再在应用层注入[自定义 Ranker](./extensions)。只有现有接口表达不了需求时，才考虑修改引擎契约。这样可以把排序变化与存储、授权变更分开验证。

## 本地准备

在仓库根目录使用 Python 3.12、Node.js 24 和仓库指定版本的 pnpm。安装与构建后，先确认两个离线示例都输出 `Project aurora`。

```sh
uv sync --locked
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build:memory
pnpm run examples:memory
```

## 按改动找测试 {#tests}

修改 Python 内置插件、配置模型或预设后，在根目录执行 `pnpm run docs:memory`。生成器从 `builtin_registry()` 提取实现、抽象成员和参数，并解析预设绑定。新增端口要在 `scripts/memory_reference.py` 补充中文职责和分组。`docs:dev` 和 `docs:build` 启动前自动生成目录数据及单插件参考页，不要手工编辑生成目录。`docs:test` 在桌面和手机宽度检查页面覆盖、参数名和交互。

| 改动 | 优先检查的测试 | 最小反例 |
| --- | --- | --- |
| 来源更新、撤回与偏移 | Python `test_engine.py`、Node `engine.test.mjs` | 重放同一事件、并发更正、撤回后回读父记录 |
| 预设和装配 | `test_configuration.py`、`test_presets.py`、`config.test.mjs` | 缺少模型、循环依赖、配置覆盖遗留旧参数 |
| 记忆演化与召回策略 | `test_evolution.py`、`test_paired_utility.py`、`plugins.test.mjs` | 新旧值互相矛盾，排序时撤回，超出预算 |
| HTTP 接入 | `test_server.py`、`server.test.mjs`、`test_memory_http.py` | 未认证、跨空间读取、空选择、恢复版本冲突 |
| 文件与索引互操作 | `test_memory_vfs.py`、`test_memory_retrieval.py` | 正文摘要不符、撤回后列目录、分块和排序错位 |

测试目录：[Python](https://github.com/bestlyg/best/tree/main/packages/memory/python/tests) · [Node](https://github.com/bestlyg/best/tree/main/packages/memory/typescript/test) · [跨端与跨包](https://github.com/bestlyg/best/tree/main/packages/memory/integration)

例如只排查重排示例和检索一致性，可先运行：

```sh
uv run --locked pytest -q integration/test_llms.py -k extensions
uv run --locked pytest -q packages/memory/integration/test_memory_retrieval.py
node --test packages/memory/typescript/test/plugins.test.mjs
```

修改 TypeScript 源码后先重新构建，再直接运行 Node 或跨端测试。提交前核对两端和完整示例：

```sh
pnpm run test:memory
pnpm run test:memory:integration
pnpm run examples:memory
```

## 怎样证明新策略有用

1. **写确定性用例**。两条都含 `ledger` 的记录分别标为草稿和批准版。先断言优先级，再把白名单缩到仅草稿，确认新排序不会把另一条带回来。
2. **验证故障路径**。覆盖空候选、极小预算、重复引用、模型超时，以及外部回调等待期间发生撤回。对空结果与拒绝访问分别断言。
3. **检查是否真的触发**。用 `describe()` 和[跟踪信息](./events)确认实际绑定、候选顺序与最终正文。若两套配置交付相同正文，单次回答差异不能直接归因于重排。
4. **再做质量评估**。按[基准说明](./benchmarks)固定公开开发题单和模型，每次只替换一个组件。报告新增正确、退化、持平、无效原因与延迟。不要把针对单一任务的实验直接设为全局默认。

通用能力变更要同步两端的公开类型和[共享用例](https://github.com/bestlyg/best/tree/main/packages/memory/contracts)。Python 独立研究策略要注明适用版本和验证范围，不用跨语言代理伪造两端支持。修改文档里的完整程序后，运行 `uv run --locked pytest -q integration/test_llms.py`。
