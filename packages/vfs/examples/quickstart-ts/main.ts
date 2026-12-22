import {
  MemoryVolume,
  UnionVolume,
  VirtualFileSystem,
  VolumeCapabilities,
} from "best-vfs";
const catalog = new MemoryVolume({ "docs/guide.md": "read only" });
const edits = new MemoryVolume(
  { "docs/notes.md": "draft" },
  { capabilities: VolumeCapabilities.readWrite() },
);
const merged = new UnionVolume({ catalog, edits }, { writeTarget: "edits" });
const fs = new VirtualFileSystem({ "/project": merged });
await fs.writeFile("/project/docs/result.md", "ready", { exclusive: true });
for (const path of await fs.find("/project", "**/*.md")) {
  console.log(path, await fs.readFile(path));
}
