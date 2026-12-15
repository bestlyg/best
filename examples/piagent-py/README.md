# Pi Agent 工具注册 · Python

在 Pi Agent 上临时注册会话工具，核对调用 ID 和计算结果，结束时检查工具已经卸载。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked main.py
```

预期输出

```text
Pi Agent 42
```

[使用说明](../../docs/agents/piagent.md) · [所有示例](../README.md)
