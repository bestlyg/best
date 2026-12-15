# LangChain 中间件 · Python

用确定性模型跑完 Agent 循环，检查中间件注册的工具、工作区提示和执行结果。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked main.py
```

预期输出

```text
LangChain middleware 42
```

[使用说明](../../docs/agents/langchain.md) · [所有示例](../README.md)
