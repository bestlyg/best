---
title: 脚本环境变量 · TOML
pageClass: api-reference toml-detail
---

# 脚本环境变量

[TOML 字段索引](../toml) · [加载配置](../configuration#分层加载) · [校验规则](/sandbox.schema.json)

在 `[sandbox.env]` 中自定义变量。脚本、脚本导入的模块和宿主命令可以读到调用时生效的值。只传可向脚本公开的内容。

## 字段

<!-- fields -->

| 字段与类型 | 用途与约束 |
| --- | --- |
| <a class="api-member" id="env-name" data-path="sandbox.env.*" href="#env-name"><code>sandbox.env.&#42;</code></a><br><code class="api-type">字符串</code><br><small>可选 · 默认 变量不存在</small> | 每个键代表一个变量名。名称匹配 `[A-Za-z_][A-Za-z0-9_]*`，还需避开[保留名和前缀](../concepts/environment#校验规则)。值允许空字符串，禁止 NUL。 |

<!-- /fields -->

## sandbox.toml 示例

```toml
[sandbox.env]
APP_ENV = "production"
RETRY_COUNT = "3"
EMPTY_VALUE = ""
```

## 覆盖顺序与大小

从左到右，同名变量由后者覆盖。配置文件按传入顺序合并，再应用 `config.create`、`spawn` 和单次执行的 `env`。例如本次执行传入 `RETRY_COUNT="5"`，下次执行仍读取会话的 `"3"`。数值必须加引号。

每一层都校验名称和值。合并结果最多 65,536 字节，每个变量计入键和值的 UTF-8 字节数，另加等号和结尾的两个字节。禁止以 `BEST_SANDBOX_`、`LD_`、`DYLD_` 或 `PYTHON` 开头，`PATH`、`HOME`、`NODE_OPTIONS` 等也被保留。查看[完整名单](../concepts/environment#校验规则)。
