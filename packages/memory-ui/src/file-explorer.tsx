import { useState, useEffect, useCallback, type ReactNode } from "react";
import type {
  MemoryHostClient,
  ViewFileEntry,
  ViewListResult,
  ViewReadResult,
} from "./model.js";

export interface MemoryFileExplorerProps {
  host: MemoryHostClient;
  scope: string;
  compact?: boolean;
  fill?: boolean;
  onError?: (message: string) => void;
}

export function MemoryFileExplorer({
  host,
  scope,
  compact = false,
  fill = false,
  onError,
}: MemoryFileExplorerProps) {
  const [childrenByDir, setChildrenByDir] = useState<
    Record<string, ViewFileEntry[]>
  >({});
  const [expanded, setExpanded] = useState<Record<string, boolean>>({
    "/": true,
    "/memory": true,
  });
  const [selectedPath, setSelectedPath] = useState<string>("/memory/index.md");
  const [activeFile, setActiveFile] = useState<ViewReadResult | null>(null);
  const [loadingDir, setLoadingDir] = useState<Record<string, boolean>>({});
  const [loadingFile, setLoadingFile] = useState(false);
  const [copied, setCopied] = useState(false);

  const fetchDir = useCallback(
    async (dirPath: string): Promise<ViewFileEntry[]> => {
      setLoadingDir((prev) => ({ ...prev, [dirPath]: true }));
      try {
        const res = (await host({
          op: "view/list",
          scope,
          payload: JSON.stringify({ path: dirPath }),
        })) as ViewListResult;
        const sorted = [...res.entries].sort((a, b) => {
          if (a.type !== b.type) return a.type === "directory" ? -1 : 1;
          if (a.name === "index.md") return 1;
          if (b.name === "index.md") return -1;
          return a.name.localeCompare(b.name);
        });
        setChildrenByDir((prev) => ({ ...prev, [dirPath]: sorted }));
        return sorted;
      } catch (e) {
        onError?.(e instanceof Error ? e.message : "加载目录失败");
        return [];
      } finally {
        setLoadingDir((prev) => ({ ...prev, [dirPath]: false }));
      }
    },
    [host, scope, onError],
  );

  const openFile = useCallback(
    async (filePath: string) => {
      setSelectedPath(filePath);
      setLoadingFile(true);
      setCopied(false);
      try {
        const res = (await host({
          op: "view/read",
          scope,
          payload: JSON.stringify({ path: filePath }),
        })) as ViewReadResult;
        setActiveFile(res);
      } catch (e) {
        onError?.(e instanceof Error ? e.message : "读取文件失败");
      } finally {
        setLoadingFile(false);
      }
    },
    [host, scope, onError],
  );

  const refreshTree = useCallback(async () => {
    const rootEntries = await fetchDir("/");
    const toOpen = ["/"];
    if (rootEntries.some((e) => e.path === "/memory")) toOpen.push("/memory");
    if (rootEntries.some((e) => e.path === "/sources")) {
      void fetchDir("/sources");
    }
    const memEntries = toOpen.includes("/memory")
      ? await fetchDir("/memory")
      : [];
    setExpanded({ "/": true, "/memory": true });
    const defaultFile =
      memEntries.find((e) => e.name === "index.md")?.path ??
      rootEntries.find((e) => e.name === "index.md")?.path;
    if (defaultFile) {
      await openFile(defaultFile);
    }
  }, [fetchDir, openFile]);

  useEffect(() => {
    void refreshTree();
  }, [scope, refreshTree]);

  const handleDirClick = async (entry: ViewFileEntry) => {
    const isOpen = Boolean(expanded[entry.path]);
    const nextOpen = !isOpen;
    setExpanded((prev) => ({ ...prev, [entry.path]: nextOpen }));
    setSelectedPath(entry.path);
    let entries = childrenByDir[entry.path];
    if (!entries || nextOpen) {
      entries = await fetchDir(entry.path);
    }
    const idx = entries.find((c) => c.name === "index.md");
    if (idx) {
      await openFile(idx.path);
    }
  };

  const handleCopy = () => {
    if (!activeFile?.content || typeof navigator === "undefined") return;
    void navigator.clipboard?.writeText(activeFile.content).then(() => {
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
          （空目录）
        </div>
      );
    }
    return entries.map((entry) => {
      const isDir = entry.type === "directory";
      const isOpen = Boolean(expanded[entry.path]);
      const isSelected =
        selectedPath === entry.path || activeFile?.path === entry.path;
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
              isDir ? void handleDirClick(entry) : void openFile(entry.path)
            }
          >
            <span className="bm-tree-caret">
              {isDir ? (isOpen ? "▾" : "▸") : ""}
            </span>
            <span className="bm-tree-icon">{isDir ? "📁" : "📄"}</span>
            <span className="bm-tree-name">{entry.name}</span>
          </button>
          {isDir && isOpen ? renderNodes(entry.path, depth + 1) : null}
        </div>
      );
    });
  };

  return (
    <div
      className={
        "bm-explorer" +
        (compact ? " bm-explorer-compact" : "") +
        (fill ? " bm-explorer-fill" : "")
      }
      style={{
        display: "grid",
        gridTemplateColumns: compact
          ? "minmax(135px, 38%) minmax(0, 1fr)"
          : "minmax(220px, 270px) minmax(0, 1fr)",
        gridTemplateRows: "minmax(0, 1fr)",
        ...(fill
          ? {
              flex: "1 1 0",
              height: "100%",
              minHeight: 0,
            }
          : {
              height: compact ? 440 : 520,
            }),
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
            padding: "8px 10px",
            borderBottom: "0.5px solid var(--dsw-alias-border-l2, #d0d7de)",
            fontSize: 12,
          }}
        >
          <strong>AI 视图目录树</strong>
          <button
            type="button"
            className="bm-tree-action"
            onClick={() => void refreshTree()}
          >
            刷新
          </button>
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
            <span className="bm-tree-icon">🗂️</span>
            <span className="bm-tree-name">/（AI 只读视图根）</span>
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
          <code
            style={{
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
            }}
          >
            {activeFile?.path ?? "未选择文件"}
          </code>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexShrink: 0 }}>
            {activeFile ? (
              <span style={{ color: "var(--dsw-alias-label-secondary)" }}>
                {activeFile.bytes} B
              </span>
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
        <pre
          className="bm-explorer-content"
          style={{
            margin: 0,
            padding: 12,
            flex: "1 1 0",
            minWidth: 0,
            minHeight: 0,
            overflow: "auto",
            overscrollBehavior: "contain",
            scrollbarGutter: "stable",
            whiteSpace: "pre-wrap",
            wordBreak: "break-word",
            fontSize: 12,
            lineHeight: "19px",
            color: "var(--dsw-alias-label-primary)",
          }}
        >
          {loadingFile
            ? "读取文件中…"
            : activeFile?.content ??
              "点击左侧目录树中的任意文件夹或文件，在此查看 AI 实际读到的只读 Markdown 正文。"}
        </pre>
      </div>
    </div>
  );
}
