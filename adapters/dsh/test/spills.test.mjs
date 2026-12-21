import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import {
  mkdtemp,
  mkdir,
  rm,
  writeFile,
  symlink,
  unlink,
} from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import test from "node:test";
import { GuestSpills } from "../dist/spills.js";

test("spill handles are private, read-only, bounded, and tied to the verified formatted result", async (t) => {
  const root = await mkdtemp(join(tmpdir(), "bs-spill-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const owner = "session one";
  const dir = join(
    root,
    "session-" + createHash("sha256").update(owner).digest("hex").slice(0, 12),
  );
  await mkdir(dir, { mode: 0o700 });
  const file = join(dir, "12345678abef-preview.txt");
  const content = "line 1\r\n你好\nline 3\n";
  const save = () => writeFile(file, content, { mode: 0o600 });
  await save();
  const w = { stats: { id: "first" }, session: { scope: { limits: {} } } };
  const s = new GuestSpills();
  const notice =
    "(Omitted 9 bytes. Full formatted result stored at: " +
    file +
    ". Use read with offset/limit, or grep this path to search within it.)";
  const publish = (text = content) =>
    s.publish(owner, w, root, "preview", [{ type: "text", text }], notice);
  const footer = publish();
  assert.ok(!footer.includes(root));
  const path = footer.match(/\/dsh-runtime\/spill\/[\w-]+\.txt/)[0];
  const args = { file_path: path, offset: 2, limit: 1 };
  assert.deepEqual(await s.handle(owner, w, "read", args), {
    path,
    offset: 2,
    lines: [{ number: 2, text: "你好" }],
    totalLines: 3,
  });
  assert.equal(s.handle(owner, w, "read", { file_path: file }), undefined);
  assert.equal(s.handle(owner, w, "write", args), undefined);
  await assert.rejects(s.handle("other", w, "read", args), /当前会话/);
  await assert.rejects(
    s.handle(owner, { ...w, stats: { id: "second" } }, "read", args),
    /当前会话/,
  );
  await assert.rejects(
    s.handle(owner, w, "grep", { path: path + "/../other" }),
    /当前会话/,
  );
  await assert.rejects(s.handle(owner, w, "read", { ...args, offset: 0 }));
  assert.equal(s.publish("other", w, root, "preview", [], notice), notice);
  assert.equal(
    s.publish(owner, w, root, "preview", [], notice + "spoof"),
    notice + "spoof",
  );
  assert.equal(s.publish(owner, w, root, "not_the_tool", [], notice), notice);
  assert.match(publish("x".repeat((8 << 20) + 1)), /budget/);
  await writeFile(file, content.replace("1", "2"));
  await assert.rejects(s.handle(owner, w, "read", args), /当前会话/);
  await unlink(file);
  if (process.platform !== "win32") {
    await writeFile(join(root, "unrelated"), content, { mode: 0o600 });
    await symlink(join(root, "unrelated"), file);
    await assert.rejects(s.handle(owner, w, "read", args), /当前会话/);
    await unlink(file);
  }
  await save();
  s.clear(owner);
  await assert.rejects(s.handle(owner, w, "read", args), /当前会话/);
  for (let i = 0; i < 513; i++) publish();
  assert.equal(s.entries.size, 512);
});
