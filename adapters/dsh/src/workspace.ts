import { createHash, randomUUID } from "node:crypto";
import { mkdir, readFile, writeFile, rename, rm } from "node:fs/promises";
import { join } from "node:path";
import { Sandbox, WorkspaceHistory, DirectoryVolume, type SandboxSession, type ResourceLimits } from "best-sandbox";
import { VolumeCapabilities, type Volume } from "best-vfs";

type Point = { version: string; time: number; turn?: string };
export class Journal {
  private constructor(
    private directory: string,
    private history: WorkspaceHistory,
    private mount: `/${string}`,
    private workspace?: Volume,
  ) {}
  static async open(
    root: string,
    workspace: string,
    scope: string,
    mount: `/${string}`,
    volume?: Volume,
  ) {
    const id = createHash("sha256")
      .update(JSON.stringify([workspace, scope]))
      .digest("hex");
    const dir = join(root, "checkpoints", id);
    await mkdir(dir, { recursive: true, mode: 0o700 });
    return new Journal(
      dir,
      new WorkspaceHistory(
        new DirectoryVolume(dir, {
          capabilities: VolumeCapabilities.readWrite(),
        }),
      ),
      mount,
      volume,
    );
  }
  async list(): Promise<Point[]> {
    try {
      const items = JSON.parse(
        await readFile(join(this.directory, "index.json"), "utf8"),
      );
      if (
        !Array.isArray(items) ||
        !items.every(
          (p) =>
            typeof p.version === "string" &&
            /^[a-f0-9]{64}$/.test(p.version) &&
            Number.isFinite(p.time),
        )
      )
        throw Error("检查点索引损坏");
      return items;
    } catch (e) {
      if ((e as NodeJS.ErrnoException).code === "ENOENT") return [];
      throw e;
    }
  }
  private async record(points: Point[]) {
    const tmp = join(this.directory, randomUUID());
    try {
      await writeFile(tmp, JSON.stringify(points), { flag: "wx", mode: 0o600 });
      await rename(tmp, join(this.directory, "index.json"));
    } finally {
      await rm(tmp, { force: true });
    }
  }
  async backup(
    volume: Volume,
    turn?: string,
    limits?: ResourceLimits,
  ): Promise<string> {
    const box = Sandbox.create({ limits });
    try {
      return await this.save(
        await box.spawn({ mounts: { [this.mount]: volume } }),
        turn,
      );
    } finally {
      await box.close();
    }
  }
  async backupWorkspace() {
    if (!this.workspace) throw Error("工作区不可用");
    return this.backup(this.workspace);
  }
  async save(session: SandboxSession, turn?: string) {
    // The current policy may hide files from the session. Saving its filtered
    // view over the last complete checkpoint would silently erase those files.
    const workspace = this.workspace;
    if (
      workspace &&
      session.scope.permissions.denyRead.some(
        (p) => p === this.mount || p.startsWith(this.mount + "/"),
      )
    ) {
      return this.backup(workspace);
    }
    const version = await this.history.capture(session, this.mount);
    const points = await this.list();
    if (points[0]?.version !== version)
      await this.record([{ version, time: Date.now(), turn }, ...points]);
    return version;
  }
  async restore(session: SandboxSession, version: string) {
    if (!(await this.list()).some((p) => p.version === version))
      throw Error("检查点不属于该会话");
    await this.history.restore(session, version, {
      mount: this.mount,
      replace: true,
    });
  }
  // Restore into the private workspace before attaching the user's read-only view.
  async seed(volume: Volume, version?: string) {
    const id = version ?? (await this.list())[0]?.version;
    if (!id) return;
    const box = Sandbox.create();
    try {
      await this.restore(
        await box.spawn({ mounts: { [this.mount]: volume } }),
        id,
      );
    } finally {
      await box.close();
    }
  }
  async empty(session: SandboxSession, empty: SandboxSession) {
    await this.history.restore(
      session,
      await this.history.capture(empty, this.mount),
      { mount: this.mount, replace: true },
    );
  }
  async clear() {
    await rm(this.directory, { recursive: true, force: true });
    await mkdir(this.directory, { recursive: true, mode: 0o700 });
  }
}
