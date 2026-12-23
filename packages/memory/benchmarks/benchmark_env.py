"""记录评估执行主机及共同的回答运行时，使跨机器结果不能混为同环境配对。"""

from importlib.metadata import version
import platform


def execution_environment() -> dict[str, str]:
    """返回由执行机实际运行环境生成的稳定标识。"""
    return {
        "host": platform.node(),
        "system": platform.system(),
        "architecture": platform.machine(),
        "kernel": platform.release(),
        "python": platform.python_version(),
        "openai": version("openai"),
        "httpx": version("httpx"),
    }
