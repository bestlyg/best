"""Check metadata callback counts and record per-process time and peak RSS."""

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

import best_sandbox as b
import best_vfs as vfs
from best_sandbox._budget import Budget
from best_sandbox._metadata import DirectoryCache


class Source(vfs.Volume):
    def __init__(self, folders):
        self.folders = folders
        self.lists = 0

    async def iterdir(self, path):
        self.lists += 1
        if not path:
            for i in range(self.folders):
                yield vfs.VolumeEntry(f"d{i:03}", "directory")
        else:
            for i in range(1000):
                yield vfs.VolumeEntry(f"f{i:04}", "file", 42)

    async def listdir(self, path):
        raise AssertionError("Unexpected materialization")

    async def read(self, path, **kwargs):
        raise AssertionError("Unexpected body read")


async def measure(folders):
    import resource

    source = Source(folders)
    budget = Budget(b.ResourceLimits(volume_entries=110_000))
    cache = DirectoryCache(b.VirtualFileSystem({"/src": source}), budget)
    todo = ["/src"]
    files = pages = 0
    start = time.perf_counter()
    try:
        while todo:
            path = todo.pop()
            offset = 0
            while offset is not None:
                page = await cache.page(path, offset, True)
                pages += 1
                offset = page["next"]
                for entry in page["entries"]:
                    if entry["type"] == "directory":
                        todo.append(f"{path}/{entry['name']}")
                    else:
                        files += 1
    finally:
        budget.close()
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(
        json.dumps(
            {
                "sdk": "python",
                "files": files,
                "pages": pages,
                "lists": source.lists,
                "elapsed_ms": round((time.perf_counter() - start) * 1000),
                "peak_rss_mib": round(
                    rss / (1024**2 if sys.platform == "darwin" else 1024), 1
                ),
            }
        )
    )


def run():
    for folders in (10, 100):
        for binary, script in (
            (sys.executable, __file__),
            ("node", Path(__file__).with_suffix(".mjs")),
        ):
            result = json.loads(subprocess.check_output([binary, script, str(folders)]))
            print(json.dumps(result), flush=True)
            expected = (folders * 1000, 1 + folders * 4, folders + 1)
            if (result["files"], result["pages"], result["lists"]) != expected:
                raise AssertionError(
                    f"Unexpected traversal counts, expected {expected}"
                )


if __name__ == "__main__":
    if sys.platform not in ("darwin", "linux"):
        raise SystemExit("Run the RSS benchmark on Linux or macOS")
    if len(sys.argv) > 1:
        asyncio.run(measure(int(sys.argv[1])))
    else:
        run()
