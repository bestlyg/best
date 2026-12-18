// Run in a fresh project containing only the packed SDK.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import {
  ArchiveVolume,
  MemoryVolume,
  SandboxConfig,
  VirtualFileSystem,
  VolumeCapabilities,
} from "best-sandbox";

const sdk = createRequire(import.meta.resolve("best-sandbox"));
for (const name of [
  "e2b",
  "opendal",
  "@opentelemetry/api",
  "koffi",
  "yauzl",
  "smol-toml",
  "fflate",
]) {
  assert.throws(() => sdk.resolve(name), {
    code: "MODULE_NOT_FOUND",
  });
}
const fs = new VirtualFileSystem({
  "/workspace": new MemoryVolume(
    {},
    { capabilities: VolumeCapabilities.readWrite() },
  ),
});
new SandboxConfig({});
await fs.writeFile("/workspace/kept", "ok");
await assert.rejects(
  SandboxConfig.fromFile("no-file.toml"),
  /pnpm add smol-toml@/,
);
await assert.rejects(fs.snapshot(), /pnpm add fflate@/);
const bytes = new Uint8Array();
await assert.rejects(fs.restore(bytes, { replace: true }), /pnpm add yauzl@/);
await assert.rejects(new ArchiveVolume(bytes).listDir(""), /pnpm add yauzl@/);
assert.equal(await fs.readFile("/workspace/kept"), "ok");
