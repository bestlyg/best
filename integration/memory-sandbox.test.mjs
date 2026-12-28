import assert from "node:assert/strict";
import test from "node:test";
import {
  AccessContext,
  BestMemory,
  MemoryRef,
  MemoryView,
  VolumeMemoryFileStore,
  assembleContext,
  setDeliveryMode,
  MemoryViewVolume,
  SourceRef,
  SpaceRef,
} from "best-memory";
import { Sandbox, SyncBackend } from "best-sandbox";
import { MemoryVolume, UnionVolume, VirtualFileSystem, VolumeCapabilities } from "best-vfs";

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

test("prompt links, mounted files and scoped facts use the same references", async () => {
  let reads = 0;
  class CountedBodies extends VolumeMemoryFileStore {
    async read(...args) {
      reads++;
      return super.read(...args);
    }
  }
  const files = new CountedBodies(new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() }));
  await using app = await new BestMemory({ files }).start();
  const spaces = [new SpaceRef("demo", "team"), new SpaceRef("demo", "personal")];
  const scope = new AccessContext("demo", "owner", spaces, spaces);
  for (const [i, space] of spaces.entries()) {
    const source = new SourceRef(space, "inline", "handbook", "1");
    await app.engine.observe(scope, space, [{ref: source, speaker: "user", text: "Current handbook"}]);
    for (const [layer, id] of [["fact", "note"], ["knowledge", "guide"]]) {
      await app.engine.publish(scope, {
        operationId: id, expectedVersion: 0, record: {
          ref: new MemoryRef(space, id, 1), layer, title: "Handbook",
          subject: "team", speaker: "user", content: "Source " + i, sources: [source],
          ...(layer === "fact" && { claims: [{ predicate: "handbook", value: "Source " + i }] }),
        },
      });
    }
  }
  const view = new MemoryView(app.engine, scope, {
    mounts: [{ path: "/", sources: spaces.map((space) => ({ space })) }],
  });
  const request = {requestId: "demo-request", query: "handbook"};
  const context = await assembleContext({engine: app.engine, scope, view, request});
  assert.equal(context.alwaysOn.length, 2);
  assert.equal(context.indexEntries.length, 2);
  const backend = new SyncBackend(async (job) => {
    for (const entry of context.indexEntries)
      assert.match(Buffer.from(job.files[entry.viewPath]).toString(),
        new RegExp("Source " + spaces.findIndex((space) => space.spaceId === entry.ref.space.spaceId)));
    return { exitCode: 0 };
  });
  await using box = Sandbox.create({ backend, mounts: {"/memory": new MemoryViewVolume(view)} });
  await using session = await box.spawn();
  await session.bash("job");
  setDeliveryMode(app.engine, scope, { space: spaces[0], mode: "hidden", authority: "manual",
    targetKind: "memory", targetId: "guide", reason: "test" });
  assert.equal((await view.references("/knowledge")).length, 1);
  await app.engine.observe(scope, spaces[1], [
    { ref: new SourceRef(spaces[1], "inline", "handbook", "2"), speaker: "user", withdrawn: true },
  ]);
  assert.deepEqual(await view.references("/knowledge"), []);
  assert.equal((await assembleContext({engine: app.engine, scope, view, request})).indexEntries.length, 0);
  assert.ok(reads > 0);
});

test("preparing a memory mount reads each immutable body a bounded number of times", async () => {
  const counters = [];
  for (const count of [20, 40]) {
    let reads = 0;
    class CountedStore extends VolumeMemoryFileStore {
      async read(...args) {
        reads++;
        return super.read(...args);
      }
    }
    const files = new CountedStore(new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() }));
    await using app = await new BestMemory({ files, layers: [{ id: "notes" }] }).start();
    const space = new SpaceRef("demo", "test");
    const access = new AccessContext("demo", "reader", [space], [space]);
    const source = new SourceRef(space, "inline", "source", "1");
    await app.engine.observe(access, space, [{ ref: source, text: "source", speaker: "user" }]);
    for (let i = 0; i < count; i++) {
      await app.engine.publish(access, { operationId: String(i), expectedVersion: 0, record: {
        ref: new MemoryRef(space, "note-" + i, 1), layer: "notes", title: "Note " + i,
        subject: "demo", speaker: "user", content: "Body " + i, sources: [source],
      } });
    }
    const view = new MemoryView(app.engine, access, {
      mounts: [{ path: "/notes", sources: [{ space, locator: "notes" }] }],
    });
    const backend = new SyncBackend(async (job) => {
      assert.equal(Object.keys(job.files).filter((file) => file.startsWith("/memory/notes/") &&
        !file.endsWith("/index.md")).length, count);
      return { exitCode: 0 };
    });
    await using box = Sandbox.create({ backend, mounts: { "/memory": new MemoryViewVolume(view) } });
    await using session = await box.spawn();
    reads = 0;
    await session.bash("job");
    assert.ok(reads <= count * 6, `\${reads} reads for \${count} bodies`);
    counters.push(reads);
  }
  assert.ok(counters[1] <= counters[0] * 2.2);
});
