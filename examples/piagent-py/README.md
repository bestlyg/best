# Pi Agent 的 bash 工具 · Python

在原有 `bash(command)` 的执行函数中转发 Pi 的调用 ID 和取消信号，核对工作区和返回内容。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked python main.py
```

预期输出

```text
Pi Agent 42
```

[使用说明](../../docs/agents/piagent.mdx) · [所有示例](../README.md)
