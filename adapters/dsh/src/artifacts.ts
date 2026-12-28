import { files as liveFiles } from "./live-view.js";
import { serial, type SandboxHost } from "./host.js";
import type { Request } from "@best-sandbox/ui/model";
import { Sandbox } from "best-sandbox";
import { MemoryVolume, validateVolumePath } from "best-vfs";
import { createHash } from "node:crypto";
const chunk = 128 * 1024;
const BACKSLASH = String.fromCharCode(92);
// Owner-only. All paths are logical. No host filesystem paths or provider URLs cross the wire.
export async function workspaceAction(
  host: SandboxHost,
  request: Request & { instanceId?: string },
) {
  const { scope, id, text, revision } = request;
  if (!scope.startsWith("session:") || scope.length <= 8)
    throw Error("缺少会话");
  const session = scope.slice(8),
    op = String(request.op);
  if (op === "workspace/open")
    return host.withSession(session, async (w) => ({ instanceId: w.stats.id }));
  if (op === "workspace/route") {
    if (text !== "local" && text !== "sandbox") throw Error("无效执行位置");
    await host.switchEnvironment(session, text === "local", id, revision);
  }
  if (op === "workspace/info" || op === "workspace/route") {
    const live = await host.live(session);
    return {
      ...host.routeInfo(session, live),
      presets: host.presets(),
      preset: host.selected(session),
      active: !!live,
      reason: host.lastReason(session),
      network: live?.session.scope.permissions.network,
      sync: live?.session.lastSync?.status,
      uncommitted: live?.session.lastSync?.pending.length,
      conflicts: live?.session.lastSync?.conflicts.length,
      backend: live?.stats.backend,
      mounts: live?.stats.mounts,
      permission: live?.policy.mode,
      retained: !!live?.guest?.workers.size,
      running:
        host.occupied(session) ||
        (!!live &&
          (live.busy > 0 ||
            (!!live.stats.running && !live.guest))),
      cwd: live?.cwd,
      privateVolume: !!live?.journal,
      privateMount: live?.privateMount,
      canUpload: !!live?.capabilities.create,
      last: (await live?.journal?.list())?.[0]?.time,
    };
  }
  if (
    ![
      "workspace/list",
      "workspace/download",
      "workspace/upload",
      "workspace/restore",
      "workspace/empty",
      "workspace/erase-history",
    ].includes(op)
  )
    throw Error("未知工作区操作");
  return host.withSession(
    session,
    async (w) => {
      const browsing = op === "workspace/list" || op === "workspace/download";
      const { cwd, writeMount, journal, privateMount } = w;
      const privateWritable =
        !!privateMount &&
        !w.session.scope.permissions.denies(privateMount) &&
        !w.session.scope.permissions.denies(privateMount, true);
      if (!browsing && op !== "workspace/upload" && (!journal || !privateMount))
        throw Error("只有会话私有卷支持历史恢复和清空");
      if (op === "workspace/upload" && !w.capabilities.create)
        throw Error("工作区只读");
      if (!browsing && op !== "workspace/upload" && !privateWritable)
        throw Error("会话私有卷只读");
      if (browsing) {
        const vfs = liveFiles(w);
        if (op === "workspace/list") {
          const path = id ?? cwd;
          if (
            path !== "/" &&
            (!path.startsWith("/") ||
              path.includes(BACKSLASH) ||
              path
                .slice(1)
                .split("/")
                .some((x) => !x || x === "." || x === ".."))
          )
            throw Error("无效目录");
          if (
            path !== "/" &&
            !w.stats.mounts.includes("/" + path.split("/")[1])
          )
            throw Error("挂载不存在");
          if (path.split("/")[1] === "dsh-runtime") throw Error("内部挂载");
          const entries = (await vfs.listDir(path, 4096))
            .filter((e) => path !== "/" || e.name !== "dsh-runtime")
            .map(({ name, type, size }) => ({ name, type, size }));
          return {
            entries,
            points: journal ? (await journal.list()).slice(0, 100) : [],
            stats: w.stats,
          };
        }
        const path = id ?? "";
        const mount = "/" + path.split("/")[1];
        if (
          !path.startsWith("/") ||
          mount === "/dsh-runtime" ||
          !w.stats.mounts.includes(mount) ||
          path.length <= mount.length + 1
        )
          throw Error("文件不存在或无权读取");
        validateVolumePath(path.slice(mount.length + 1));
        const offset = Number(text ?? "0");
        const info = await vfs.stat(path);
        if (!Number.isSafeInteger(offset) || offset < 0 || info.isDir)
          throw Error("文件已变化或超过下载上限");
        let size = info.size;
        let whole: Uint8Array | undefined;
        if (size === undefined) {
          whole = await vfs.download(path);
          size = whole.length;
        }
        if (size > 64 << 20 || offset > size)
          throw Error("文件已变化或超过下载上限");
        // Providers may expose opaque versions or only a size. Keep tokens
        // private and verify versionless multi-part downloads by content.
        let version = info.version
          ? createHash("sha256").update(info.version).digest("hex")
          : "";
        if (!version && size > chunk) {
          if (offset) {
            if (!revision || !/^sha256:[a-f0-9]{64}$/.test(revision))
              throw Error("文件已变化");
            version = revision;
          } else if (whole) {
            version =
              "sha256:" + createHash("sha256").update(whole).digest("hex");
          } else {
            const digest = createHash("sha256");
            for (let i = 0; i < size; ) {
              const part = await vfs.readRange(
                path,
                i,
                Math.min(chunk, size - i),
              );
              if (!part.length) throw Error("文件已变化");
              digest.update(part);
              i += part.length;
            }
            version = "sha256:" + digest.digest("hex");
          }
        }
        if (offset && (!version || revision !== version))
          throw Error("文件已变化");
        const bytes = whole
          ? whole.subarray(offset, Math.min(size, offset + chunk))
          : await vfs.readRange(path, offset, Math.min(chunk, size - offset));
        if (!version && bytes.length !== size) throw Error("文件已变化");
        return {
          data: Buffer.from(bytes).toString("base64"),
          size,
          version,
        };
      }
      if (w.guest && !w.busy && !host.occupied(session)) {
        if (w.guest.terminals.size)
          throw Error("请先关闭终端再修改或恢复工作区");
        await w.stop?.();
      } else if (w.stop || w.stats.running)
        throw Error("执行环境正在使用中，请等待本轮完成或关闭终端");
      return serial(w, async () => {
        const vfs = liveFiles(w);
        if (op === "workspace/upload") {
          if (!writeMount) throw Error("工作区只读");
          const path = writeMount + "/" + validateVolumePath(id ?? "");
          if (!text?.match(/^[a-zA-Z0-9+/]*={0,2}$/) && text !== "")
            throw Error("上传内容无效");
          const bytes = Buffer.from(text!, "base64");
          if (
            bytes.length > chunk ||
            (journal &&
              w.stats.workspaceBytes + bytes.length >
                (w.stats.workspaceLimit ?? 32 << 20))
          )
            throw Error("超过上传或工作区上限");
          await vfs.upload(path, bytes, { exclusive: true });
        } else if (!journal || !privateMount) throw Error("仅会话私有卷可用");
        else if (
          [
            ...w.session.scope.permissions.denyRead,
            ...w.session.scope.permissions.denyWrite,
          ].some((p) => p.startsWith(privateMount + "/"))
        ) {
          throw Error("部分工作区受保护，禁止整卷恢复或清理");
        } else if (op === "workspace/restore" && id) {
          await journal.save(w.session);
          await journal.restore(w.session, id);
        } else if (op === "workspace/empty") {
          await journal.save(w.session);
          const empty = Sandbox.create();
          try {
            await journal.empty(
              w.session,
              await empty.spawn({
                mounts: { [privateMount]: new MemoryVolume() },
              }),
            );
          } finally {
            await empty.close();
          }
        } else if (op === "workspace/erase-history") {
          await journal.clear();
        } else throw Error("未知工作区操作");
        return { version: await journal?.save(w.session) };
      });
    },
    request.instanceId,
  );
}
