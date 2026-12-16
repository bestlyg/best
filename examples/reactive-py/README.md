# 订阅失败事件 · Python

用通用事件钩子把事件转发给 RxPY 的 `Subject`。示例故意运行 `exit 7`，验证只有这次失败进入订阅，然后释放订阅。依赖由本项目声明。

使用 uv、Python 3.11 以上版本和 Rust 1.83 以上工具链。在此目录执行下列命令，uv 会根据 `pyproject.toml` 和仓库锁文件安装本地 SDK 与示例依赖。

```sh
uv run --locked python main.py
```

预期输出

```text
reactive 1 failed
```

[使用说明](../../docs/plugins/reactive.mdx) · [所有示例](../README.md)
