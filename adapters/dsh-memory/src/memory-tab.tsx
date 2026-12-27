import { useState, useEffect, useCallback } from "react";
import {
  Button,
  Input,
  SegmentedControl,
  IconRefreshOutlineRegular,
} from "@deepseek-ai/dsh-client-ui-primitives/client";
import {
  MemoryFileExplorer,
  type AiContextPreview,
  type MemoryHostClient,
  type MemorySnapshot,
  type RecallEvidenceItem,
} from "@best-memory/ui";
import styles from "./native.css";

export interface MemoryTabProps {
  sessionId?: string;
  host: MemoryHostClient;
}

export function MemorySidebarTab({ sessionId, host }: MemoryTabProps) {
  const scope = sessionId ? `session:${sessionId}` : "global";
  const [mode, setMode] = useState<"ai" | "files" | "recall">("files");
  const [snap, setSnap] = useState<MemorySnapshot | null>(null);
  const [aiPreview, setAiPreview] = useState<AiContextPreview | null>(null);
  const [items, setItems] = useState<RecallEvidenceItem[]>([]);
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const [s, preview, list] = await Promise.all([
        host({ op: "snapshot", scope }) as Promise<MemorySnapshot>,
        host({
          op: "ai/preview",
          scope,
          payload: JSON.stringify({ query: query.trim() }),
        }) as Promise<AiContextPreview>,
        host({ op: "list_memories", scope }) as Promise<{
          items?: RecallEvidenceItem[];
        }>,
      ]);
      setSnap(s);
      setAiPreview(preview);
      setItems(Array.isArray(list?.items) ? list.items : []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "加载记忆视图失败");
    } finally {
      setBusy(false);
    }
  }, [host, scope, query]);

  useEffect(() => {
    void refresh();
  }, [scope]);

  const search = async () => {
    setBusy(true);
    setError("");
    try {
      if (mode === "ai") {
        const preview = (await host({
          op: "ai/preview",
          scope,
          payload: JSON.stringify({ query: query.trim() }),
        })) as AiContextPreview;
        setAiPreview(preview);
      } else if (query.trim()) {
        const res = (await host({
          op: "test_recall",
          scope,
          payload: JSON.stringify({ query: query.trim(), limit: 12 }),
        })) as { items?: RecallEvidenceItem[] };
        setItems(Array.isArray(res?.items) ? res.items : []);
      } else {
        await refresh();
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "检索失败");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      style={{
        height: "100%",
        overflow: "auto",
        padding: 14,
        fontSize: 13,
        color: "var(--dsw-alias-label-primary)",
      }}
    >
      <style>{styles}</style>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 8,
          marginBottom: 10,
        }}
      >
        <div>
          <strong>BestMemory · {snap?.stats.activePreset ?? "default"}</strong>
          <div style={{ fontSize: 12, color: "var(--dsw-alias-label-secondary)" }}>
            空间 {snap?.stats.spaceId ?? "—"} · 来源 {snap?.stats.sources ?? 0} · 记忆{" "}
            {snap?.stats.memories ?? 0} · 事实 {snap?.stats.facts ?? 0}
          </div>
        </div>
        <Button
          size="sm"
          variant="outline"
          icon={<IconRefreshOutlineRegular size={13} />}
          disabled={busy}
          onClick={() => void refresh()}
        >
          刷新
        </Button>
      </div>

      <div style={{ marginBottom: 10 }}>
        <SegmentedControl
          id="best-memory-sidebar-mode"
          label="记忆视图模式"
          value={mode}
          options={[
            { value: "files", label: "文件视图" },
            { value: "ai", label: "AI 视角" },
            { value: "recall", label: "召回检索" },
          ]}
          onChange={(v) => setMode(v as "ai" | "files" | "recall")}
        />
      </div>

      {error ? (
        <div
          style={{
            color: "var(--dsw-alias-state-error, #e5484d)",
            marginBottom: 8,
          }}
        >
          {error}
        </div>
      ) : null}

      {mode === "files" ? (
        <MemoryFileExplorer
          host={host}
          scope={scope}
          compact
          onError={setError}
        />
      ) : null}

      {mode === "ai" ? (
        <div style={{ display: "grid", gap: 10 }}>
          <div style={{ display: "flex", gap: 6 }}>
            <div style={{ flex: 1 }}>
              <Input
                placeholder="模拟提问（留空显示当前会话已注入内容）..."
                value={query}
                onChange={(e: any) =>
                  setQuery(typeof e === "string" ? e : e?.target?.value ?? "")
                }
              />
            </div>
            <Button
              size="sm"
              variant="primary"
              disabled={busy}
              onClick={() => void search()}
            >
              预览
            </Button>
          </div>
          <div style={{ fontSize: 12, color: "var(--dsw-alias-label-secondary)" }}>
            实际注入给 AI 的系统上下文（<code>best-memory:context</code> ·{" "}
            {aiPreview?.recalledCount ?? 0} 条召回 ·{" "}
            {aiPreview?.systemPromptText.length ?? 0} 字符）：
          </div>
          <pre
            style={{
              margin: 0,
              padding: 10,
              borderRadius: 8,
              whiteSpace: "pre-wrap",
              fontSize: 12,
              lineHeight: "18px",
              background: "var(--dsw-alias-bg-module-platform)",
              border: "0.5px solid var(--dsw-alias-border-l2)",
            }}
          >
            {aiPreview?.systemPromptText || "（当前未注入记忆上下文）"}
          </pre>
          {aiPreview?.activeViewPlugins.length ? (
            <div style={{ fontSize: 12, color: "var(--dsw-alias-label-secondary)" }}>
              已启用视图插件：{aiPreview.activeViewPlugins.join("、")}
            </div>
          ) : null}
        </div>
      ) : null}

      {mode === "recall" ? (
        <>
          <div style={{ display: "flex", gap: 6, marginBottom: 12 }}>
            <div style={{ flex: 1 }}>
              <Input
                placeholder="在当前空间中召回记忆..."
                value={query}
                onChange={(e: any) =>
                  setQuery(typeof e === "string" ? e : e?.target?.value ?? "")
                }
              />
            </div>
            <Button
              size="sm"
              variant="primary"
              disabled={busy}
              onClick={() => void search()}
            >
              召回
            </Button>
          </div>
          {items.length ? (
            <div style={{ display: "grid", gap: 8 }}>
              {items.map((item) => (
                <div
                  key={`${item.kind}:${item.id}:${item.version}`}
                  style={{
                    padding: 10,
                    borderRadius: 8,
                    background: "var(--dsw-alias-bg-module-platform)",
                    border: "0.5px solid var(--dsw-alias-border-l2)",
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      gap: 6,
                      fontSize: 12,
                      color: "var(--dsw-alias-label-secondary)",
                    }}
                  >
                    <span>
                      [{item.layer}] {item.speaker}
                    </span>
                    <span>{item.score ? item.score.toFixed(3) : ""}</span>
                  </div>
                  <div style={{ marginTop: 4, whiteSpace: "pre-wrap" }}>
                    {item.text}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div style={{ color: "var(--dsw-alias-label-secondary)" }}>
              当前空间暂无匹配记忆。
            </div>
          )}
        </>
      ) : null}
    </div>
  );
}
