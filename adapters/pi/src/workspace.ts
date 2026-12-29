import { createHash, randomUUID } from "node:crypto";
import { mkdir } from "node:fs/promises";
import { join, resolve } from "node:path";
import {
  getAgentDir,
  type ExtensionContext,
  type SessionStartEvent,
} from "@earendil-works/pi-coding-agent";
import { Sandbox, type SandboxSession } from "best-sandbox";
import { BestStore, StoreConflict } from "best-store";
import { VersionedVolume } from "best-store/vfs";

export const root = "/workspace";
const digest = (text: string) =>
  createHash("sha256").update(text).digest("hex");
const indexFor = (file: string) => "pi/" + digest(resolve(file));

// Only the working branch is mounted. The per-session index and the old
// branches stay on the host, so even a complete workspace rewrite is reversible.
export class Workspace {
  private readonly box: Sandbox;
  private mounted?: { session: SandboxSession; active: string };
  private constructor(
    private readonly store: BestStore,
    private readonly index: string,
  ) {
    this.box = Sandbox.create({ identity: index });
  }

  static async open(ctx: ExtensionContext, event: SessionStartEvent) {
    const file = ctx.sessionManager.getSessionFile();
    let path: string | undefined;
    if (file) {
      const dir = join(getAgentDir(), "best-sandbox", digest(resolve(ctx.cwd)));
      await mkdir(dir, { recursive: true, mode: 0o700 });
      path = join(dir, "workspace.sqlite");
    }
    const store = await BestStore.open({ path });
    const index = file ? indexFor(file) : "pi/" + randomUUID();
    let workspace: Workspace | undefined;
    try {
      workspace = new Workspace(store, index);
      const empty = await store.head();
      try {
        await store.fork(index, empty);
      } catch (err) {
        if (!(err instanceof StoreConflict)) throw err;
      }
      if ((await store.head(index)) === empty) {
        let base = empty;
        if (file && event.reason === "fork" && event.previousSessionFile) {
          const parent = indexFor(event.previousSessionFile);
          const previous = await store.head(parent);
          base = await store.head(
            (await store.read(previous, "active")).toString(),
          );
        }
        await workspace.branch(empty, base);
      }
      return workspace;
    } catch (err) {
      if (workspace) await workspace.close();
      else await store.close();
      throw err;
    }
  }

  private async branch(
    expected: string,
    base: string,
    backup?: { name: string; head: string },
  ) {
    const active = "work/" + randomUUID();
    await this.store.fork(active, base);
    try {
      await this.store.commit(this.index, expected, {
        active,
        ...(backup && { ["save-" + backup.name]: backup.head }),
      });
    } catch (err) {
      await this.store.deleteBranch(active, base);
      throw err;
    }
  }

  private async current() {
    const version = await this.store.head(this.index);
    const active = (await this.store.read(version, "active")).toString();
    return { version, active };
  }

  async connect() {
    const { active } = await this.current();
    if (this.mounted && this.mounted.active !== active) await this.disconnect();
    if (!this.mounted) {
      const session = await this.box.spawn({
        mounts: {
          [root]: new VersionedVolume(this.store, {
            branch: active,
            writable: true,
          }),
        },
      });
      this.mounted = { session, active };
    }
    return this.mounted.session;
  }

  private async disconnect() {
    const old = this.mounted;
    this.mounted = undefined;
    await old?.session.close();
  }

  async command(input: string) {
    const [op = "status", name, extra] = input.trim()
      ? input.trim().split(/\s+/)
      : [];
    const { version, active } = await this.current();
    const head = await this.store.head(active);
    const names = (await this.store.list(version))
      .map((e) => e.name)
      .filter((n) => n.startsWith("save-"))
      .map((n) => n.slice(5));
    if (op === "status" && !name)
      return [active, head, "Saved: " + (names.join(", ") || "—")].join("\n");
    if (
      !name ||
      extra ||
      !/^[A-Za-z0-9][A-Za-z0-9_-]{0,47}$/.test(name) ||
      !["save", "diff", "restore"].includes(op)
    )
      throw Error(
        "Usage: /best-workspace status | save NAME | diff NAME | restore NAME",
      );
    const key = "save-" + name;
    if (op === "save") {
      if (names.includes(name)) throw Error("Checkpoint already exists");
      await this.store.commit(this.index, version, { [key]: head });
      return "Saved " + name + " at " + head;
    }
    if (!names.includes(name)) throw Error("Unknown checkpoint");
    const base = (await this.store.read(version, key)).toString();
    if (op === "diff") return JSON.stringify(await this.store.diff(base, head));
    // Close the old guest before switching the pointer. Keep its branch intact.
    await this.disconnect();
    const backup = { name: "before-" + randomUUID(), head };
    await this.branch(version, base, backup);
    return (
      "Restored " +
      name +
      " on a new branch. Previous checkpoint: " +
      backup.name
    );
  }

  async close() {
    try {
      await this.box.close();
    } finally {
      await this.store.close();
    }
  }
}
