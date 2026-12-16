# 用 Pydantic 校验命令输入与输出

在本目录运行 `uv run --locked python main.py`。项目使用 Pydantic v2。需要 Python 3.11 以上和本地 Runner 的[构建环境](../README.md)。

脚本使用 `quote --quantity 2` 调用命令。数量为 2 时输出总价 42，数量为 0 时返回退出码 2，回调不会执行。参见[命令校验](../../docs/plugins/command.mdx)。
