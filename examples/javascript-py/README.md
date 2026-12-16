# 在沙箱中运行 JavaScript · Python

让 Bash 写入文件，Node.js ES 模块读取环境变量并计算乘积，最后用 Python 读取结果。执行机的 `PATH` 需要包含 `node`，建议使用 Node.js 24。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked python main.py
```

预期输出

```text
30
```

[使用说明](../../docs/concepts/execution.mdx#让三种语言共享文件) · [所有示例](../README.md)
