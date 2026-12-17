# 继承后端和会话句柄

在当前目录运行 `uv run --locked python main.py`，预期输出 `report,42`。

`CopyBackend` 为每个会话分配一个临时目录，`CopyExecution` 为每次调用创建子目录，暂存和收集完整的同步工作区。关闭会话时删除临时目录。

示例仅识别固定的文件复制请求，其他脚本会被拒绝。接入真实执行服务时，需在服务端落实隔离、权限、超时、取消与资源限制。详见[自定义后端](https://bestlyg.github.io/best-sandbox/backend/custom)。
