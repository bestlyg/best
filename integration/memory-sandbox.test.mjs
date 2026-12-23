import assert from "node:assert/strict";
import test from "node:test";
import {
  AccessContext,
  BestMemory,
  MemoryViewVolume,
  SourceRef,
  SpaceRef,
} from "best-memory";
import { Sandbox } from "best-sandbox";
import { MemoryVolume, UnionVolume, VirtualFileSystem } from "best-vfs";

test("Sandbox receives only authorized memory and host files through a normal union volume", async (t) => {
  const space = new SpaceRef("t", "private"),
    other = new SpaceRef("t", "team");
  const writer = new AccessContext(
    "t",
    "author",
    [space, other],
    [space, other],
  );
  const docs = {
    mounts: [
      {
        path: "/notes",
        sources: [space, other].map((space) => ({ space, locator: "episode" })),
      },
    ],
  };
  const app = await new BestMemory({
    preset: "advanced",
    views: { docs },
  }).start();
  t.after(() => app.close());
  for (const target of [space, other]) {
    await app.engine.observe(writer, target, [
      {
        ref: new SourceRef(target, "inline", "x", "1"),
        speaker: "user",
        text: target.spaceId,
      },
    ]);
  }
  const view = await app.openView("docs", writer.narrow([space]));
  const files = new UnionVolume({
    notes: new MemoryViewVolume(view),
    guide: new MemoryVolume({ "guide.md": "Host guide" }),
  });
  const box = Sandbox.create({
    vfs: new VirtualFileSystem({ "/context": files }),
  });
  try {
    const session = await box.spawn();
    try {
      assert.equal(
        await session.vfs.readFile("/context/guide.md"),
        "Host guide",
      );
      const entries = (await session.vfs.listDir("/context/notes")).filter(
        (e) => e.name !== "index.md",
      );
      assert.equal(entries.length, 1);
      const path = "/context/notes/" + entries[0].name;
      assert.ok((await session.vfs.readFile(path)).endsWith("\nprivate\n"));
      await assert.rejects(
        session.vfs.writeFile(path, "override"),
        /denied|read-only/i,
      );
      await app.engine.observe(writer, space, [
        {
          ref: new SourceRef(space, "inline", "x", "2"),
          speaker: "user",
          withdrawn: true,
        },
      ]);
      assert.deepEqual(
        (await session.vfs.listDir("/context/notes")).map((e) => e.name),
        ["index.md"],
      );
    } finally {
      await session.close();
    }
  } finally {
    await box.close();
  }
});
