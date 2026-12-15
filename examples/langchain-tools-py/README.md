# 直接调用 LangChain 工具 · Python

创建会话后直接调用两个工具。Bash 写入数字，Python 在同一个工作区内把它翻倍。

使用 uv 和 Python 3.11 以上版本。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked main.py
```

预期输出

```text
LangChain 42
```

[使用说明](../../docs/agents/langchain.md) · [所有示例](../README.md)
