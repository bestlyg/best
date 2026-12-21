import { files as liveFiles } from "./live-view.js";
import { serial, type SandboxHost } from "./host.js";
import type { Request } from "@best-sandbox/ui/model";
import { Sandbox, validateVolumePath } from "best-sandbox";
const chunk = 128 * 1024;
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
            (!!live.stats.running && !live.guest?.workers.size))),
      last: (await live?.journal.list())?.[0]?.time,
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
      if (
        !browsing &&
        (w.policy.mode === "read-only" ||
          w.session.scope.permissions.denies("/workspace", true))
      )
        throw Error("工作区只读");
      if (
        w.guest &&
        w.guest.workers.size &&
        !w.busy &&
        !host.occupied(session)
      ) {
        if (!browsing) await w.stop?.();
      } else if (w.stop || w.stats.running)
        throw Error("执行环境正在使用中，请等待本轮完成或关闭终端");
      return serial(w, async () => {
        const vfs = liveFiles(w);
        if (op === "workspace/list") {
          const path = id ?? "/workspace";
          if (
            path !== "/" &&
            (!path.startsWith("/") ||
              path.includes("\\") ||
              path
                .slice(1)
                .split("/")
                .some((x) => !x || x === "." || x === ".."))
          )
            throw Error("无效目录");
          if (
            path !== "/" &&
            path !== "/workspace" &&
            !path.startsWith("/workspace/") &&
            path !== "/dsh-runtime" &&
            !w.stats.mounts.includes("/" + path.split("/")[1])
          )
            throw Error("挂载不存在");
          if (path.split("/")[1] === "dsh-runtime") throw Error("内部挂载");
          const entries = (await vfs.listDir(path, 4096)).filter(
            (e) => path !== "/" || e.name !== "dsh-runtime",
          );
          return {
            entries,
            points: (await w.journal.list()).slice(0, 100),
            stats: w.stats,
          };
        }
        if (op === "workspace/download") {
          const path = id ?? "";
          if (!path.startsWith("/workspace/"))
            throw Error("只允许下载工作区文件");
          validateVolumePath(path.slice(11));
          const offset = Number(text ?? "0");
          const info = await vfs.stat(path);
          if (
            !Number.isSafeInteger(offset) ||
            offset < 0 ||
            info.size === undefined ||
            info.size > 64 << 20 ||
            !info.version ||
            offset > info.size ||
            (offset && revision !== info.version)
          )
            throw Error("文件已变化或超过下载上限");
          const bytes = await vfs.readRange(
            path,
            offset,
            Math.min(chunk, info.size - offset),
          );
          return {
            data: Buffer.from(bytes).toString("base64"),
            size: info.size,
            version: info.version,
          };
        }
        if (op === "workspace/upload") {
          const path = "/workspace/" + validateVolumePath(id ?? "");
          if (!text?.match(/^[a-zA-Z0-9+/]*={0,2}$/) && text !== "")
            throw Error("上传内容无效");
          const bytes = Buffer.from(text!, "base64");
          if (
            bytes.length > chunk ||
            w.stats.workspaceBytes + bytes.length >
              (w.stats.workspaceLimit ?? 32 << 20)
          )
            throw Error("超过上传或工作区上限");
          await vfs.upload(path, bytes, { exclusive: true });
        } else if (
          [
            ...w.session.scope.permissions.denyRead,
            ...w.session.scope.permissions.denyWrite,
          ].some((p) => p.startsWith("/workspace/"))
        ) {
          throw Error("部分工作区受保护，禁止整卷恢复或清理");
        } else if (op === "workspace/restore" && id) {
          await w.journal.save(w.session);
          await w.journal.restore(w.session, id);
        } else if (op === "workspace/empty") {
          await w.journal.save(w.session);
          const empty = Sandbox.create();
          try {
            await w.journal.empty(w.session, await empty.spawn());
          } finally {
            await empty.close();
          }
        } else if (op === "workspace/erase-history") {
          await w.journal.clear();
        } else throw Error("未知工作区操作");
        return { version: await w.journal.save(w.session) };
      });
    },
    request.instanceId,
  );
}
