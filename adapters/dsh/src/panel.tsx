import { useState, useEffect, useRef } from "react";
import {
  Button,
  Menu,
  Modal,
  IconChevronDownOutlineRegular,
  IconHubOutlineRegular,
  IconFolderOpenOutlineRegular,
} from "@deepseek-ai/dsh-client-ui-primitives/client";
import { Confirm } from "./skin.js";
import styles from "./native.css";
type Control = (body: Record<string, string>) => Promise<any>;
type Props = {
  sessionId?: string;
  control: Control;
  seat: "hero" | "row" | "input";
};
type Info = {
  presets: string[];
  localAllowed: boolean;
  registered: boolean;
  locked: boolean;
  local: boolean;
  mounts?: string[];
  preset?: string;
  active: boolean;
  reason?: string;
  network?: string;
  sync?: string;
  uncommitted?: number;
  conflicts?: number;
  backend?: string;
  permission?: string;
  last?: number;
  running?: boolean;
  retained?: boolean;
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
export function SessionPanel({ sessionId, control, seat }: Props) {
  const [info, setInfo] = useState<Info>(),
    [error, fail] = useState(""),
    [folder, setFolder] = useState("/workspace"),
    [listing, setListing] = useState<Listing>(),
    [preview, setPreview] = useState<{ text?: string; image?: string }>(),
    [busy, locking] = useState(false);
  const [open, show] = useState(false),
    [menu, setMenu] = useState(false);
  const [confirm, ask] = useState<{ message: string; run: () => void }>();
  const upload = useRef<HTMLInputElement>(null);
  const scope = "session:" + sessionId;
  const request = (op: string, extra: Record<string, string> = {}) =>
    control({ scope, op: "workspace/" + op, ...extra });
  async function reload() {
    setInfo(await request("info"));
  }
  const waiting = open && !!info?.running;
  useEffect(() => {
    if (!sessionId) return;
    let current = true;
    const update = () =>
      request("info").then(
        (value) => {
          if (current) setInfo(value);
        },
        (e) => {
          if (current) fail(e.message);
        },
      );
    void update();
    const timer = setInterval(update, waiting ? 1000 : 10000);
    return () => {
      current = false;
      clearInterval(timer);
    };
    // All three seats reflect the same owner selection immediately.
  }, [sessionId, waiting]);
  // Opening the panel can race the final checkpoint of a turn. Load once
  // the workspace is available even when the panel was already visible.
  useEffect(() => {
    if (
      !open ||
      !info?.active ||
      info.running ||
      info.local ||
      listing ||
      busy ||
      error
    )
      return;
    void act(() => list("/workspace"));
  }, [open, info, listing, busy, error]);
  useEffect(() => {
    const listener = (e: Event) => {
      if ((e as CustomEvent).detail === scope)
        void reload().catch((e) => fail(e.message));
    };
    window.addEventListener("best-sandbox-change", listener);
    return () => window.removeEventListener("best-sandbox-change", listener);
  }, [scope]);
  if (!sessionId) return null;
  async function act(fn: () => Promise<void>) {
    if (busy) return;
    locking(true);
    fail("");
    try {
      await fn();
      await reload();
      window.dispatchEvent(
        new CustomEvent("best-sandbox-change", { detail: scope }),
      );
    } catch (e) {
      fail(e instanceof Error ? e.message : "工作区请求失败");
    } finally {
      locking(false);
    }
  }
  async function list(id = folder) {
    const r = await request("list", { id });
    setFolder(id);
    setPreview(undefined);
    setListing(r);
  }
  async function file(name: string, save: boolean) {
    const id = folder + "/" + name,
      parts: Uint8Array<ArrayBuffer>[] = [];
    let n = 0,
      version = "";
    for (;;) {
      const r = await request("download", {
        id,
        text: String(n),
        revision: version,
      });
      const part = Uint8Array.from(atob(r.data), (c) => c.charCodeAt(0));
      n += part.length;
      parts.push(part);
      version = r.version;
      if (!save && r.size > 2 << 20) throw Error("超过 2 MiB，请下载后查看");
      if (n >= r.size) break;
      if (!part.length) throw Error("下载中断");
    }
    const blob = new Blob(parts);
    if (save) {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    } else if (/\.(png|jpe?g|webp|gif)$/i.test(name)) {
      const reader = new FileReader();
      reader.onload = () => setPreview({ image: String(reader.result) });
      reader.readAsDataURL(blob);
    } else setPreview({ text: (await blob.text()).slice(0, 65536) });
  }
  function action(op: string, message: string, id = "") {
    ask({
      message,
      run: () =>
        void act(async () => {
          await request(op, { id });
          await list("/workspace");
        }),
    });
  }
  const current = info?.local
    ? "DSH 本机"
    : info?.preset ||
      (info?.backend === "macos" ? "macOS 沙盒" : info?.backend) ||
      "默认沙盒";
  const state = info?.local
    ? "沿用 DSH 权限"
    : info?.running
      ? "运行中"
      : info?.active
        ? "就绪"
        : "按需启动";
  const workspace = folder === "/workspace" || folder.startsWith("/workspace/");
  function choose(key: string) {
    setMenu(false);
    if (key === "local") {
      ask({
        message:
          "此会话接下来的工具调用将使用 DSH 本机目录和原生审批，离开 BestSandbox 隔离环境。仅对受信任的任务启用。",
        run: () =>
          void act(async () => {
            await request("route", { text: "local" });
            setListing(undefined);
            setPreview(undefined);
          }),
      });
    } else
      void act(async () => {
        if (info?.local) await request("route", { text: "sandbox" });
        await request("select", {
          text: key === "default" ? "" : key.slice(7),
        });
        setListing(undefined);
        setPreview(undefined);
      });
  }
  const picker = (
    <Menu
      portal
      open={menu}
      onClose={() => setMenu(false)}
      selectedId={
        info?.local
          ? "local"
          : info?.preset
            ? "preset:" + info.preset
            : "default"
      }
      items={[
        { id: "default", label: "默认沙盒" },
        ...(info?.presets ?? []).map((v) => ({ id: "preset:" + v, label: v })),
        { id: "line", type: "separator" },
        {
          id: "local",
          label: info?.localAllowed ? "DSH 本机" : "DSH 本机（未授权）",
          disabled: !info?.localAllowed,
        },
      ]}
      onSelect={choose}
      anchor={
        <button
          className="bs-chooser"
          aria-label={"执行环境 · " + current}
          aria-haspopup="menu"
          aria-expanded={menu}
          disabled={busy || !info?.registered || info.locked}
          onClick={() => setMenu(!menu)}
        >
          <IconHubOutlineRegular size={15} />
          <span>{current}</span>
          <IconChevronDownOutlineRegular size={12} />
        </button>
      }
    />
  );
  const confirmation = confirm && (
    <Confirm
      message={confirm.message}
      close={() => ask(undefined)}
      run={() => {
        ask(undefined);
        confirm.run();
      }}
    />
  );
  if (seat === "hero")
    return (
      <>
        <style>{styles}</style>
        {picker}
        {confirmation}
        {error && <span role="alert">{error}</span>}
      </>
    );
  const openPanel = () => {
    show(true);
    setMenu(false);
    setListing(undefined);
    setPreview(undefined);
    fail("");
    setInfo(undefined);
    void reload().catch((e) => fail(e.message));
  };
  const trigger =
    seat === "row" ? (
      <div data-session-panel-row="">
        <button data-row-part="body" onClick={openPanel}>
          <span data-row-part="icon">
            <IconHubOutlineRegular size={16} />
          </span>
          <span data-row-part="content">
            {current} · {state}
          </span>
        </button>
      </div>
    ) : (
      <Button
        size="sm"
        variant="ghost"
        className="bs-workspace-trigger"
        aria-haspopup="dialog"
        aria-label={"沙盒工作区 · " + current + " · " + state}
        title={current + " · " + state}
        icon={<IconHubOutlineRegular size={16} />}
        onClick={openPanel}
      >
        {info?.local ? "DSH 本机" : "沙盒"}
      </Button>
    );
  return (
    <>
      <style>{styles}</style>
      {trigger}
      <Modal
        open={open}
        title="沙盒工作区"
        closeLabel="关闭"
        onClose={() => show(false)}
        className="bs-work"
        contentClassName="body"
      >
        <div className="line">
          {picker}
          <span>{state}</span>
        </div>
        {info?.locked && (
          <small>
            执行期间或共享工作区时不能切换环境。独立会话请先保存并释放实例。
          </small>
        )}
        {info?.local ? (
          <p>
            工具使用 DSH
            本机工作目录和原生审批。可在本机会话中请求插件管理，沙盒文件不会同步到本机。
          </p>
        ) : (
          <>
            <p>
              {
                (
                  {
                    "workspace-write": "工作区内修改",
                    "read-only": "只读",
                    "danger-full-access": "完全访问",
                  } as Record<string, string>
                )[info?.permission ?? ""]
              }{" "}
              {info?.network === "deny" ? " · 脚本网络已禁用" : ""}{" "}
              {info?.last ? " · 已保存 " + label(info.last) : ""}
            </p>
            <small>
              {info?.localAllowed
                ? "管理插件可直接打开侧栏「插件」。要用 plugin_manager，请先选择「DSH 本机」。"
                : "仅允许隔离执行。管理插件可打开侧栏「插件」。"}
            </small>
            {info?.backend === "macos" &&
              info.permission !== "danger-full-access" && (
                <small>
                  macOS
                  可能拒绝嵌套隔离。请先核对命令和执行主机，仅对可信命令使用 DSH
                  单次审批。外层沙盒继续生效。
                </small>
              )}
            {info?.retained && (
              <small>
                PTC
                变量仍在内存中。浏览和下载会保留变量，上传、恢复、清空或释放实例会清除变量。
              </small>
            )}
            {info?.reason && (
              <p role="status">
                {reasons[info.reason] ?? info.reason}。请核对最近的检查点。
              </p>
            )}
            {info?.sync && info.sync !== "committed" && (
              <p role="alert">
                写回状态 {info.sync} · 待处理 {info.uncommitted} · 冲突{" "}
                {info.conflicts}
              </p>
            )}
            <fieldset disabled={busy || info?.running || !info?.registered}>
              <div className="bar">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void act(() => list("/workspace"))}
                >
                  工作区
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void act(() => list("/"))}
                >
                  挂载目录
                </Button>
                {listing && (
                  <Button size="sm" onClick={() => void act(() => list())}>
                    刷新
                  </Button>
                )}
              </div>
              {!listing && (
                <p>
                  {info?.running
                    ? "执行结束后可浏览文件。"
                    : "打开工作区查看文件和历史版本。项目目录需要单独授权挂载。"}
                </p>
              )}
              {listing && (
                <>
                  <div className="group">
                    <div className="line">
                      <strong>{folder}</strong>
                      <small>
                        {info?.retained ? (
                          `当前目录共 ${listing.entries.length} 项`
                        ) : (
                          <>
                            {listing.stats.workspaceFiles} 个工作文件 ·{" "}
                            {bytes(listing.stats.workspaceBytes)}
                          </>
                        )}
                      </small>
                    </div>
                    <div className="bar">
                      {folder !== "/" && (
                        <Button
                          size="sm"
                          onClick={() =>
                            void act(() =>
                              list(
                                folder.slice(0, folder.lastIndexOf("/")) || "/",
                              ),
                            )
                          }
                        >
                          上一级
                        </Button>
                      )}
                      {workspace && info?.permission !== "read-only" && (
                        <>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => upload.current?.click()}
                          >
                            上传新文件
                          </Button>
                          <small>最多 128 KiB</small>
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
                                const data = new Uint8Array(
                                  await f.arrayBuffer(),
                                );
                                let binary = "";
                                for (const n of data)
                                  binary += String.fromCharCode(n);
                                await request("upload", {
                                  id: (folder + "/").slice(11) + f.name,
                                  text: btoa(binary),
                                });
                                await list();
                              });
                            }}
                          />
                        </>
                      )}
                    </div>
                    {!listing.entries.length && <p>这个目录还没有文件。</p>}
                    {listing.entries.map((e) => (
                      <div className="line" key={e.name}>
                        <Button
                          size="sm"
                          icon={
                            e.type === "directory" ? (
                              <IconFolderOpenOutlineRegular size={16} />
                            ) : undefined
                          }
                          disabled={e.type === "file" && !workspace}
                          onClick={() =>
                            void act(() =>
                              e.type === "directory"
                                ? list(
                                    (folder === "/" ? "" : folder) +
                                      "/" +
                                      e.name,
                                  )
                                : file(e.name, false),
                            )
                          }
                        >
                          {e.name}
                        </Button>
                        {e.size !== undefined && <small>{bytes(e.size)}</small>}
                        {e.type === "file" && workspace && (
                          <Button
                            size="sm"
                            onClick={() => void act(() => file(e.name, true))}
                          >
                            下载
                          </Button>
                        )}
                      </div>
                    ))}
                    {preview?.image && (
                      <img src={preview.image} alt="文件预览" />
                    )}
                    {preview?.text !== undefined && <pre>{preview.text}</pre>}
                  </div>
                  <h3>历史版本</h3>
                  {!listing.points.length && <p>暂无检查点</p>}
                  {listing.points.map((p, i) => (
                    <div className="line" key={p.version + i}>
                      <span>
                        {label(p.time)} · {p.version.slice(0, 8)}
                      </span>
                      <Button
                        size="sm"
                        disabled={info?.permission === "read-only"}
                        onClick={() =>
                          action(
                            "restore",
                            "保存当前版本并恢复所选检查点？",
                            p.version,
                          )
                        }
                      >
                        恢复
                      </Button>
                    </div>
                  ))}
                  <div className="bar">
                    {info?.permission !== "read-only" && (
                      <>
                        <Button
                          size="sm"
                          onClick={() =>
                            action("empty", "保存检查点并清空当前工作区？")
                          }
                        >
                          清空工作区
                        </Button>
                        <Button
                          size="sm"
                          onClick={() =>
                            action(
                              "erase-history",
                              "永久删除历史，仅保留当前文件？",
                            )
                          }
                        >
                          删除历史
                        </Button>
                      </>
                    )}
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={() =>
                        void act(async () => {
                          await control({
                            scope,
                            op: "release",
                            id: listing.stats.id,
                          });
                          setListing(undefined);
                          setPreview(undefined);
                        })
                      }
                    >
                      保存并释放实例
                    </Button>
                  </div>
                </>
              )}
            </fieldset>
          </>
        )}
        {error && <p role="alert">{error}</p>}
      </Modal>
      {confirmation}
    </>
  );
}
