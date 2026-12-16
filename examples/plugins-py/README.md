# 日志和指标 · Python

把 JSON 日志插件与统计执行次数的插件放进同一个 `plugins` 列表，执行一次 `echo 42`，再用调用 ID 核对结束事件。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked python main.py
```

预期输出

```text
plugins 1 succeeded
```

[使用说明](../../docs/plugins/plugin.mdx) · [所有示例](../README.md)
