# DSH 的 Python MCP 服务 · Python

用 MCP 标准输入输出客户端自动启动并关闭本地 Python 服务，验证两次工具调用共享工作区。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked main.py
```

预期输出

```text
DSH MCP 42
```

[使用说明](../../docs/agents/dsh.md) · [所有示例](../README.md)
