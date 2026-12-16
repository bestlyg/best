# DSH 的 Python 执行端 · Python

用绑定到同一会话的执行函数处理两次 Bash 调用。添加 `--stdio` 后可作为 `dsh-python-ts` 的私有执行进程。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked python main.py
```

预期输出

```text
DSH Python 42
```

[使用说明](../../docs/agents/dsh.mdx) · [所有示例](../README.md)
