import { VirtualFileSystem } from "best-sandbox";
import { Volume } from "best-vfs";
import { Budget } from "../packages/sandbox/typescript/dist/budget.mjs";
import { DirectoryCache } from "../packages/sandbox/typescript/dist/metadata.mjs";

const folders = Number(process.argv[2]);
class Source extends Volume {
  lists = 0;
  async *iterDir(path) {
    this.lists++;
    if (!path) {
      for (let i = 0; i < folders; i++)
        yield { name: "d" + String(i).padStart(3, "0"), type: "directory" };
    } else {
      for (let i = 0; i < 1000; i++)
        yield {
          name: "f" + String(i).padStart(4, "0"),
          type: "file",
          size: 42,
        };
    }
  }
  async listDir() {
    throw Error("Unexpected materialization");
  }
  async read() {
    throw Error("Unexpected body read");
  }
}

const source = new Source();
const budget = new Budget({ volumeEntries: 110000 });
const cache = new DirectoryCache(
  new VirtualFileSystem({ "/src": source }),
  budget,
);
const todo = ["/src"];
let files = 0,
  pages = 0;
const start = performance.now();
try {
  while (todo.length) {
    const path = todo.pop();
    let offset = 0;
    while (offset !== null) {
      const page = await cache.page(path, offset, true);
      pages++;
      offset = page.next;
      for (const entry of page.entries) {
        if (entry.type === "directory") todo.push(path + "/" + entry.name);
        else files++;
      }
    }
  }
} finally {
  budget.close();
}
console.log(
  JSON.stringify({
    sdk: "node",
    files,
    pages,
    lists: source.lists,
    elapsed_ms: Math.round(performance.now() - start),
    peak_rss_mib: Math.round((process.resourceUsage().maxRSS / 1024) * 10) / 10,
  }),
);
