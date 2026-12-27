import { useEffect, useRef, useState, type ReactNode } from "react";
import type { UseSidebarRightTabInfo } from "@deepseek-ai/dsh-client-ui-sidebar-right/client";
import type {
  FileTreeInput,
  TreeEntry,
} from "@deepseek-ai/dsh-client-ui-sidebar-files/client";
import {
  Button,
  Tooltip,
  PathLabel,
  IconFolderOpenOutlineRegular,
  IconChevronLeftOutlineRegular,
  IconRefreshOutlineRegular,
  IconClockOutlineRegular,
  IconUploadOutlineRegular,
  IconDownloadOutlineRegular,
} from "@deepseek-ai/dsh-client-ui-primitives/client";
import { Confirm } from "./skin.js";
import { useSession, hostLabel, type Control, type Info } from "./panel.js";
import styles from "./native.css";

export type WorkspaceProps = {
  sessionId: string;
  useTabInfo: UseSidebarRightTabInfo;
  renderFactorySlot: (
    name: "sidebar.files.tree",
    input: FileTreeInput,
    options: { fallback: ReactNode },
  ) => ReactNode;
};
const treeOptions = { fallback: <p role="alert">请启用 DSH 文件侧栏组件。</p> };
type View = "files" | "mounts" | "history";
type Preview = {
  path: string;
  text?: string;
  image?: string;
  truncated?: boolean;
};
type Listing = {
  entries: { type: string; name: string; size?: number }[];
  points: { version: string; time: number }[];
  stats: { id: string; workspaceBytes: number; workspaceFiles: number };
};
const reasons: Record<string, string> = {
  identity_changed: "身份已切换",
  configuration_changed: "配置已变更",
  permission_revoked: "访问权限已撤销",
  instance_expired: "会话已过期",
  instance_reclaimed: "实例已回收",
  connection_lost: "连接已中断",
};
const bytes = (n: number) =>
  n < 1024
    ? n + " B"
    : n < 1 << 20
      ? (n / 1024).toFixed(1) + " KiB"
      : (n / 1048576).toFixed(1) + " MiB";
const label = (t: number) => new Date(t).toLocaleString();

function Tool({
  title,
  onClick,
  children,
  disabled,
}: {
  title: string;
  onClick: () => void;
  children: ReactNode;
  disabled?: boolean;
}) {
  return (
    <Tooltip label={title} side="bottom" delayMs={500}>
      <button
        type="button"
        className="bs-tool"
        aria-label={title}
        disabled={disabled}
        onClick={onClick}
      >
        {children}
      </button>
    </Tooltip>
  );
}

