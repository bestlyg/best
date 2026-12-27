# BestMemory for DeepSeek Harness

BestMemory 为 DeepSeek Harness（DSH）提供原生 TypeScript 记忆引擎（完整对齐 Python 159 个内置插件与 48 个端口），包含左侧栏「记忆配置」页面、右侧栏「记忆视图」面板、宿主私有连接管理与授权 Agent 记忆工具。

## 核心能力

- **侧边栏记忆配置**：在 DSH 左侧栏打开「记忆配置」，按「全局默认 / 工作区 / 会话」三级作用域调整预设（`default` / `recommended` / `advanced` / `unified_v2`）、召回字符预算、分块参数、自动记录与自动召回策略。
- **宿主连接与密钥隔离**：支持配置 OpenAI 兼容的语言模型、向量模型和重排模型。API Key 以 `0600` 权限单独保存在宿主私有目录（默认 `~/.best-memory/dsh/secrets/`），不进入 TOML 导出，也不向模型暴露。
- **实时召回与撤回调试**：在「记忆检索」页直接测试召回结果、手动写入观察或即时撤回某条记录，验证权限收窄与证据链失效。
- **授权 Agent 记忆工具**：默认向 Agent 注册 `memory_recall`、`memory_observe`、`memory_read`、`memory_facts`、`memory_withdraw`、`memory_status` 工具，严格遵循当前会话的空间隔离授权。

## 限制说明

- 管理配置接口仅对宿主所有者（`owner`）开放。
- 离线默认模式（`default`）无需外部模型即可运行 SQLite FTS / BM25 词法召回；启用向量或重排策略前请先在「模型连接」页配置对应接口。
