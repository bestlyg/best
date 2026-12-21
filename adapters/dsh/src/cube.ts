import { mkdirSync, writeFileSync, unlinkSync } from "node:fs";
import { readFile, opendir, rm } from "node:fs/promises";
import { isAbsolute, join } from "node:path";
import { createHash } from "node:crypto";
import { hostname } from "node:os";
import { checked, type CubeTemplate } from "@best-sandbox/ui/model";

const hash = (s: string) => createHash("sha256").update(s).digest("hex");
const valid = (id: string) => /^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$/.test(id);
type Lease = { id: string; pid: number; at: number };
function dead(pid: number) {
  if (!Number.isSafeInteger(pid) || pid <= 0) return false;
  try {
    process.kill(pid, 0);
    return false;
  } catch (error) {
    return (error as NodeJS.ErrnoException).code === "ESRCH";
  }
}
// Both APIs must obey the same redirect, response size and credential rules.
// Only a missing v2 route on the first request permits the native list.
export async function cubeTemplates(opts: { apiUrl: string; apiKey: string }) {
  const items: CubeTemplate[] = [];
  const signal = AbortSignal.timeout(10000);
  const root = opts.apiUrl.replace(/\/+$/, "");
  let token: string | null = null,
    native = false;
  let left = 4 * 1024 * 1024;
  for (let page = 0; page < 10; page++) {
    const query = new URLSearchParams({ limit: "100" });
    if (token) query.set("nextToken", token);
    const response = await fetch(
      root + (native ? "/templates" : "/v2/templates?" + query),
      {
        headers: { "X-API-Key": opts.apiKey },
        signal,
        redirect: "error",
      },
    );
    if (!response.ok || !response.body) {
      await response.body?.cancel();
      if (!page && !native && response.status === 404) {
        native = true;
        continue;
      }
      throw Error("Cube template request failed");
    }
    const chunks: Uint8Array[] = [];
    for await (const chunk of response.body) {
      if ((left -= chunk.byteLength) < 0)
        throw Error("Cube template list too large");
      chunks.push(chunk);
    }
    const rows: unknown = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    if (!Array.isArray(rows)) throw Error("Invalid Cube template list");
    for (const row of rows) {
      if (items.length === 1000) return { items, more: true };
      const id = row?.templateID;
      const names = (native ? row?.aliases : row?.names) ?? [];
      const safe = (v: unknown) =>
        typeof v === "string" &&
        v.length <= 256 &&
        !/[\x00-\x1f\x7f]/.test(v) &&
        !v.includes(opts.apiKey);
      if (
        !safe(id) ||
        !valid(id) ||
        !Array.isArray(names) ||
        !names.every(safe)
      )
        throw Error("Invalid Cube template");
      const item: CubeTemplate = { id, names };
      const status = native ? row.status : row.buildStatus;
      if (safe(status) && /^[a-z_]{1,32}$/i.test(status))
        item.status = status.toUpperCase();
      for (const k of ["cpuCount", "memoryMB", "diskSizeMB"] as const) {
        if (Number.isSafeInteger(row[k]) && row[k] > 0) item[k] = row[k];
      }
      items.push(item);
    }
    token = native ? null : response.headers.get("x-next-token");
    if (!token || items.length === 1000) break;
    if (token.length > 4096) throw Error("Invalid Cube page token");
  }
  return { items, more: !!token };
}

// Local, private ledger only. There is no tenant-wide list-and-delete operation.
export class CubeAdmin {
  constructor(
    private root: string,
    private base: string,
  ) {}
  private directory(endpoint: string) {
    return join(
      this.root,
      "cube",
      hash(JSON.stringify([hostname(), endpoint])),
    );
  }
  track(endpoint: string, id: string) {
    if (!valid(id)) throw Error("Invalid Cube instance ID");
    const dir = this.directory(endpoint);
    mkdirSync(dir, { recursive: true, mode: 0o700 });
    const file = join(dir, id + ".json");
    writeFileSync(
      file,
      JSON.stringify({ pid: process.pid, id, at: Date.now() }),
      { flag: "wx", mode: 0o600 },
    );
    return () => unlinkSync(file);
  }
  private async connect() {
    const cube = checked(await readFile(this.base, "utf8")).backend?.cube;
    if (!cube || !isAbsolute(cube.api_key_file)) throw Error("请先授权 Cube");
    const url = new URL(cube.endpoint);
    if (
      !["https:", "http:"].includes(url.protocol) ||
      url.username ||
      url.password ||
      url.search ||
      url.hash
    )
      throw Error("无效 Cube 地址");
    const apiKey = (await readFile(cube.api_key_file, "utf8")).trim();
    if (!apiKey) throw Error("缺少 Cube 凭据");
    return {
      client: await import("e2b"),
      opts: {
        apiKey,
        apiUrl: cube.endpoint as string,
        requestTimeoutMs: 10000,
      },
    };
  }
  /** Host-only discovery. The operator chooses which template to grant in the base file. */
  async templates() {
    return cubeTemplates((await this.connect()).opts);
  }
  /** Only recheck local leases left by a dead process. Explicit IDs are required to kill. */
  async reconcile(confirm: readonly string[] = []) {
    const { client, opts } = await this.connect(),
      dir = this.directory(opts.apiUrl);
    const pending: string[] = [],
      removed: string[] = [],
      unknown: string[] = [];
    mkdirSync(dir, { recursive: true, mode: 0o700 });
    for await (const file of await opendir(dir)) {
      const id = file.name.slice(0, -5);
      if (!file.isFile() || !file.name.endsWith(".json") || !valid(id))
        continue;
      const path = join(dir, file.name);
      try {
        const entry: Lease = JSON.parse(await readFile(path, "utf8"));
        if (
          entry.id !== id ||
          !Number.isSafeInteger(entry.at) ||
          Date.now() - entry.at < 60000 ||
          !dead(entry.pid)
        )
          continue;
        const vm = await client.Sandbox.getInfo(id, opts);
        const age = entry.at - vm.startedAt.getTime();
        if (
          vm.sandboxId !== id ||
          !Number.isFinite(age) ||
          age < -5000 ||
          age > 300000
        ) {
          unknown.push(id);
          continue;
        }
        if (!confirm.includes(id)) {
          pending.push(id);
          continue;
        }
        if (!(await client.Sandbox.kill(id, opts))) {
          unknown.push(id);
          continue;
        }
        await rm(path);
        removed.push(id);
      } catch (error) {
        if (error instanceof client.SandboxNotFoundError)
          await rm(path, { force: true });
        else unknown.push(id);
      }
    }
    return { pending, removed, unknown };
  }
}
