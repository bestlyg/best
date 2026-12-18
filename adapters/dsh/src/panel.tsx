import { useState, useEffect, useRef } from "react";
type Control = (body: Record<string, string>) => Promise<any>;
type Props = { sessionId?: string; control: Control; compact?: boolean };
type Info = {
  presets: string[];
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
};
type Listing = {
  entries: { type: string; name: string; size?: number }[];
  points: { version: string; time: number }[];
  stats: { workspaceBytes: number; workspaceFiles: number };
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
export function SessionPanel({ sessionId, control, compact }: Props) {
  const [info, setInfo] = useState<Info>(),
    [error, fail] = useState(""),
    [folder, setFolder] = useState("/workspace"),
    [listing, setListing] = useState<Listing>(),
    [preview, setPreview] = useState<{ text?: string; image?: string }>(),
    [busy, locking] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const scope = "session:" + sessionId;
  const request = (op: string, extra: Record<string, string> = {}) =>
    control({ scope, op: "workspace/" + op, ...extra });
  async function reload() {
    setInfo(await request("info"));
  }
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
    const timer = setInterval(update, 10000);
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, [sessionId]);
  if (!sessionId) return null;
  async function act(fn: () => Promise<void>) {
    if (busy) return;
    locking(true);
    fail("");
    try {
      await fn();
      await reload();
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
  function action(op: string, prompt: string, id = "") {
    if (window.confirm(prompt))
      void act(async () => {
        await request(op, { id });
        await list("/workspace");
      });
  }
  const state = info?.active ? (info.running ? "运行中" : "就绪") : "按需启动";
  const options = (
    <select
      aria-label="执行环境"
      disabled={busy || info?.active}
      value={info?.preset ?? ""}
      onChange={(e) => {
        const text = e.target.value;
        void act(async () => setInfo(await request("select", { text })));
      }}
    >
      <option value="" disabled>
        默认沙盒
      </option>
      {info?.presets.map((name) => (
        <option key={name}>{name}</option>
      ))}
    </select>
  );
  if (compact)
    return (
      <span>
        {options} {error}
      </span>
    );
  return (
    <span style={{ fontSize: 13 }}>
      <button
        onClick={() => {
          dialog.current?.showModal();
          void act(async () => {
            await reload();
            if (info?.active && !info.running) await list();
          });
        }}
      >
        ◇ {info?.backend ?? "沙盒"} · {state} ›
      </button>
      <dialog
        ref={dialog}
        aria-label="沙盒工作区"
        style={{
          margin: "0 0 0 auto",
          height: "100dvh",
          maxHeight: "100dvh",
          width: "min(480px,100vw)",
          maxWidth: "100vw",
          padding: 22,
          border: 0,
          background: "Canvas",
          color: "CanvasText",
          boxShadow: "0 0 45px #0003",
          fontSize: 14,
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <strong style={{ fontSize: 19 }}>沙盒工作区</strong>
          <button onClick={() => dialog.current?.close()}>关闭 ×</button>
        </div>
        <p>
          {options}　{info?.backend} · {state}
        </p>
        <p>
          {info?.permission}　
          {info?.last ? "已保存 " + label(info.last) : "暂无检查点"}
        </p>
        {info?.reason && (
          <p role="status">
            {reasons[info.reason]}。再次打开会创建新实例，请核对最近的检查点。
          </p>
        )}
        {info?.network === "deny" && <p>脚本网络已禁用</p>}
        {info?.sync && info.sync !== "committed" && (
          <p role="alert">
            {info.sync === "skipped" ? "本次未写回" : "本次写回未完成"} · 待处理{" "}
            {info.uncommitted} 项 · 冲突 {info.conflicts} 项
          </p>
        )}
        {error && (
          <p role="alert" style={{ color: "#db624b" }}>
            {error}
          </p>
        )}
        <fieldset
          disabled={busy || info?.running}
          style={{ border: 0, padding: 0, minWidth: 0 }}
        >
          <button onClick={() => void act(() => list("/"))}>挂载目录</button>　
          <button onClick={() => void act(() => list("/workspace"))}>
            工作区
          </button>
          　<button onClick={() => void act(() => list())}>刷新</button>
          {listing && (
            <>
              <p>
                <b>{folder}</b> · {listing.stats.workspaceFiles} 个工作文件 ·{" "}
                {bytes(listing.stats.workspaceBytes)}
              </p>
              {folder.startsWith("/workspace") && (
                <label>
                  上传新文件（≤ 128 KiB）
                  <input
                    type="file"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (!f) return;
                      e.target.value = "";
                      void act(async () => {
                        if (f.size > 131072)
                          throw Error("上传文件不能超过 128 KiB");
                        const data = new Uint8Array(await f.arrayBuffer());
                        let binary = "";
                        for (const n of data) binary += String.fromCharCode(n);
                        await request("upload", {
                          id: (folder + "/").slice(11) + f.name,
                          text: btoa(binary),
                        });
                        await list();
                      });
                    }}
                  />
                </label>
              )}
              {folder !== "/" && (
                <p>
                  <button
                    onClick={() =>
                      void act(() =>
                        list(folder.slice(0, folder.lastIndexOf("/")) || "/"),
                      )
                    }
                  >
                    ↑ 上一级
                  </button>
                </p>
              )}
              {listing.entries.map((entry) => (
                <div
                  key={entry.name}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    borderBottom: "1px solid #8883",
                    padding: "10px 0",
                  }}
                >
                  <button
                    style={{
                      flex: 1,
                      textAlign: "left",
                      overflowWrap: "anywhere",
                    }}
                    disabled={
                      entry.type === "file" && !folder.startsWith("/workspace")
                    }
                    onClick={() =>
                      void act(() =>
                        entry.type === "directory"
                          ? list(
                              (folder === "/" ? "" : folder) + "/" + entry.name,
                            )
                          : file(entry.name, false),
                      )
                    }
                  >
                    {entry.type === "directory" ? "▸ " : ""}
                    {entry.name}
                  </button>
                  {entry.size !== undefined && (
                    <small>{bytes(entry.size)}</small>
                  )}
                  {entry.type === "file" && folder.startsWith("/workspace") && (
                    <button
                      onClick={() => void act(() => file(entry.name, true))}
                    >
                      下载
                    </button>
                  )}
                </div>
              ))}
              {preview?.image && (
                <img
                  style={{ maxWidth: "100%" }}
                  src={preview.image}
                  alt="文件预览"
                />
              )}
              {preview?.text !== undefined && (
                <pre
                  style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}
                >
                  {preview.text}
                </pre>
              )}
              <h3>历史版本</h3>
              {listing.points.map((p, i) => (
                <p key={p.version + i}>
                  {label(p.time)}　<code>{p.version.slice(0, 8)}</code>　
                  <button
                    onClick={() =>
                      action(
                        "restore",
                        "保存当前版本并恢复所选检查点？",
                        p.version,
                      )
                    }
                  >
                    恢复
                  </button>
                </p>
              ))}
              <hr />
              <p>
                <button
                  onClick={() =>
                    action("empty", "保存检查点并清空当前工作区？")
                  }
                >
                  清空工作区
                </button>
                　
                <button
                  onClick={() =>
                    action("erase-history", "永久删除历史，仅保留当前文件？")
                  }
                >
                  删除历史
                </button>
              </p>
              <button
                onClick={() =>
                  void act(async () => {
                    await control({
                      scope,
                      op: "release",
                      id: (listing.stats as { id?: string }).id!,
                    });
                    setListing(undefined);
                    setPreview(undefined);
                  })
                }
              >
                保存并释放实例
              </button>
            </>
          )}
        </fieldset>
      </dialog>
    </span>
  );
}
