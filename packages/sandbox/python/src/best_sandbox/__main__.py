"""Run the shared instance manager in a dedicated trusted process."""

import argparse
import asyncio
import signal

from .config import SandboxConfig
from .manager import InstanceManager


async def main():
    cli = argparse.ArgumentParser(prog="python -m best_sandbox")
    cli.add_argument("action", choices=["serve"])
    cli.add_argument("--config", required=True)
    cli.add_argument("--socket", required=True)
    cli.add_argument("--max-instances", type=int, default=4)
    cli.add_argument("--max-leases", type=int, default=1)
    cli.add_argument("--idle-seconds", type=int, default=30)
    cli.add_argument("--lease-seconds", type=int, default=30)
    args = cli.parse_args()
    box = SandboxConfig.from_file(args.config).create()
    manager = InstanceManager(
        box.backend,
        args.socket,
        max_instances=args.max_instances,
        max_leases=args.max_leases,
        idle_seconds=args.idle_seconds,
        lease_seconds=args.lease_seconds,
    )
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    await manager.start()
    try:
        await stop.wait()
    finally:
        await manager.close()


if __name__ == "__main__":
    asyncio.run(main())
