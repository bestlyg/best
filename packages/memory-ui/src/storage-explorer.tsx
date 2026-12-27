import { useState, useEffect, useCallback, type ReactNode } from "react";
import type {
  MemoryHostClient,
  StorageEntry,
  StorageListResult,
  StorageReadResult,
  StorageRecordStatus,
} from "./model.js";

export interface MemoryStorageExplorerProps {
  host: MemoryHostClient;
  scope: string;
  onError?: (message: string) => void;
  onChanged?: () => void;
}

const STATUS_META: Record<
  StorageRecordStatus,
  { label: string; color: string; bg: string }
> = {
  active: {
    label: "有效",
    color: "var(--dsw-alias-state-success, #1a7f37)",
    bg: "rgba(26, 127, 55, 0.12)",
  },
  superseded: {
    label: "历史",
    color: "var(--dsw-alias-label-secondary, #6e7781)",
    bg: "rgba(128, 128, 128, 0.14)",
  },
  withdrawn: {
    label: "已撤回",
    color: "var(--dsw-alias-state-error, #cf222e)",
    bg: "rgba(207, 34, 46, 0.12)",
  },
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function entryIcon(entry: StorageEntry): string {
  if (entry.path === "/records") return "🗄️";
  if (entry.path === "/files") return "💾";
  if (entry.type === "directory") return "📁";
  if (entry.name.endsWith(".sqlite3")) return "🛢️";
  if (entry.category === "physical") return "📄";
  return "🧾";
}

export function MemoryStorageExplorer({
  host,
  scope,
  onError,
  onChanged,
}: MemoryStorageExplorerProps) {
  const [allSpaces, setAllSpaces] = useState(false);
  const [childrenByDir, setChildrenByDir] = useState<
    Record<string, StorageEntry[]>
  >({});
  const [metaByDir, setMetaByDir] = useState<
    Record<string, { truncated?: boolean; totalCount?: number }>
  >({});
  const [expanded, setExpanded] = useState<Record<string, boolean>>({
    "/": true,
    "/records": true,
    "/files": true,
  });
  const [selectedPath, setSelectedPath] = useState<string>(
    "/files/memory.node.sqlite3",
  );
  const [activeFile, setActiveFile] = useState<StorageReadResult | null>(null);
  const [contentMode, setContentMode] = useState<"content" | "json">("content");
  const [loadingDir, setLoadingDir] = useState<Record<string, boolean>>({});
  const [loadingFile, setLoadingFile] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);
  const [copied, setCopied] = useState(false);

  const fetchDir = useCallback(
    async (dirPath: string): Promise<StorageEntry[]> => {
      setLoadingDir((prev) => ({ ...prev, [dirPath]: true }));
      try {
        const res = (await host({
          op: "storage/list",
          scope,
          payload: JSON.stringify({ path: dirPath, allSpaces }),
        })) as StorageListResult;
        setChildrenByDir((prev) => ({ ...prev, [dirPath]: res.entries }));
        setMetaByDir((prev) => ({
          ...prev,
          [dirPath]: {
            truncated: res.truncated,
            totalCount: res.totalCount,
          },
        }));
        return res.entries;
      } catch (e) {
        onError?.(e instanceof Error ? e.message : "加载存储目录失败");
        return [];
      } finally {
        setLoadingDir((prev) => ({ ...prev, [dirPath]: false }));
      }
    },
    [host, scope, allSpaces, onError],
  );

  const openFile = useCallback(
    async (filePath: string) => {
      setSelectedPath(filePath);
      setLoadingFile(true);
      setCopied(false);
      setContentMode("content");
      try {
        const res = (await host({
          op: "storage/read",
          scope,
          payload: JSON.stringify({ path: filePath, allSpaces }),
        })) as StorageReadResult;
        setActiveFile(res);
      } catch (e) {
        onError?.(e instanceof Error ? e.message : "读取存储对象失败");
      } finally {
        setLoadingFile(false);
      }
    },
    [host, scope, allSpaces, onError],
  );

  const refreshTree = useCallback(async () => {
    setChildrenByDir({});
    const [, , fileEntries] = await Promise.all([
      fetchDir("/"),
      fetchDir("/records"),
      fetchDir("/files"),
    ]);
    await fetchDir("/records/memories");
    setExpanded({
      "/": true,
      "/records": true,
      "/records/memories": true,
      "/files": true,
    });
    const defaultTarget =
      fileEntries.find((e) => e.path === "/files/memory.node.sqlite3")?.path ??
      fileEntries.find((e) => e.type === "file")?.path;
    if (defaultTarget) {
      await openFile(defaultTarget);
    } else {
      setActiveFile(null);
    }
  }, [fetchDir, openFile]);

  useEffect(() => {
    void refreshTree();
  }, [scope, allSpaces, refreshTree]);

  const handleDirClick = async (entry: StorageEntry) => {
    const nextOpen = !expanded[entry.path];
    setExpanded((prev) => ({ ...prev, [entry.path]: nextOpen }));
    setSelectedPath(entry.path);
    if (!childrenByDir[entry.path] || nextOpen) {
      await fetchDir(entry.path);
    }
  };

  const handleJump = async (targetPath: string) => {
    // Expand parent directories along the path so selection is visible
    const parts = targetPath.split("/").filter(Boolean);
    const toExpand: Record<string, boolean> = { "/": true };
    let acc = "";
    for (let i = 0; i < parts.length - 1; i++) {
      acc += "/" + parts[i];
      toExpand[acc] = true;
      if (!childrenByDir[acc]) {
        void fetchDir(acc);
      }
    }
    setExpanded((prev) => ({ ...prev, ...toExpand }));
    await openFile(targetPath);
  };

  const handleWithdraw = async () => {
    const rec = activeFile?.record;
    if (!rec || !rec.canWithdraw) return;
    setWithdrawing(true);
    try {
      await host({
        op: "withdraw_memory",
        scope,
        payload: JSON.stringify({
          kind: rec.recordKind,
          id: rec.id,
          version: rec.version,
          tenantId: rec.tenantId,
          spaceId: rec.spaceId,
          layer: rec.layer,
          connectionId: rec.connectionId,
        }),
      });
      await refreshTree();
      onChanged?.();
    } catch (e) {
      onError?.(e instanceof Error ? e.message : "撤回失败");
    } finally {
      setWithdrawing(false);
    }
  };

  const displayedText =
    contentMode === "json" && activeFile?.rawJson
      ? activeFile.rawJson
      : activeFile?.content ?? "";

  const handleCopy = () => {
    if (!displayedText || typeof navigator === "undefined") return;
    void navigator.clipboard?.writeText(displayedText).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };

  const renderNodes = (dirPath: string, depth: number): ReactNode => {
    const entries = childrenByDir[dirPath];
    if (!entries) {
      return loadingDir[dirPath] ? (
        <div
          className="bm-tree-empty"
          style={{ paddingLeft: 12 + depth * 14 }}
        >
          加载中…
        </div>
      ) : null;
    }
    if (!entries.length) {
      return (
        <div
          className="bm-tree-empty"
          style={{ paddingLeft: 12 + depth * 14 }}
        >
          （空）
        </div>
      );
    }
    const meta = metaByDir[dirPath];
    return (
      <>
        {entries.map((entry) => {
          const isDir = entry.type === "directory";
          const isOpen = Boolean(expanded[entry.path]);
          const isSelected =
            selectedPath === entry.path || activeFile?.path === entry.path;
          const badge = entry.status ? STATUS_META[entry.status] : null;
          return (
            <div key={entry.path}>
              <button
                type="button"
                className={
                  "bm-tree-row" + (isSelected ? " bm-tree-row-active" : "")
                }
                style={{ paddingLeft: 10 + depth * 14 }}
                title={
                  entry.description
                    ? `${entry.path} — ${entry.description}`
                    : entry.path
                }
                onClick={() =>
                  isDir
                    ? void handleDirClick(entry)
                    : void openFile(entry.path)
                }
              >
                <span className="bm-tree-caret">
                  {isDir ? (isOpen ? "▾" : "▸") : ""}
                </span>
                <span className="bm-tree-icon">{entryIcon(entry)}</span>
                <span className="bm-tree-name">{entry.name}</span>
                {badge ? (
                  <span
                    className="bm-status-pill"
                    style={{
                      color: badge.color,
                      background: badge.bg,
                    }}
                  >
                    {badge.label}
                  </span>
                ) : isDir && typeof entry.count === "number" ? (
                  <span className="bm-tree-count">{entry.count}</span>
                ) : typeof entry.bytes === "number" ? (
                  <span className="bm-tree-count">
                    {formatBytes(entry.bytes)}
                  </span>
                ) : null}
              </button>
              {isDir && isOpen ? renderNodes(entry.path, depth + 1) : null}
            </div>
          );
        })}
        {meta?.truncated ? (
          <div
            className="bm-tree-empty"
            style={{ paddingLeft: 12 + depth * 14 }}
          >
            已显示最新 {entries.length} / 共 {meta.totalCount} 项
          </div>
        ) : null}
      </>
    );
  };

  const rec = activeFile?.record;
  const recBadge = rec ? STATUS_META[rec.status] : null;

  return (
    <div
      className="bm-explorer bm-storage-explorer"
      style={{
        display: "grid",
        gridTemplateColumns: "minmax(250px, 320px) minmax(0, 1fr)",
        gridTemplateRows: "minmax(0, 1fr)",
        height: 580,
        minWidth: 0,
        boxSizing: "border-box",
        border: "0.5px solid var(--dsw-alias-border-l2, #d0d7de)",
        borderRadius: 10,
        overflow: "hidden",
        background: "var(--dsw-alias-bg-module-platform, transparent)",
      }}
    >
      <div
        className="bm-explorer-tree"
        style={{
          display: "flex",
          flexDirection: "column",
          minWidth: 0,
          minHeight: 0,
          height: "100%",
          overflow: "hidden",
          borderRight: "0.5px solid var(--dsw-alias-border-l2, #d0d7de)",
        }}
      >
        <div
          className="bm-explorer-bar"
          style={{
            flex: "none",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 6,
            padding: "8px 10px",
            borderBottom: "0.5px solid var(--dsw-alias-border-l2, #d0d7de)",
            fontSize: 12,
          }}
        >
          <strong>真实存储树</strong>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <button
              type="button"
              className={
                "bm-tree-action" + (allSpaces ? " bm-tree-action-active" : "")
              }
              title="切换查看当前所选空间或数据库中的全部空间"
              onClick={() => setAllSpaces((v) => !v)}
            >
              {allSpaces ? "全部空间" : "当前空间"}
            </button>
            <button
              type="button"
              className="bm-tree-action"
              onClick={() => void refreshTree()}
            >
              刷新
            </button>
          </div>
        </div>
        <div
          className="bm-explorer-tree-body"
          style={{
            flex: "1 1 0",
            minWidth: 0,
            minHeight: 0,
            overflow: "auto",
            overscrollBehavior: "contain",
            scrollbarGutter: "stable",
            padding: "6px 4px",
          }}
        >
          <button
            type="button"
            className={
              "bm-tree-row" + (selectedPath === "/" ? " bm-tree-row-active" : "")
            }
            style={{ paddingLeft: 6 }}
            onClick={() =>
              setExpanded((prev) => ({ ...prev, "/": !prev["/"] }))
            }
          >
            <span className="bm-tree-caret">{expanded["/"] ? "▾" : "▸"}</span>
            <span className="bm-tree-icon">💽</span>
            <span className="bm-tree-name">/（宿主存储根）</span>
          </button>
          {expanded["/"] ? renderNodes("/", 1) : null}
        </div>
      </div>

      <div
        className="bm-explorer-preview"
        style={{
          display: "flex",
          flexDirection: "column",
          minWidth: 0,
          minHeight: 0,
          height: "100%",
          overflow: "hidden",
        }}
      >
        <div
          className="bm-explorer-bar"
          style={{
            flex: "none",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 8,
            padding: "8px 12px",
            borderBottom: "0.5px solid var(--dsw-alias-border-l2, #d0d7de)",
            fontSize: 12,
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              minWidth: 0,
            }}
          >
            {recBadge ? (
              <span
                className="bm-status-pill"
                style={{
                  color: recBadge.color,
                  background: recBadge.bg,
                }}
              >
                {recBadge.label}
              </span>
            ) : null}
            <code
              style={{
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
              title={activeFile?.diskPath ?? activeFile?.path}
            >
              {activeFile?.path ?? "未选择存储对象"}
            </code>
          </div>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              flexShrink: 0,
            }}
          >
            {activeFile ? (
              <span style={{ color: "var(--dsw-alias-label-secondary)" }}>
                {formatBytes(activeFile.bytes)}
              </span>
            ) : null}
            {activeFile?.rawJson ? (
              <button
                type="button"
                className={
                  "bm-tree-action" +
                  (contentMode === "json" ? " bm-tree-action-active" : "")
                }
                onClick={() =>
                  setContentMode((m) => (m === "json" ? "content" : "json"))
                }
              >
                {contentMode === "json" ? "看正文" : "原始 JSON"}
              </button>
            ) : null}
            {rec?.canWithdraw ? (
              <button
                type="button"
                className="bm-tree-action"
                disabled={withdrawing}
                onClick={() => void handleWithdraw()}
              >
                {withdrawing ? "撤回中…" : "撤回"}
              </button>
            ) : null}
            {activeFile ? (
              <button
                type="button"
                className="bm-tree-action"
                onClick={handleCopy}
              >
                {copied ? "已复制" : "复制"}
              </button>
            ) : null}
          </div>
        </div>

        <div
          style={{
            flex: "1 1 0",
            minWidth: 0,
            minHeight: 0,
            overflow: "auto",
            overscrollBehavior: "contain",
            scrollbarGutter: "stable",
            display: "flex",
            flexDirection: "column",
          }}
        >
          {loadingFile ? (
            <div style={{ padding: 14, fontSize: 12 }}>读取存储对象中…</div>
          ) : !activeFile ? (
            <div
              style={{
                padding: 14,
                fontSize: 12,
                color: "var(--dsw-alias-label-secondary)",
              }}
            >
              点击左侧「records」查看 SQLite
              版本记录与完整结构化元数据（含已撤回记录与证据链），或点击「files」查看真实落盘的数据库与{" "}
              <code>bodies/</code> 不可变正文文件。
            </div>
          ) : (
            <>
              {activeFile.diskPath ? (
                <div className="bm-meta-strip">
                  <span>磁盘位置：</span>
                  <code>{activeFile.diskPath}</code>
                  {activeFile.modifiedAt ? (
                    <span>
                      {" "}
                      · 更新于 {activeFile.modifiedAt.slice(0, 19).replace("T", " ")}
                    </span>
                  ) : null}
                </div>
              ) : null}

              {rec ? (
                <div className="bm-meta-panel">
                  <div className="bm-meta-grid">
                    <div>
                      <span>空间</span>
                      <code>
                        {rec.tenantId}/{rec.spaceId}
                      </code>
                    </div>
                    <div>
                      <span>类型 / 层</span>
                      <code>
                        {rec.recordKind} · {rec.layer}
                      </code>
                    </div>
                    <div>
                      <span>ID & 版本</span>
                      <code>
                        {rec.id} @ v{String(rec.version)} (seq #{rec.seq})
                      </code>
                    </div>
                    <div>
                      <span>发言人 / 主体</span>
                      <code>
                        {rec.speaker}
                        {rec.subject && rec.subject !== rec.speaker
                          ? ` → ${rec.subject}`
                          : ""}
                      </code>
                    </div>
                    {rec.occurredAt || rec.recordedAt ? (
                      <div>
                        <span>发生 / 记录时间</span>
                        <code>
                          {rec.occurredAt || "—"} / {rec.recordedAt || "—"}
                        </code>
                      </div>
                    ) : null}
                    {rec.effectiveFrom || rec.effectiveUntil ? (
                      <div>
                        <span>有效期</span>
                        <code>
                          {rec.effectiveFrom || "∞"} ~ {rec.effectiveUntil || "∞"}
                        </code>
                      </div>
                    ) : null}
                    {rec.fileKey ? (
                      <div>
                        <span>物理正文文件 (fileKey)</span>
                        <div>
                          {rec.bodyFilePath ? (
                            <button
                              type="button"
                              className="bm-meta-link"
                              onClick={() => void handleJump(rec.bodyFilePath!)}
                            >
                              {rec.fileKey}
                            </button>
                          ) : (
                            <code>{rec.fileKey}</code>
                          )}
                        </div>
                      </div>
                    ) : null}
                    {rec.locator && Object.keys(rec.locator).length ? (
                      <div>
                        <span>定位器 (locator)</span>
                        <code>{JSON.stringify(rec.locator)}</code>
                      </div>
                    ) : null}
                  </div>

                  {rec.claims.length ? (
                    <div className="bm-meta-section">
                      <strong>结构化断言（claims · {rec.claims.length}）</strong>
                      <div className="bm-meta-list">
                        {rec.claims.map((c, idx) => (
                          <div key={idx} className="bm-meta-chip">
                            <code>
                              {c.predicate} = {JSON.stringify(c.value)}
                            </code>
                            {c.qualifiers && Object.keys(c.qualifiers).length ? (
                              <span> {JSON.stringify(c.qualifiers)}</span>
                            ) : null}
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null}

                  {rec.sources.length || rec.parents.length ? (
                    <div className="bm-meta-section">
                      <strong>
                        上游证据链（来源 {rec.sources.length} · 父记忆{" "}
                        {rec.parents.length}）
                      </strong>
                      <div className="bm-meta-list">
                        {[...rec.sources, ...rec.parents].map((link, idx) => {
                          const lb = link.status
                            ? STATUS_META[link.status]
                            : null;
                          return (
                            <div key={idx} className="bm-meta-chip">
                              {lb ? (
                                <span
                                  className="bm-status-pill"
                                  style={{
                                    color: lb.color,
                                    background: lb.bg,
                                  }}
                                >
                                  {lb.label}
                                </span>
                              ) : null}
                              {link.storagePath ? (
                                <button
                                  type="button"
                                  className="bm-meta-link"
                                  onClick={() =>
                                    void handleJump(link.storagePath!)
                                  }
                                >
                                  [{link.layer ?? link.kind}] {link.id} @ v
                                  {String(link.version)}
                                </button>
                              ) : (
                                <code>
                                  [{link.layer ?? link.kind}] {link.id} @ v
                                  {String(link.version)}
                                </code>
                              )}
                              {link.snippet ? (
                                <span> — {link.snippet}</span>
                              ) : null}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  ) : null}

                  {rec.sourceSelectors.length ? (
                    <div className="bm-meta-section">
                      <strong>
                        原文引文坐标（sourceSelectors ·{" "}
                        {rec.sourceSelectors.length}）
                      </strong>
                      <div className="bm-meta-list">
                        {rec.sourceSelectors.map((sel, idx) => (
                          <div key={idx} className="bm-meta-chip">
                            <code>
                              {sel.sourceId}@v{sel.version} [{sel.startChar}..
                              {sel.endChar}]
                            </code>
                            {sel.excerpt ? <span> 「{sel.excerpt}」</span> : null}
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null}
                </div>
              ) : null}

              {activeFile.referencedBy?.length ? (
                <div className="bm-meta-panel">
                  <div className="bm-meta-section">
                    <strong>
                      引用此对象的下游记忆（{activeFile.referencedBy.length}）
                    </strong>
                    <div className="bm-meta-list">
                      {activeFile.referencedBy.map((link, idx) => {
                        const lb = link.status ? STATUS_META[link.status] : null;
                        return (
                          <div key={idx} className="bm-meta-chip">
                            {lb ? (
                              <span
                                className="bm-status-pill"
                                style={{
                                  color: lb.color,
                                  background: lb.bg,
                                }}
                              >
                                {lb.label}
                              </span>
                            ) : null}
                            {link.storagePath ? (
                              <button
                                type="button"
                                className="bm-meta-link"
                                onClick={() =>
                                  void handleJump(link.storagePath!)
                                }
                              >
                                [{link.layer ?? link.kind}] {link.id.slice(0, 12)}{" "}
                                @ v{String(link.version)}
                              </button>
                            ) : (
                              <code>
                                [{link.layer ?? link.kind}] {link.id} @ v
                                {String(link.version)}
                              </code>
                            )}
                            {link.snippet ? (
                              <span> — {link.snippet}</span>
                            ) : null}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              ) : null}

              <pre
                className="bm-explorer-content"
                style={{
                  margin: 0,
                  padding: 12,
                  flex: "1 0 auto",
                  whiteSpace: "pre-wrap",
                  wordBreak: "break-word",
                  fontSize: 12,
                  lineHeight: "19px",
                  color: "var(--dsw-alias-label-primary)",
                }}
              >
                {displayedText || "（无正文内容）"}
              </pre>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