export function WorkspaceTab({
  sessionId,
  control,
  useTabInfo,
  renderFactorySlot,
}: WorkspaceProps & { control: Control }) {
  const { tab } = useTabInfo();
  const session = useSession(sessionId, control, tab.visible);
  const { info, busy, error, act, request } = session;
  useEffect(() => {
    if (info?.local) tab.actions.close();
  }, [info?.local, tab.actions]);
  if (!tab.visible || info?.local) return null;
  return (
    <section className="bs-work" aria-label="沙盒视图">
      <style>{styles}</style>
      {info?.registered && info.active && info.instanceId ? (
        <Files
          key={info.instanceId}
          info={info}
          session={session}
          control={control}
          actions={tab.actions}
          tree={renderFactorySlot}
        />
      ) : (
        <div className="bs-idle">
          <IconFolderOpenOutlineRegular size={28} />
          <strong>
            {info?.registered ? hostLabel(info) : "正在连接会话…"}
          </strong>
          <p>
            {info?.reason ? (reasons[info.reason] ?? info.reason) + "。" : ""}
            启动沙盒后可随时浏览已授权的挂载。
          </p>
          <Button
            size="sm"
            variant="outline"
            disabled={busy || !info?.registered}
            onClick={() =>
              void act(async () => {
                await request("open");
              }, true)
            }
          >
            {busy ? "正在打开…" : "打开工作区"}
          </Button>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}

type FilesProps = {
  info: Info;
  session: ReturnType<typeof useSession>;
  control: Control;
  actions: ReturnType<UseSidebarRightTabInfo>["tab"]["actions"];
  tree: WorkspaceProps["renderFactorySlot"];
};
function Files({ info, session, control, actions, tree }: FilesProps) {
  const { busy, act, scope, request: send } = session;
  const request = (op: string, attrs: Record<string, string> = {}) =>
    send(op, { ...attrs, instanceId: info.instanceId! });
  const upload = useRef<HTMLInputElement>(null);
  const root = info.cwd ?? "/";
  const home: View = root === "/" ? "mounts" : "files";
  const targetMount = root !== "/" ? root : info.privateMount;
  const [view, setView] = useState<View>(home);
  const [directory, setDirectory] = useState(root === "/" ? "" : root);
  const [listing, setListing] = useState<Listing>();
  const lastSeen = useRef(info.last);
  const [levels, setLevels] = useState<Record<string, TreeEntry[]>>({});
  const [preview, setPreview] = useState<Preview>();
  const [confirmation, ask] = useState<{ message: string; run: () => void }>();
  const mutatingDisabled = busy || !!info.running;
  const writable = info.canUpload;
  const mounts = view === "mounts";
  const history = view === "history";
  const start = mounts ? "" : root;
  const canOpenFile = (path: string) =>
    path.startsWith("/") && !path.startsWith("/dsh-runtime/");
  const canUpload =
    writable && (view === "files" || (root === "/" && mounts && !!targetMount));
  const permissions: Record<string, string> = {
    "read-only": "只读",
    "workspace-write": "工作区内修改",
    "danger-full-access": "完全访问",
  };

  async function read(path: string) {
    const listing: Listing = await request("list", { id: path || "/" });
    const rows: TreeEntry[] = listing.entries
      .filter(
        (e) => path || ("/" + e.name !== root && e.name !== "dsh-runtime"),
      )
      .map((e) => ({
        path: path + "/" + e.name,
        name: e.name,
        meta: {
          kind: e.type === "directory" ? "directory" : "file",
          size: e.size,
        },
      }));
    return { listing, rows };
  }
  async function navigate(next: View) {
    const path = next === "mounts" ? "" : root;
    const { listing, rows } = await read(path);
    setView(next);
    setPreview(undefined);
    setDirectory(path);
    setListing(listing);
    setLevels({ [path]: rows });
  }
  // A collapsed directory relinquishes its entire subtree. Expanding it
  // requests one level only, even for a large remote mount.
  function toggle({ path }: TreeEntry, expand: boolean) {
    if (busy) return;
    if (!expand) {
      setLevels(
        Object.fromEntries(
          Object.entries(levels).filter(
            ([key]) => key !== path && !key.startsWith(path + "/"),
          ),
        ),
      );
      setDirectory(path.slice(0, path.lastIndexOf("/")));
    } else
      void act(async () => {
        const { rows } = await read(path);
        setLevels({ ...levels, [path]: rows });
        setDirectory(path);
      });
  }
  async function file(path: string, download = false) {
    const name = path.slice(path.lastIndexOf("/") + 1);
    const parts: Uint8Array<ArrayBuffer>[] = [];
    let n = 0,
      version = "";
    if (!download) setPreview({ path });
    for (;;) {
      const r = await request("download", {
        id: path,
        text: String(n),
        revision: version,
      });
      if (!download && r.size > 2 << 20) {
        setPreview({ path, text: "文件超过 2 MiB，请下载后查看。" });
        return;
      }
      const part = Uint8Array.from(atob(r.data), (c) => c.charCodeAt(0));
      parts.push(part);
      version = r.version;
      n += part.length;
      if (n >= r.size) break;
      if (!part.length) throw Error("下载中断");
    }
    const blob = new Blob(parts);
    if (version.startsWith("sha256:")) {
      const hash = await crypto.subtle.digest(
        "SHA-256",
        await blob.arrayBuffer(),
      );
      const hex = Array.from(new Uint8Array(hash), (n) =>
        n.toString(16).padStart(2, "0"),
      ).join("");
      if ("sha256:" + hex !== version) throw Error("下载期间文件已变化");
    }
    if (download) {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    } else if (/\.(png|jpe?g|webp|gif)$/i.test(name)) {
      const image = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = () => reject(Error("无法读取图片"));
        reader.readAsDataURL(blob);
      });
      setPreview({ path, image });
    } else {
      const text = await blob.text();
      setPreview({
        path,
        text: text.slice(0, 65536),
        truncated: text.length > 65536,
      });
    }
  }
  function refresh() {
    if (!busy)
      void act(() => (preview ? file(preview.path) : navigate(view)));
  }
  useEffect(() => actions.bindCommands({ refresh }));
  useEffect(() => {
    if (busy || session.error || confirmation) return;
    // Follow new checkpoints in the root view. Leave a file being read or
    // a manually expanded tree in place until the owner refreshes it.
    const changed = lastSeen.current !== info.last;
    lastSeen.current = info.last;
    if (
      !listing ||
      (changed &&
        !preview &&
        !mounts &&
        Object.keys(levels).length === 1 &&
        listing.points[0]?.time !== info.last)
    )
      void act(() => navigate(view));
  }, [
    info.last,
    info.running,
    listing,
    session.error,
    busy,
    confirmation,
    preview,
    view,
  ]);
  function change(op: string, message: string, id = "") {
    ask({
      message,
      run: () =>
        void act(async () => {
          await request(op, { id });
          await navigate(op === "erase-history" ? "history" : home);
        }, true),
    });
  }
  const path =
    preview?.path ??
    (history ? "历史版本" : mounts ? directory || "挂载目录" : directory);
  const back = Boolean(preview) || view !== home;
  return (
    <>
      <header>
        {back && (
          <Tool
            title="返回工作区"
            disabled={busy}
            onClick={() =>
              preview
                ? setPreview(undefined)
                : void act(() => navigate(home))
            }
          >
            <IconChevronLeftOutlineRegular />
          </Tool>
        )}
        <PathLabel path={path} className="bs-path" />
        <Tool title="刷新" disabled={busy} onClick={refresh}>
          <IconRefreshOutlineRegular />
        </Tool>
        {preview ? (
          <Tool
            title="下载"
            disabled={busy}
            onClick={() => void act(() => file(preview.path, true))}
          >
            <IconDownloadOutlineRegular />
          </Tool>
        ) : (
          <>
            {canUpload && (
              <>
                <Tool
                  title="上传新文件"
                  disabled={mutatingDisabled || !listing}
                  onClick={() => upload.current?.click()}
                >
                  <IconUploadOutlineRegular />
                </Tool>
                <input
                  ref={upload}
                  hidden
                  type="file"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (!f) return;
                    e.target.value = "";
                    void act(async () => {
                      if (f.size > 131072)
                        throw Error("上传文件不能超过 128 KiB");
                      let binary = "";
                      for (const n of new Uint8Array(await f.arrayBuffer()))
                        binary += String.fromCharCode(n);
                      const uploadBase = targetMount ?? root;
                      const inTarget =
                        directory === uploadBase ||
                        directory.startsWith(uploadBase + "/");
                      const uploadDir = inTarget ? directory : uploadBase;
                      await request("upload", {
                        id:
                          (uploadDir + "/").slice(uploadBase.length + 1) +
                          f.name,
                        text: btoa(binary),
                      });
                      const { listing, rows } = await read(uploadDir);
                      setListing(listing);
                      setLevels({ ...levels, [uploadDir]: rows });
                    }, true);
                  }}
                />
              </>
            )}
            {!mounts && (
              <Tool
                title="挂载目录"
                disabled={busy}
                onClick={() => void act(() => navigate("mounts"))}
              >
                <IconFolderOpenOutlineRegular />
              </Tool>
            )}
            {!history && info.privateVolume && (
              <Tool
                title="历史版本"
                disabled={busy}
                onClick={() => void act(() => navigate("history"))}
              >
                <IconClockOutlineRegular />
              </Tool>
            )}
          </>
        )}
      </header>
      {info.sync && info.sync !== "committed" && (
        <p role="alert">
          写回状态 {info.sync} · 待处理 {info.uncommitted} · 冲突{" "}
          {info.conflicts}
        </p>
      )}
      {info.retained && (
        <p>浏览和下载保留 PTC 变量，修改文件或释放实例会清除变量。</p>
      )}
      <fieldset className="bs-body" aria-busy={busy} disabled={busy}>
        {preview ? (
          <>
            {preview.image && <img src={preview.image} alt={preview.path} />}
            {preview.text !== undefined && <pre>{preview.text}</pre>}
            {preview.truncated && <p>仅显示前 65,536 个字符。</p>}
          </>
        ) : history ? (
          <>
            {!listing?.points.length && <p>暂无历史版本</p>}
            {listing?.points.map((p, i) => (
              <div className="bs-version" key={p.version + i}>
                <div>
                  <time>{label(p.time)}</time>
                  <code>{p.version.slice(0, 8)}</code>
                </div>
                {writable && (
                  <Button
                    size="sm"
                    disabled={mutatingDisabled}
                    onClick={() =>
                      change(
                        "restore",
                        "保存当前版本并恢复所选检查点？",
                        p.version,
                      )
                    }
                  >
                    恢复
                  </Button>
                )}
              </div>
            ))}
          </>
        ) : listing ? (
          <>
            {tree(
              "sidebar.files.tree",
              {
                root: start,
                entries: Object.values(levels).flat(),
                expanded: Object.keys(levels),
                current: directory,
                canOpen: ({ path }) => canOpenFile(path),
                onToggle: toggle,
                onOpen: ({ path }) => {
                  if (!busy && canOpenFile(path)) void act(() => file(path));
                },
              },
              treeOptions,
            )}
          </>
        ) : (
          <p>
            {busy ? "正在读取工作区…" : "请刷新工作区。"}
          </p>
        )}
      </fieldset>
      {history && writable && (
        <div className="bs-maintain">
          <Button
            size="sm"
            disabled={mutatingDisabled}
            onClick={() => change("empty", "保存检查点并清空当前工作区？")}
          >
            清空工作区
          </Button>
          <Button
            size="sm"
            disabled={mutatingDisabled}
            onClick={() =>
              change("erase-history", "永久删除历史，仅保留当前文件？")
            }
          >
            删除历史
          </Button>
        </div>
      )}
      <footer>
        <div
          title={[
            permissions[info.permission ?? ""],
            info.network === "deny" ? "脚本网络已禁用" : "",
            info.last ? "已保存 " + label(info.last) : "",
          ]
            .filter(Boolean)
            .join(" · ")}
        >
          <span>
            {hostLabel(info)} ·{" "}
            {info.running ? "运行中" : permissions[info.permission ?? ""]}
          </span>
          {listing && (
            <span>
              {!info.privateVolume || info.retained || mounts
                ? "当前目录共 " + (levels[directory]?.length ?? 0) + " 项"
                : listing.stats.workspaceFiles +
                  " 个文件 · " +
                  bytes(listing.stats.workspaceBytes)}
            </span>
          )}
        </div>
        <Button
          size="sm"
          variant="outline"
          disabled={mutatingDisabled}
          onClick={() =>
            void act(async () => {
              await control({ scope, op: "release", id: info.instanceId! });
            }, true)
          }
        >
          保存并释放实例
        </Button>
      </footer>
      {confirmation && (
        <Confirm
          message={confirmation.message}
          close={() => ask(undefined)}
          run={() => {
            ask(undefined);
            confirmation.run();
          }}
        />
      )}
    </>
  );
}
