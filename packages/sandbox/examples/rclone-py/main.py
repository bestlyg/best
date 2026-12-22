"""Read a pre-mounted folder or a loopback rclone S3 endpoint."""

import argparse
import asyncio
import os
from pathlib import Path

from best_sandbox import (
    DirectoryVolume,
    OpenDALVolume,
    VirtualFileSystem,
    VolumeCapabilities,
)


async def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--live", action="store_true")
    source.add_argument("--mount", type=Path)
    args = parser.parse_args()
    if args.live:
        port = int(os.environ["BEST_RCLONE_PORT"])
        if not 1 <= port <= 65535:
            parser.error("Invalid port")
        if not os.environ.get("BEST_RCLONE_KEY") or not os.environ.get(
            "BEST_RCLONE_SECRET"
        ):
            parser.error("Set BEST_RCLONE_KEY and BEST_RCLONE_SECRET")
        volume = OpenDALVolume(
            "s3",
            {
                "bucket": "reports",
                "region": "us-east-1",
                "endpoint": f"http://127.0.0.1:{port}",
                "access_key_id": os.environ["BEST_RCLONE_KEY"],
                "secret_access_key": os.environ["BEST_RCLONE_SECRET"],
            },
        )
    elif args.mount:
        volume = DirectoryVolume(args.mount.resolve(strict=True))
    else:
        volume = OpenDALVolume("memory", capabilities=VolumeCapabilities(create=True))
    fs = VirtualFileSystem({"/assets": volume})
    if not args.live and not args.mount:
        await fs.write_file("/assets/orders.csv", "orders,42")
    print(await fs.read_file("/assets/orders.csv"))


if __name__ == "__main__":
    asyncio.run(main())
