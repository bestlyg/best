# 注入环境变量 · Python

用一次调用覆盖会话变量，检查挂载脚本和命令回调读取的值，再验证下一次调用恢复会话默认值。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked python main.py
```

预期输出

```text
once
42
once
session
```

[使用说明](../../docs/concepts/environment.mdx) · [所有示例](../README.md)
