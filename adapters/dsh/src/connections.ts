import { createHash, randomUUID } from "node:crypto";
import { mkdir, readFile, rename, rm, writeFile } from "node:fs/promises";
import { basename, dirname, join, resolve } from "node:path";
import { cubeTemplates } from "./cube.js";
import { SandboxConfig } from "best-sandbox";
import {
  checked,
  maxSize,
  connectionFields,
  serialize,
  type BackendConnections,
  type Config,
  type Request,
} from "@best-sandbox/ui/model";

function checkEndpoint(value: string) {
  const url = typeof value === "string" && URL.parse(value);
  if (
    !url ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    (url.protocol !== "https:" &&
      !(
        url.protocol === "http:" &&
        ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)
      ))
  )
    throw Error(
      "Cube 需要不含凭据、查询参数或片段的 HTTPS 地址。本机回环地址也可使用 HTTP",
    );
}

function checkKey(key: unknown): asserts key is string {
  if (typeof key !== "string" || !/^[\x21-\x7e]{1,4096}$/.test(key))
    throw Error("请填写有效的 API Key");
}

// One private connection per backend and owner. Drafts select a backend by
// type, never by handing the host an executable or a credential file path.
export class Connections {
  readonly file: string;
  constructor(
    private directory: string,
    private native: boolean,
  ) {
    this.directory = resolve(directory);
    this.file = join(this.directory, "connections.toml");
  }

  async read(fixed: Config = {}) {
    const text = await readFile(this.file, "utf8").catch((e) => {
      if (e.code === "ENOENT") return serialize({});
      throw e;
    });
    const saved: Config = checked(text).backend ?? {};
    const revision = createHash("sha256").update(text).digest("hex");
    const view: BackendConnections = { revision, entries: {} };
    const approved: Config = {};
    for (const [kind, names] of Object.entries(connectionFields)) {
      if (Object.hasOwn(fixed, kind) || (this.native && kind === "agentenv"))
        continue;
      const settings = saved[kind];
      view.entries[kind] = null;
      if (!settings) continue;
      approved[kind] = settings;
      view.entries[kind] = Object.fromEntries(
        names
          .filter((k) => Object.hasOwn(settings, k))
          .map((k) => [k, settings[k]]),
      );
    }
    return { saved, approved, view };
  }

  // Draft discovery never reads a saved key or writes the candidate connection.
  async discover(req: Request) {
    const { view } = await this.read();
    if (!Object.hasOwn(view.entries, "cube") || req.revision !== view.revision)
      throw Error("Cube 连接不可编辑或已变化");
    if (!req.text || Buffer.byteLength(req.text) > maxSize)
      throw Error("无效草稿");
    const draft = JSON.parse(req.text);
    if (Object.keys(draft).some((k) => k !== "endpoint" && k !== "apiKey"))
      throw Error("无效草稿");
    checkEndpoint(draft.endpoint);
    checkKey(draft.apiKey);
    return cubeTemplates({ apiUrl: draft.endpoint, apiKey: draft.apiKey });
  }

  async change(
    req: Request,
    fixed?: Config,
    beforeCommit?: (release: unknown) => Promise<void>,
  ) {
    const { saved, view } = await this.read(fixed);
    const kind = req.id;
    if (!kind || !Object.hasOwn(view.entries, kind))
      throw Error("此后端由管理员管理或当前接入方式不支持");
    if (view.revision !== req.revision)
      throw Error("后端连接已变化，请重新加载");
    const previous = saved[kind];
    const oldKey = previous?.api_key_file;
    const tmp = this.file + "." + randomUUID();
    let newKey: string | undefined;
    let release: unknown;
    await mkdir(this.directory, { recursive: true, mode: 0o700 });
    try {
      if (req.op === "remove-backend") {
        if (!previous) throw Error("未找到已保存的连接");
        delete saved[kind];
      } else {
        let body: Config;
        try {
          if (!req.text || Buffer.byteLength(req.text) > maxSize) throw Error();
          body = JSON.parse(req.text);
        } catch {
          throw Error("连接信息格式错误或内容过长");
        }
        const { settings, apiKey } = body ?? {};
        release = body?.release;
        if (
          !settings ||
          Object.keys(body).some(
            (k) => k !== "settings" && k !== "apiKey" && k !== "release",
          ) ||
          typeof settings !== "object" ||
          Array.isArray(settings) ||
          Object.keys(settings).some(
            (k) => !connectionFields[kind].includes(k),
          ) ||
          Object.values(settings).some(
            (v) =>
              typeof v !== "number" &&
              (typeof v !== "string" || !v.trim() || /[\x00-\x1f]/.test(v)),
          )
        )
          throw Error("后端连接参数无效，不能自定义宿主命令和凭据路径");
        if (kind === "cube") {
          checkEndpoint(settings.endpoint);
          checkEndpoint(settings.sandbox_url);
        }
        if (kind === "cube" || kind === "e2b") {
          if (apiKey !== undefined) {
            checkKey(apiKey);
            const path = join(
              this.directory,
              "connection-" + randomUUID() + ".key",
            );
            await writeFile(path, apiKey, { flag: "wx", mode: 0o600 });
            settings.api_key_file = newKey = path;
          } else {
            if (
              !oldKey ||
              previous.endpoint !== settings.endpoint ||
              previous.sandbox_url !== settings.sandbox_url
            )
              throw Error("首次配置或更换服务地址时请填写 API Key");
            settings.api_key_file = oldKey;
          }
        } else if (apiKey !== undefined) throw Error("此后端不接受 API Key");
        const config = checked(
          serialize({ backend: { type: kind, [kind]: settings } }),
        );
        // SDK construction validates connection parameters without opening a guest.
        await (await new SandboxConfig(config).create()).close();
        saved[kind] = settings;
      }
      const next = serialize({ backend: saved });
      checked(next);
      await writeFile(tmp, next, { mode: 0o600, flag: "wx" });
      await beforeCommit?.(release);
      await rename(tmp, this.file);
    } catch (error) {
      if (newKey) await rm(newKey, { force: true });
      throw error;
    } finally {
      await rm(tmp, { force: true });
    }
    if (
      oldKey &&
      oldKey !== saved[kind]?.api_key_file &&
      dirname(oldKey) === this.directory &&
      /^connection-[a-f0-9-]{36}\.key$/.test(basename(oldKey))
    )
      await rm(oldKey, { force: true });
  }
}
