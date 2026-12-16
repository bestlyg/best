# 生成第一份报告 · Python

用只读输入卷和宿主命令生成报告，再从同一个会话读取文件。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked python main.py
```

预期输出

```text
report-1
10
```

[使用说明](../../docs/guide.mdx) · [所有示例](../README.md)
