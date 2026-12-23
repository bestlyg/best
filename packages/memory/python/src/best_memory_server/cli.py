"""从 SDK 配置或受信宿主工厂启动单进程 HTTP 服务。"""

import argparse
from importlib import import_module
from pathlib import Path

import uvicorn

from best_memory import BestMemory

from .app import create_app
from .auth import server_registry


def main() -> None:
    """运行 best-memory serve。只有启动者能指定宿主工厂。"""
    parser = argparse.ArgumentParser(prog="best-memory")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Run the BestMemory HTTP service")
    serve.add_argument("--preset", help="SDK preset name or name@version")
    serve.add_argument("--config", type=Path, help="BestMemory TOML configuration")
    serve.add_argument("--factory", help="Trusted SDK factory as module:function")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()
    if args.factory:
        module, separator, name = args.factory.partition(":")
        if not separator or not name.isidentifier() or not all(part.isidentifier() for part in module.split(".")):
            parser.error("Expected --factory as module:function")
        factory = getattr(import_module(module), name)
        memory = factory(config_file=args.config, **({"preset": args.preset} if args.preset else {}))
        if not isinstance(memory, BestMemory):
            parser.error("The factory must return a BestMemory instance")
    else:
        memory = BestMemory(preset=args.preset, config_file=args.config, registry=server_registry())
    uvicorn.run(create_app(memory), host=args.host, port=args.port, workers=1, access_log=False)
