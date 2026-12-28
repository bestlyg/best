import { diagnoseBackend } from "best-sandbox/backend";
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import * as b from "best-sandbox";
import * as vfs from "best-vfs";
import {
  checkVolumeContract,
  checkBackendContract,
} from "best-sandbox/testing";
import { Budget } from "../dist/budget.mjs";
import { DirectoryCache } from "../dist/metadata.mjs";
import { StagedFiles } from "../dist/staging.mjs";
const cases = JSON.parse(
  await readFile(
    new URL("../../contracts/bridge.json", import.meta.url),
    "utf8",
  ),
);
test("extension checks work with public SDK entry points", async () => {
  await checkVolumeContract(
    new vfs.MemoryVolume(cases.input, {
      capabilities: vfs.VolumeCapabilities.readWrite(),
    }),
    { writable: true },
  );
  await assert.rejects(
    checkVolumeContract(new vfs.MemoryVolume({ wrong: "sample" })),
  );
  await checkBackendContract(
    new b.SyncBackend(async (job) => {
      const failed = job.code.includes("exit 7");
      return {
        exitCode: failed ? 7 : 0,
        files: {
          "/output/contract.txt": Buffer.from(failed ? "bad" : "ok"),
        },
      };
    }),
  );
});
test("per-execution view receives only authorized batch metadata", async () => {
  class Source extends vfs.Volume {
    calls = 0;
    views = 0;
    async listDir() {
      return [...cases.visible, cases.hidden]
        .sort()
        .map((name) => ({ name, type: "file" }));
    }
    async read() {
      assert.fail("unexpected download");
    }
    executionView() {
      this.views++;
      return this;
    }
    async metadataSizes(paths) {
      this.calls++;
      assert.deepEqual(paths, cases.visible);
      return cases.sizes;
    }
  }
  const v = new Source();
  const fs = new b.VirtualFileSystem(
    { "/src": v },
    { denyRead: ["/src/" + cases.hidden] },
  );
  for (let i = 0; i < 2; i++) {
    const budget = new Budget({});
    try {
      const cache = new DirectoryCache(fs, budget);
      for (let j = 0; j < 2; j++)
        assert.deepEqual(
          (await cache.page("/src", 0, true)).entries.map((e) => e.size),
          cases.sizes,
        );
    } finally {
      budget.close();
    }
  }
  assert.deepEqual([v.views, v.calls], [2, 2]);
  assert.equal(v.rangeMode, "whole");
});
test("shared backend cannot bypass reply budgets", async () => {
  const backend = b.SandboxBackend.create({
    name: "third-party",
    run: async () => ({ exitCode: 0 }),
    sharedSyncInput: true,
  });
  const fs = new b.VirtualFileSystem({
    "/src": new vfs.MemoryVolume(cases.input),
  });
  const stage = new StagedFiles(
    fs,
    { workspaceBytes: cases.syncBytes },
    false,
    backend.sharedSyncInput,
  );
  await stage.prepare({ src: { mode: "sync", writable: true } });
  assert.throws(
    () => stage.accept({ src: { "sample.txt": "MTIzNDU2Nzg=" } }),
    /limit/,
  );
});

test("preflight checks selected implementation and mode without invoking it", () => {
  const report = diagnoseBackend(
    new b.MicroVMBackend("test", { ssh: "/unavailable/private-name" }),
  );
  assert.deepEqual(report.missing, ["SSH client"]);
  assert.ok(
    report.manual.length && !JSON.stringify(report).includes("private-name"),
  );
  for (const volumeMode of ["sync", "fuse"]) {
    const { passed, missing } = diagnoseBackend(
      new b.LinuxSandboxBackend({ volumeMode }),
    );
    assert.equal(
      [...passed, ...missing].includes("/dev/fuse"),
      volumeMode === "fuse",
    );
  }
  const fake = b.SandboxBackend.create({
    name: "docker",
    run: async () => assert.fail(),
  });
  assert.deepEqual(diagnoseBackend(fake), {
    passed: [],
    missing: [],
    manual: ["Custom backend requirements"],
  });
});
