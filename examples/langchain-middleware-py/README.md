# LangChain 中间件与已有工具 · Python

通过完整的 Agent 循环检查原有 `bash(command)`、系统提示和审计记录，两次工具调用使用同一个沙箱工作区。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked python main.py
```

预期输出

```text
LangChain middleware 42
```

[使用说明](../../docs/agents/langchain.mdx) · [所有示例](../README.md)
