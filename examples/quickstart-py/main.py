import asyncio

from best_vfs import MemoryVolume, UnionVolume, VirtualFileSystem, VolumeCapabilities


async def main():
    catalog = MemoryVolume({"docs/guide.md": "read only"})
    edits = MemoryVolume(
        {"docs/notes.md": "draft"}, capabilities=VolumeCapabilities.read_write()
    )
    merged = UnionVolume({"catalog": catalog, "edits": edits}, write_target="edits")
    fs = VirtualFileSystem({"/project": merged})
    await fs.write_file("/project/docs/result.md", "ready", exclusive=True)
    for path in await fs.find("/project", "**/*.md"):
        print(path, await fs.read_file(path))


if __name__ == "__main__":
    asyncio.run(main())
