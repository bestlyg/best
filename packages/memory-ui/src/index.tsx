import {
  useState,
  useEffect,
  useCallback,
  useRef,
  type ComponentType,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
} from "react";
import {
  PRESET_META,
  decodeToml,
  serializeToml,
  validateConfig,
  type ConnectionDraft,
  type ConnectionRole,
  type DbConnectionDraft,
  type DbConnectionRole,
  type ExternalVectorProvider,
  type MemoryConfig,
  type MemoryHostClient,
  type MemorySnapshot,
  type PluginInventoryItem,
  type PresetId,
  type RecallEvidenceItem,
  type SpaceMode,
  type StorageMode,
  type VectorBackend,
  type AiContextPreview,
} from "./model.js";
import { MemoryFileExplorer } from "./file-explorer.js";
import { MemoryStorageExplorer } from "./storage-explorer.js";

export * from "./model.js";
export { MemoryFileExplorer } from "./file-explorer.js";
export { MemoryStorageExplorer } from "./storage-explorer.js";

export type Controls = {
  input: ComponentType<
    Omit<InputHTMLAttributes<HTMLInputElement>, "onChange"> & {
      value?: string;
      onChange?: (event: any) => void;
    }
  >;
  checkbox: ComponentType<{
    checked?: boolean;
    onChange?: (checked: boolean) => void;
    label?: string;
    disabled?: boolean;
  }>;
  action: ComponentType<
    ButtonHTMLAttributes<HTMLButtonElement> & { "data-action"?: string }
  >;
  choice: ComponentType<{
    label: string;
    value: string;
    choices: string[];
    names: Record<string, string>;
    change: (value: string) => void;
    searchPlaceholder?: string;
  }>;
  confirm: ComponentType<{
    message: string;
    close: () => void;
    run: () => void;
  }>;
  tabs: ComponentType<{
    pages: string[];
    current: number;
    change: (index: number) => void;
    disabled?: boolean;
  }>;
};

const defaultControls: Controls = {
  input: ({ onChange, ...props }) => (
    <input {...props} className="bm-input" onChange={(e) => onChange?.(e)} />
  ),
  checkbox: ({ checked, onChange, label, disabled }) => (
    <label className="bm-check">
      <input
        type="checkbox"
        checked={!!checked}
        disabled={disabled}
        onChange={(e) => onChange?.(e.target.checked)}
      />
      {label ? <span>{label}</span> : null}
    </label>
  ),
  action: ({ className, ...props }) => (
    <button
      type="button"
      {...props}
      className={"bm-btn " + (className ?? "")}
    />
  ),
  choice: ({ label, value, choices, names, change }) => (
    <label className="bm-field">
      <span>{label}</span>
      <select
        className="bm-select"
        value={value}
        onChange={(e) => change(e.target.value)}
      >
        {choices.map((c) => (
          <option key={c} value={c}>
            {names[c] ?? c}
          </option>
        ))}
      </select>
    </label>
  ),
  confirm: ({ message, close, run }) => (
    <div className="bm-confirm">
      <p>{message}</p>
      <div className="bm-actions">
        <button type="button" className="bm-btn" onClick={close}>
          取消
        </button>
        <button type="button" className="bm-btn bs-primary" onClick={run}>
          确认
        </button>
      </div>
    </div>
  ),
  tabs: ({ pages, current, change, disabled }) => (
    <div className="bm-tabs">
      {pages.map((p, i) => (
        <button
          key={p}
          type="button"
          disabled={disabled}
          className={i === current ? "bm-tab active" : "bm-tab"}
          onClick={() => change(i)}
        >
          {p}
        </button>
      ))}
    </div>
  ),
};

const PAGES = [
  "概览与配置",
  "模型与存储",
  "插件管理",
  "记忆浏览器",
  "高级 (TOML)",
];

function formatBytes(bytes: number | undefined): string {
  if (!bytes || bytes <= 0) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

const ROLES: { role: ConnectionRole; title: string; hint: string }[] = [
  {
    role: "model",
    title: "语言模型（形成 / 演化 / 事实）",
    hint: "OpenAI 兼容 Chat Completions 接口，用于画像提取、语义场景整理与演化判断。",
  },
  {
    role: "embedding",
    title: "向量模型（Embedding）",
    hint: "OpenAI 兼容 Embeddings 接口，启用 Recommended / Advanced / Unified v2 向量召回。",
  },
  {
    role: "reranker",
    title: "重排模型（Reranker）",
    hint: "兼容 /rerank 接口，用于 CrossEncoder 重排与 Unified v2 长文档片段精排。",
  },
];

function extractValue(e: any): string {
  if (typeof e === "string") return e;
  return e?.target?.value ?? "";
}

export function MemoryConfigurator({
  host,
  controls: providedControls,
  sessionTitles = {},
  footer,
}: {
  host: MemoryHostClient;
  controls?: Partial<Controls>;
  sessionTitles?: Record<string, string>;
  footer?: ReactNode;
}) {
  const C: Controls = { ...defaultControls, ...providedControls };
  const [page, setPage] = useState(0);
  const [viewScope, setViewScope] = useState("global");
  const viewScopeManualRef = useRef(false);
  const [browserTab, setBrowserTab] = useState<
    "files" | "storage" | "recall" | "ai"
  >("files");
  const [snapshot, setSnapshot] = useState<MemorySnapshot | null>(null);
  const [draft, setDraft] = useState<MemoryConfig>({});
  const [tomlText, setTomlText] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [previewText, setPreviewText] = useState("");
  const [confirmAction, setConfirmAction] = useState<{
    message: string;
    run: () => void;
  } | null>(null);

  const [connDrafts, setConnDrafts] = useState<
    Record<ConnectionRole, ConnectionDraft>
  >({
    model: {
      role: "model",
      base_url: "",
      model: "",
      api_key: "",
      max_tokens: 1024,
    },
    embedding: { role: "embedding", base_url: "", model: "", api_key: "" },
    reranker: {
      role: "reranker",
      base_url: "",
      model: "",
      path: "/rerank",
      api_key: "",
    },
  });

  const [dbConnDrafts, setDbConnDrafts] = useState<
    Record<DbConnectionRole, DbConnectionDraft>
  >({
    vector_db: {
      role: "vector_db",
      provider: "qdrant",
      base_url: "",
      collection: "best_memory",
      db_name: "",
      dimension: undefined,
      api_key: "",
    },
    remote_http: {
      role: "remote_http",
      provider: "best_memory_http",
      base_url: "",
      tenant_id: "dsh-owner",
      api_key: "",
    },
  });

  const [recallQuery, setRecallQuery] = useState("");
  const [recallResults, setRecallResults] = useState<RecallEvidenceItem[]>([]);
  const [manualSpeaker, setManualSpeaker] = useState("user");
  const [manualText, setManualText] = useState("");
  const [memoryList, setMemoryList] = useState<RecallEvidenceItem[]>([]);
  const [pluginQuery, setPluginQuery] = useState("");
  const [pluginStatusFilter, setPluginStatusFilter] = useState<
    "all" | "enabled" | "inactive" | "override"
  >("all");
  const [pluginGroupFilter, setPluginGroupFilter] = useState("all");
  const [aiPreviewQuery, setAiPreviewQuery] = useState("");
  const [aiPreview, setAiPreview] = useState<AiContextPreview | null>(null);

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const data = (await host({
        op: "snapshot",
        scope: "global",
      })) as MemorySnapshot;
      setSnapshot(data);
      if (
        !viewScopeManualRef.current &&
        data.effective?.host?.memory?.default_space_mode === "workspace"
      ) {
        const firstWs = data.scopes?.find((s) => s.kind === "workspace");
        if (firstWs) setViewScope(firstWs.id);
      }
      setDraft(data.draft ?? {});
      setTomlText(data.toml ?? "");
      setConnDrafts((prev) => {
        const next = { ...prev };
        for (const role of [
          "model",
          "embedding",
          "reranker",
        ] as ConnectionRole[]) {
          const c = data.connections?.[role];
          next[role] = {
            role,
            base_url: c?.base_url ?? "",
            model: c?.model ?? "",
            path: c?.path ?? (role === "reranker" ? "/rerank" : undefined),
            dimension: c?.dimension,
            max_tokens: c?.max_tokens ?? (role === "model" ? 1024 : undefined),
            api_key: "",
          };
        }
        return next;
      });
      setDbConnDrafts((prev) => {
        const v = data.dbConnections?.vector_db;
        const r = data.dbConnections?.remote_http;
        return {
          vector_db: {
            role: "vector_db",
            provider:
              (v?.provider as ExternalVectorProvider) ??
              prev.vector_db.provider ??
              "qdrant",
            base_url: v?.base_url ?? "",
            collection: v?.collection ?? "best_memory",
            db_name: v?.db_name ?? "",
            dimension: v?.dimension,
            api_key: "",
          },
          remote_http: {
            role: "remote_http",
            provider: "best_memory_http",
            base_url: r?.base_url ?? "",
            tenant_id: r?.tenant_id ?? "dsh-owner",
            api_key: "",
          },
        };
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : "加载记忆配置失败");
    } finally {
      setBusy(false);
    }
  }, [host]);

  useEffect(() => {
    void load();
  }, [load]);

  const loadAiPreview = useCallback(
    async (query = aiPreviewQuery, targetScope = viewScope) => {
      try {
        const res = (await host({
          op: "ai/preview",
          scope: targetScope,
          payload: JSON.stringify({ query }),
        })) as AiContextPreview;
        setAiPreview(res);
      } catch (e) {
        setError(e instanceof Error ? e.message : "加载 AI 上下文预览失败");
      }
    },
    [host, viewScope, aiPreviewQuery],
  );

  useEffect(() => {
    if (page === 3 && browserTab === "ai") {
      void loadAiPreview(aiPreviewQuery, viewScope);
    }
  }, [page, browserTab, viewScope]);

  const updateDraft = (mutator: (cur: MemoryConfig) => MemoryConfig) => {
    setDraft((cur) => {
      const next = mutator(structuredClone(cur));
      setTomlText(serializeToml(next, true));
      return next;
    });
  };

  const applyPreset = (id: PresetId) => {
    const meta = PRESET_META[id];
    updateDraft((cur) => ({
      ...cur,
      memory: { ...(cur.memory ?? {}), ...meta.patch },
    }));
    setMessage(`已套用预设「${meta.title}」，点击「保存配置」生效。`);
  };

  const handleSave = async () => {
    setError("");
    setMessage("");
    let parsed: MemoryConfig;
    try {
      parsed = decodeToml(tomlText);
    } catch (e) {
      setError(e instanceof Error ? e.message : "TOML 格式错误");
      return;
    }
    const errs = validateConfig(parsed, "global");
    if (errs.length) {
      setError(errs.join("；"));
      return;
    }
    setBusy(true);
    try {
      await host({
        op: "save",
        scope: "global",
        revision: snapshot?.revision,
        text: tomlText,
      });
      setMessage("已保存配置并重新加载记忆引擎。");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "保存失败");
    } finally {
      setBusy(false);
    }
  };

  const handlePreview = async () => {
    setError("");
    setBusy(true);
    try {
      const res = await host({ op: "preview", scope: "global", text: tomlText });
      setPreviewText(
        typeof res === "string" ? res : JSON.stringify(res, null, 2),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "预览失败");
    } finally {
      setBusy(false);
    }
  };

  const handleReset = () => {
    setConfirmAction({
      message: "确定要将记忆引擎配置恢复为默认值吗？（已保存的模型/DB 连接与记忆数据不会被删除）",
      run: async () => {
        setConfirmAction(null);
        setBusy(true);
        setError("");
        try {
          await host({ op: "reset", scope: "global", revision: snapshot?.revision });
          setMessage("已恢复默认记忆配置。");
          await load();
        } catch (e) {
          setError(e instanceof Error ? e.message : "重置失败");
        } finally {
          setBusy(false);
        }
      },
    });
  };

  const handleSaveConnection = async (role: ConnectionRole) => {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await host({
        op: "save_connection",
        scope: "global",
        payload: JSON.stringify(connDrafts[role]),
      });
      setMessage(`已保存 ${role} 连接（密钥已按 0600 权限单独保存在宿主）。`);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "保存连接失败");
    } finally {
      setBusy(false);
    }
  };

  const handleTestConnection = async (role: ConnectionRole) => {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const res = await host({
        op: "test_connection",
        scope: "global",
        payload: JSON.stringify(connDrafts[role]),
      });
      setMessage(
        `${role} 连接测试成功：${typeof res === "string" ? res : (res?.detail ?? "OK")}`,
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "测试连接失败");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteConnection = (role: ConnectionRole) => {
    setConfirmAction({
      message: `确认删除宿主保存的 ${role} 连接及其本地密钥文件吗？`,
      run: async () => {
        setConfirmAction(null);
        setBusy(true);
        setError("");
        try {
          await host({
            op: "delete_connection",
            scope: "global",
            payload: JSON.stringify({ role }),
          });
          setMessage(`已删除 ${role} 连接。`);
          await load();
        } catch (e) {
          setError(e instanceof Error ? e.message : "删除连接失败");
        } finally {
          setBusy(false);
        }
      },
    });
  };

  const handleSaveDbConnection = async (role: DbConnectionRole) => {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await host({
        op: "save_db_connection",
        scope: "global",
        payload: JSON.stringify(dbConnDrafts[role]),
      });
      setMessage(
        `已保存 ${role === "vector_db" ? "外部向量数据库" : "远端 HTTP 记忆服务"} 连接（密钥按 0600 权限单独保存在宿主）。`,
      );
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "保存数据库连接失败");
    } finally {
      setBusy(false);
    }
  };

  const handleTestDbConnection = async (role: DbConnectionRole) => {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const res = await host({
        op: "test_db_connection",
        scope: "global",
        payload: JSON.stringify(dbConnDrafts[role]),
      });
      setMessage(
        `数据库连接测试成功：${typeof res === "string" ? res : (res?.detail ?? "OK")}`,
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "测试数据库连接失败");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteDbConnection = (role: DbConnectionRole) => {
    setConfirmAction({
      message: `确认删除宿主保存的 ${role === "vector_db" ? "外部向量数据库" : "远端 HTTP 记忆服务"} 连接及其密钥吗？`,
      run: async () => {
        setConfirmAction(null);
        setBusy(true);
        setError("");
        try {
          await host({
            op: "delete_db_connection",
            scope: "global",
            payload: JSON.stringify({ role }),
          });
          setMessage("已删除数据库连接。");
          await load();
        } catch (e) {
          setError(e instanceof Error ? e.message : "删除数据库连接失败");
        } finally {
          setBusy(false);
        }
      },
    });
  };

  const handleSyncVectors = async () => {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const res = await host({ op: "sync_vectors", scope: "global" });
      setMessage(
        `增量向量索引同步完成：处理 ${res?.spaces ?? 1} 个空间，当前共 ${res?.vectorChunks ?? 0} 个向量条目（${res?.elapsedMs ?? 0} ms）。`,
      );
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "同步向量索引失败");
    } finally {
      setBusy(false);
    }
  };

  const handleRebuildVectors = () => {
    setConfirmAction({
      message:
        "确定要清空现有向量游标并全量重新生成所有空间的向量索引吗？（会调用当前 Embedding 模型，耗时视数据量而定）",
      run: async () => {
        setConfirmAction(null);
        setBusy(true);
        setError("");
        setMessage("");
        try {
          const res = await host({ op: "rebuild_vectors", scope: "global" });
          setMessage(
            `向量索引全量重建完成：${res?.spaces ?? 1} 个空间，共写入 ${res?.vectorChunks ?? 0} 个向量条目（${res?.elapsedMs ?? 0} ms）。`,
          );
          await load();
        } catch (e) {
          setError(e instanceof Error ? e.message : "重建向量索引失败");
        } finally {
          setBusy(false);
        }
      },
    });
  };

  const handleRecall = async () => {
    if (!recallQuery.trim()) return;
    setBusy(true);
    setError("");
    try {
      const res = await host({
        op: "test_recall",
        scope: viewScope,
        payload: JSON.stringify({ query: recallQuery.trim() }),
      });
      setRecallResults(Array.isArray(res?.items) ? res.items : []);
      setMessage(
        `召回完成：返回 ${res?.items?.length ?? 0} 条证据（${res?.elapsedMs ?? 0} ms）。`,
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "召回测试失败");
    } finally {
      setBusy(false);
    }
  };

  const handleObserve = async () => {
    if (!manualText.trim()) return;
    setBusy(true);
    setError("");
    try {
      await host({
        op: "observe_manual",
        scope: viewScope,
        payload: JSON.stringify({
          speaker: manualSpeaker || "user",
          text: manualText.trim(),
        }),
      });
      setManualText("");
      setMessage("已写入一条原始观察记忆。");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "写入失败");
    } finally {
      setBusy(false);
    }
  };

  const handleListMemories = async () => {
    setBusy(true);
    setError("");
    try {
      const res = await host({ op: "list_memories", scope: viewScope });
      setMemoryList(Array.isArray(res?.items) ? res.items : []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "列举记忆失败");
    } finally {
      setBusy(false);
    }
  };

  const handleWithdraw = async (item: RecallEvidenceItem) => {
    setBusy(true);
    setError("");
    try {
      await host({
        op: "withdraw_memory",
        scope: viewScope,
        payload: JSON.stringify({
          kind: item.kind,
          id: item.id,
          version: item.version,
        }),
      });
      setMessage(`已撤回 ${item.id}，后续召回与视图将立即失效。`);
      await handleListMemories();
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "撤回失败");
    } finally {
      setBusy(false);
    }
  };

  const handleSetDeliveryMode = async (
    item: RecallEvidenceItem,
    mode: string,
  ) => {
    setBusy(true);
    setError("");
    try {
      const clearManual = mode === "__auto__";
      await host({
        op: "set_delivery_mode",
        scope: viewScope,
        payload: JSON.stringify({
          kind: item.kind,
          id: item.id,
          mode: clearManual ? undefined : mode,
          clearManual,
        }),
      });
      setMessage(
        clearManual
          ? `已恢复 ${item.id} 为自动/默认投递策略。`
          : `已将 ${item.id} 投递档位设为 ${mode}（人工覆写，不被自动整理改写）。`,
      );
      await handleListMemories();
    } catch (e) {
      setError(e instanceof Error ? e.message : "设置投递档位失败");
    } finally {
      setBusy(false);
    }
  };

  const handleRunDreaming = async () => {
    setBusy(true);
    setError("");
    try {
      const res = await host({ op: "run_dreaming", scope: viewScope });
      const parts = [
        res?.topicsCreated ? `新建专题 ${res.topicsCreated} 篇` : "",
        res?.topicsUpdated ? `更新专题 ${res.topicsUpdated} 篇` : "",
        res?.episodesAbsorbed ? `吸收碎片 ${res.episodesAbsorbed} 条` : "",
        res?.demotedToPull ? `自动降级 ${res.demotedToPull} 条` : "",
        res?.skippedManualOverrides
          ? `保留人工置顶 ${res.skippedManualOverrides} 条`
          : "",
      ].filter(Boolean);
      setMessage(
        parts.length
          ? `离线整理（Dreaming）完成：${parts.join(" · ")}。`
          : `离线整理（Dreaming）完成：${(res?.notes ?? ["当前无需变更"]).join("；")}`,
      );
      await handleListMemories();
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "离线整理失败");
    } finally {
      setBusy(false);
    }
  };

  const handleDownloadToml = () => {
    const blob = new Blob([tomlText], {
      type: "application/toml;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "best-memory.toml";
    a.click();
    URL.revokeObjectURL(url);
  };

  const scopeNames: Record<string, string> = {};
  const scopeIds: string[] = [];
  for (const s of snapshot?.scopes ?? [
    { id: "global", label: "全局共享空间", kind: "global" },
  ]) {
    scopeIds.push(s.id);
    if (s.kind === "global") {
      scopeNames[s.id] = "全局共享空间";
    } else if (s.kind === "session") {
      const sid = s.id.replace(/^session:/, "");
      scopeNames[s.id] = sessionTitles[sid]
        ? `会话 · ${sessionTitles[sid]}`
        : s.label;
    } else {
      scopeNames[s.id] = s.label;
    }
  }

  const effHost = snapshot?.effective.host.memory;
  const effMem = snapshot?.effective.memory;
  const activePreset = draft.memory?.preset ?? effMem?.preset ?? "default";

  const draftEnabledPlugins = new Set(
    draft.memory?.enabled_plugins ?? effMem?.enabled_plugins ?? [],
  );
  const draftDisabledPlugins = new Set(
    draft.memory?.disabled_plugins ?? effMem?.disabled_plugins ?? [],
  );

  const effectivePlugins: PluginInventoryItem[] = (snapshot?.plugins ?? []).map(
    (p) => {
      const inPreset = p.bindings.length > 0;
      const isDisabled = draftDisabledPlugins.has(p.pluginId);
      const isUserEnabled = draftEnabledPlugins.has(p.pluginId);
      const enabled = isDisabled ? false : inPreset || isUserEnabled;
      const source: PluginInventoryItem["source"] = isDisabled
        ? "disabled"
        : inPreset
          ? "preset"
          : isUserEnabled
            ? "user"
            : "inactive";
      return { ...p, enabled, source };
    },
  );

  const togglePlugin = (item: PluginInventoryItem) => {
    if (!item.toggleable) return;
    const inPreset = item.bindings.length > 0;
    updateDraft((cur) => {
      const enabled = new Set(
        cur.memory?.enabled_plugins ?? effMem?.enabled_plugins ?? [],
      );
      const disabled = new Set(
        cur.memory?.disabled_plugins ?? effMem?.disabled_plugins ?? [],
      );
      if (item.enabled) {
        enabled.delete(item.pluginId);
        if (inPreset) disabled.add(item.pluginId);
      } else {
        disabled.delete(item.pluginId);
        if (!inPreset) enabled.add(item.pluginId);
      }
      return {
        ...cur,
        memory: {
          ...(cur.memory ?? {}),
          enabled_plugins: [...enabled].sort(),
          disabled_plugins: [...disabled].sort(),
        },
      };
    });
    setMessage(
      `已${item.enabled ? "关闭" : "开启"}插件「${item.title} (${item.pluginId})」，点击「保存配置」生效。`,
    );
  };

  const filteredPlugins = effectivePlugins.filter((p) => {
    if (pluginStatusFilter === "enabled" && !p.enabled) return false;
    if (pluginStatusFilter === "inactive" && p.enabled) return false;
    if (
      pluginStatusFilter === "override" &&
      p.source !== "user" &&
      p.source !== "disabled"
    )
      return false;
    if (pluginGroupFilter !== "all" && p.group !== pluginGroupFilter)
      return false;
    if (pluginQuery.trim()) {
      const tokens = pluginQuery.trim().toLowerCase().split(/\s+/);
      const hay = [
        p.pluginId,
        p.title,
        p.port,
        p.portName,
        p.group,
        p.description,
        ...p.bindings,
      ]
        .join(" ")
        .toLowerCase();
      if (!tokens.every((t) => hay.includes(t))) return false;
    }
    return true;
  });
  const enabledCount = effectivePlugins.filter((p) => p.enabled).length;
  const presetCount = effectivePlugins.filter(
    (p) => p.source === "preset",
  ).length;
  const overrideCount = effectivePlugins.filter(
    (p) => p.source === "user" || p.source === "disabled",
  ).length;
  const groupChoices = ["all", ...(snapshot?.pluginGroups ?? [])];
  const groupNames: Record<string, string> = {
    all: "全部分组",
    ...Object.fromEntries((snapshot?.pluginGroups ?? []).map((g) => [g, g])),
  };

  return (
    <div className="bs-native bm-native">
      <header>
        <div>
          <h1>记忆配置 · BestMemory</h1>
          <p>
            统一管理本地记忆引擎的预设策略、模型与数据库接入、内置插件与记忆数据浏览。
          </p>
        </div>
        <div className="bs-actions">
          <C.action
            data-action="reload"
            disabled={busy}
            onClick={() => void load()}
          >
            刷新
          </C.action>
          <C.action disabled={busy} onClick={handleReset}>
            恢复默认
          </C.action>
          <C.action
            className="bs-primary"
            disabled={busy}
            onClick={() => void handleSave()}
          >
            保存配置
          </C.action>
        </div>
      </header>

      <div style={{ margin: "14px 0" }}>
        <C.tabs
          pages={PAGES}
          current={page}
          change={setPage}
          disabled={busy}
        />
      </div>

      {error ? (
        <div
          className="bs-notice"
          style={{ borderColor: "var(--dsw-alias-state-error, #e5484d)" }}
        >
          <strong>操作异常</strong>
          <p>{error}</p>
        </div>
      ) : null}
      {message ? (
        <div className="bs-notice">
          <strong>提示</strong>
          <p>{message}</p>
        </div>
      ) : null}

      {page === 0 ? (
        <>
          {snapshot?.stats ? (
            <section>
              <div className="bs-grant">
                <div>
                  <h2>运行状态</h2>
                  <p>
                    层契约校验：
                    {snapshot.stats.layerContractsOk
                      ? "通过"
                      : snapshot.stats.layerContractsSummary || "待检查"}
                    {snapshot.stats.db
                      ? ` · 主库 ${formatBytes(snapshot.stats.db.sqliteBytes)} · 向量库 ${snapshot.stats.db.vectorActive ? `${snapshot.stats.db.vectorBackend.toUpperCase()} (${snapshot.stats.db.vectorChunks} 条)` : "未启用"}`
                      : ""}
                  </p>
                </div>
                <C.action
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      await host({ op: "release", scope: "global" });
                      setMessage("已重建记忆引擎实例。");
                      await load();
                    } catch (e) {
                      setError(e instanceof Error ? e.message : "重建失败");
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  重建引擎实例
                </C.action>
              </div>
              <div className="bs-metrics" style={{ marginTop: 10 }}>
                <div>
                  <strong>{snapshot.stats.activePreset}</strong>
                  <span>当前预设</span>
                </div>
                <div>
                  <strong>
                    {enabledCount} / {snapshot.stats.pluginCount}
                  </strong>
                  <span>已启用 / 内置插件</span>
                </div>
                <div>
                  <strong>{snapshot.stats.db?.versionRows ?? snapshot.stats.sources}</strong>
                  <span>已存版本（词法 {snapshot.stats.db?.lexicalRows ?? 0}）</span>
                </div>
                <div>
                  <strong>{snapshot.stats.db?.vectorChunks ?? 0}</strong>
                  <span>已索引向量条目</span>
                </div>
              </div>
            </section>
          ) : null}

          <section>
            <h2>快速预设方案</h2>
            <p>
              一键切换引擎装配预设。修改后点击顶部「保存配置」生效。
            </p>
            <div className="bs-grid">
              {(Object.keys(PRESET_META) as PresetId[]).map((id) => {
                const meta = PRESET_META[id];
                const selected = activePreset === id;
                return (
                  <div
                    key={id}
                    className="bs-host"
                    style={{
                      border: selected
                        ? "1px solid var(--dsw-alias-brand-primary, #536bf4)"
                        : "1px solid transparent",
                    }}
                  >
                    <strong>{meta.title}</strong>
                    <p style={{ margin: "4px 0 10px" }}>{meta.summary}</p>
                    <C.action
                      className={selected ? "bs-primary" : ""}
                      onClick={() => applyPreset(id)}
                    >
                      {selected ? "当前已选" : "选择此预设"}
                    </C.action>
                  </div>
                );
              })}
            </div>
          </section>

          <section>
            <h2>宿主集成与自动行为</h2>
            <div className="bs-checks" style={{ marginBottom: 12 }}>
              <C.checkbox
                label="启用 BestMemory 记忆引擎"
                checked={
                  draft.host?.memory?.enabled ?? effHost?.enabled ?? true
                }
                onChange={(v) =>
                  updateDraft((c) => ({
                    ...c,
                    host: {
                      memory: { ...(c.host?.memory ?? {}), enabled: v },
                    },
                  }))
                }
              />
              <C.checkbox
                label="自动记录会话消息（Auto Observe）"
                checked={
                  draft.host?.memory?.auto_observe ??
                  effHost?.auto_observe ??
                  true
                }
                onChange={(v) =>
                  updateDraft((c) => ({
                    ...c,
                    host: {
                      memory: { ...(c.host?.memory ?? {}), auto_observe: v },
                    },
                  }))
                }
              />
              <C.checkbox
                label="自动召回并注入上下文（Auto Recall）"
                checked={
                  draft.host?.memory?.auto_recall ??
                  effHost?.auto_recall ??
                  true
                }
                onChange={(v) =>
                  updateDraft((c) => ({
                    ...c,
                    host: {
                      memory: { ...(c.host?.memory ?? {}), auto_recall: v },
                    },
                  }))
                }
              />
              <C.checkbox
                label="向 Agent 注册记忆工具（memory_recall / memory_observe 等）"
                checked={
                  draft.host?.memory?.allow_agent_tools ??
                  effHost?.allow_agent_tools ??
                  true
                }
                onChange={(v) =>
                  updateDraft((c) => ({
                    ...c,
                    host: {
                      memory: {
                        ...(c.host?.memory ?? {}),
                        allow_agent_tools: v,
                      },
                    },
                  }))
                }
              />
              <C.checkbox
                label="自动挂载只读记忆视图到沙盒 /memory"
                checked={
                  draft.host?.memory?.mount_in_sandbox ??
                  effHost?.mount_in_sandbox ??
                  true
                }
                onChange={(v) =>
                  updateDraft((c) => ({
                    ...c,
                    host: {
                      memory: {
                        ...(c.host?.memory ?? {}),
                        mount_in_sandbox: v,
                      },
                    },
                  }))
                }
              />
            </div>
            <div className="bs-grid">
              <div>
                <C.choice
                  label="记忆数据隔离粒度（default_space_mode）"
                  value={
                    draft.host?.memory?.default_space_mode ??
                    effHost?.default_space_mode ??
                    "workspace"
                  }
                  choices={["workspace", "session", "shared"]}
                  names={{
                    workspace: "按工作区隔离（推荐）",
                    session: "按单个会话隔离",
                    shared: "全局共享同一记忆空间",
                  }}
                  change={(v) =>
                    updateDraft((c) => ({
                      ...c,
                      host: {
                        memory: {
                          ...(c.host?.memory ?? {}),
                          default_space_mode: v as SpaceMode,
                        },
                      },
                    }))
                  }
                />
              </div>
            </div>
          </section>

          <section>
            <h2>召回预算与形成参数</h2>
            <div className="bs-grid">
              <div>
                <small>召回字符预算（budget_chars）</small>
                <C.input
                  type="number"
                  value={String(
                    draft.memory?.budget_chars ?? effMem?.budget_chars ?? 8000,
                  )}
                  onChange={(e: any) => {
                    const n = Number(extractValue(e));
                    if (Number.isFinite(n)) {
                      updateDraft((c) => ({
                        ...c,
                        memory: {
                          ...(c.memory ?? {}),
                          budget_chars: Math.trunc(n),
                        },
                      }));
                    }
                  }}
                />
              </div>
              <div>
                <small>单次最多返回证据条数（limit）</small>
                <C.input
                  type="number"
                  value={String(draft.memory?.limit ?? effMem?.limit ?? 12)}
                  onChange={(e: any) => {
                    const n = Number(extractValue(e));
                    if (Number.isFinite(n)) {
                      updateDraft((c) => ({
                        ...c,
                        memory: { ...(c.memory ?? {}), limit: Math.trunc(n) },
                      }));
                    }
                  }}
                />
              </div>
              <div>
                <small>向量分块长度（chunk_size）</small>
                <C.input
                  type="number"
                  value={String(
                    draft.memory?.chunk_size ?? effMem?.chunk_size ?? 800,
                  )}
                  onChange={(e: any) => {
                    const n = Number(extractValue(e));
                    if (Number.isFinite(n)) {
                      updateDraft((c) => ({
                        ...c,
                        memory: {
                          ...(c.memory ?? {}),
                          chunk_size: Math.trunc(n),
                        },
                      }));
                    }
                  }}
                />
              </div>
              <div>
                <small>相邻轮次保留比例 %（unified_v2）</small>
                <C.input
                  type="number"
                  value={String(
                    draft.memory?.unified_v2_retained_neighbor_percent ??
                      effMem?.unified_v2_retained_neighbor_percent ??
                      85,
                  )}
                  onChange={(e: any) => {
                    const n = Number(extractValue(e));
                    if (Number.isFinite(n)) {
                      updateDraft((c) => ({
                        ...c,
                        memory: {
                          ...(c.memory ?? {}),
                          unified_v2_retained_neighbor_percent: Math.trunc(n),
                        },
                      }));
                    }
                  }}
                />
              </div>
            </div>
            <div className="bs-checks">
              <C.checkbox
                label="允许超长来源按查询摘录（excerpt）"
                checked={draft.memory?.excerpt ?? effMem?.excerpt ?? true}
                onChange={(v) =>
                  updateDraft((c) => ({
                    ...c,
                    memory: { ...(c.memory ?? {}), excerpt: v },
                  }))
                }
              />
              <C.checkbox
                label="启用经历/形成处理器（formation_enabled）"
                checked={
                  draft.memory?.formation_enabled ??
                  effMem?.formation_enabled ??
                  true
                }
                onChange={(v) =>
                  updateDraft((c) => ({
                    ...c,
                    memory: { ...(c.memory ?? {}), formation_enabled: v },
                  }))
                }
              />
              <C.checkbox
                label="Unified v2 长文档精排过滤（long_source + cross_encoder）"
                checked={
                  draft.memory?.unified_v2_passage_filter ??
                  effMem?.unified_v2_passage_filter ??
                  true
                }
                onChange={(v) =>
                  updateDraft((c) => ({
                    ...c,
                    memory: {
                      ...(c.memory ?? {}),
                      unified_v2_passage_filter: v,
                    },
                  }))
                }
              />
              <C.checkbox
                label="Unified v2 会话聚合门控（session_cohesion）"
                checked={
                  draft.memory?.unified_v2_session_cohesion ??
                  effMem?.unified_v2_session_cohesion ??
                  true
                }
                onChange={(v) =>
                  updateDraft((c) => ({
                    ...c,
                    memory: {
                      ...(c.memory ?? {}),
                      unified_v2_session_cohesion: v,
                    },
                  }))
                }
              />
            </div>
          </section>
        </>
      ) : null}

      {page === 1 ? (
        <>
          <section>
            <h2>模型接入（LLM / Embedding / Reranker）</h2>
            <p>
              API Key 仅以 0600 权限保存在宿主私有目录，保存后清空输入框，绝不写入 TOML 或暴露给模型。
            </p>
            {ROLES.map(({ role, title, hint }) => {
              const current = connDrafts[role];
              const saved = snapshot?.connections?.[role];
              return (
                <div
                  key={role}
                  className="bs-host"
                  style={{ marginTop: 12, padding: 16 }}
                >
                  <div className="bs-grant">
                    <div>
                      <strong>{title}</strong>
                      <small>{hint}</small>
                    </div>
                    <small>
                      {saved?.base_url
                        ? `已配置 · ${saved.model}${saved.has_api_key ? " · 密钥已保存" : ""}`
                        : "未配置（离线模式仍可用）"}
                    </small>
                  </div>
                  <div className="bs-grid">
                    <div>
                      <small>Base URL</small>
                      <C.input
                        placeholder="http://127.0.0.1:8000/v1"
                        value={current.base_url}
                        onChange={(e: any) =>
                          setConnDrafts((prev) => ({
                            ...prev,
                            [role]: { ...prev[role], base_url: extractValue(e) },
                          }))
                        }
                      />
                    </div>
                    <div>
                      <small>模型名称（model）</small>
                      <C.input
                        placeholder={
                          role === "model"
                            ? "qwen38_27b_junlian_tp4"
                            : role === "embedding"
                              ? "Conan-embedding-v1"
                              : "alime-reranker-large-zh"
                        }
                        value={current.model}
                        onChange={(e: any) =>
                          setConnDrafts((prev) => ({
                            ...prev,
                            [role]: { ...prev[role], model: extractValue(e) },
                          }))
                        }
                      />
                    </div>
                    <div>
                      <small>API Key（留空表示沿用已保存密钥）</small>
                      <C.input
                        type="password"
                        placeholder={
                          saved?.has_api_key ? "••••••••（已保存）" : "sk-..."
                        }
                        value={current.api_key ?? ""}
                        onChange={(e: any) =>
                          setConnDrafts((prev) => ({
                            ...prev,
                            [role]: { ...prev[role], api_key: extractValue(e) },
                          }))
                        }
                      />
                    </div>
                    {role === "reranker" ? (
                      <div>
                        <small>接口路径（默认 /rerank）</small>
                        <C.input
                          value={current.path ?? "/rerank"}
                          onChange={(e: any) =>
                            setConnDrafts((prev) => ({
                              ...prev,
                              reranker: {
                                ...prev.reranker,
                                path: extractValue(e),
                              },
                            }))
                          }
                        />
                      </div>
                    ) : null}
                  </div>
                  <div className="bs-actions">
                    <C.action
                      className="bs-primary"
                      disabled={busy || !current.base_url || !current.model}
                      onClick={() => void handleSaveConnection(role)}
                    >
                      保存连接
                    </C.action>
                    <C.action
                      disabled={busy || (!current.base_url && !saved?.base_url)}
                      onClick={() => void handleTestConnection(role)}
                    >
                      测试连接
                    </C.action>
                    {saved ? (
                      <C.action
                        disabled={busy}
                        onClick={() => handleDeleteConnection(role)}
                      >
                        删除连接
                      </C.action>
                    ) : null}
                  </div>
                </div>
              );
            })}
          </section>

          <section>
            <h2>本地存储与索引 DB 配置</h2>
            <p>
              管理本地主库（SQLite 版本/FTS 词法库）与向量索引后端，支持一键同步或重建历史向量索引。修改表单后点击顶部「保存配置」生效。
            </p>
            {snapshot?.stats?.db ? (
              <div className="bs-host" style={{ marginTop: 10 }}>
                <p>
                  主库：{snapshot.stats.db.storageMode === "sqlite" ? "SQLite" : "纯内存"} ·{" "}
                  {snapshot.stats.db.sqlitePath}（
                  {formatBytes(snapshot.stats.db.sqliteBytes)}，
                  {snapshot.stats.db.versionRows} 版本 /{" "}
                  {snapshot.stats.db.lexicalRows} 词法）
                </p>
                <p>
                  向量库：
                  {snapshot.stats.db.vectorActive
                    ? `${snapshot.stats.db.vectorBackend.toUpperCase()} · ${snapshot.stats.db.vectorTarget}（${snapshot.stats.db.vectorChunks} 条${snapshot.stats.db.vectorBytes ? `，${formatBytes(snapshot.stats.db.vectorBytes)}` : ""}）`
                    : `未启用（请先配置 Embedding 连接）`}
                </p>
              </div>
            ) : null}
            <div className="bs-actions" style={{ marginTop: 10, marginBottom: 14 }}>
              <C.action
                className="bs-primary"
                disabled={busy || !snapshot?.stats?.db?.vectorActive}
                onClick={() => void handleSyncVectors()}
              >
                同步增量向量索引
              </C.action>
              <C.action
                disabled={busy || !snapshot?.stats?.db?.vectorActive}
                onClick={handleRebuildVectors}
              >
                全量重建向量索引
              </C.action>
            </div>
            <div className="bs-grid">
              <div>
                <C.choice
                  label="主索引库模式（storage_mode）"
                  value={
                    draft.host?.memory?.storage_mode ??
                    effHost?.storage_mode ??
                    "sqlite"
                  }
                  choices={["sqlite", "memory"]}
                  names={{
                    sqlite: "本地 SQLite 持久化（推荐）",
                    memory: "纯内存（不落盘，重启清空）",
                  }}
                  change={(v) =>
                    updateDraft((c) => ({
                      ...c,
                      host: {
                        memory: {
                          ...(c.host?.memory ?? {}),
                          storage_mode: v as StorageMode,
                        },
                      },
                    }))
                  }
                />
              </div>
              <div>
                <C.choice
                  label="向量索引 DB 后端（vector_backend）"
                  value={
                    draft.host?.memory?.vector_backend ??
                    effHost?.vector_backend ??
                    "sqlite"
                  }
                  choices={["sqlite", "memory", "qdrant", "milvus", "http"]}
                  names={{
                    sqlite: "本地 SQLite 向量库（默认）",
                    memory: "纯内存向量索引",
                    qdrant: "外部 Qdrant（需在下方配置连接）",
                    milvus: "外部 Milvus v2（需在下方配置连接）",
                    http: "外部 HTTP 向量服务（pgvector / 自定义网关）",
                  }}
                  change={(v) =>
                    updateDraft((c) => ({
                      ...c,
                      host: {
                        memory: {
                          ...(c.host?.memory ?? {}),
                          vector_backend: v as VectorBackend,
                        },
                      },
                    }))
                  }
                />
              </div>
              <div>
                <small>本地存储根目录（storage_root）</small>
                <C.input
                  placeholder="~/.best-memory/dsh/store"
                  value={
                    draft.host?.memory?.storage_root ??
                    effHost?.storage_root ??
                    "~/.best-memory/dsh/store"
                  }
                  onChange={(e: any) =>
                    updateDraft((c) => ({
                      ...c,
                      host: {
                        memory: {
                          ...(c.host?.memory ?? {}),
                          storage_root: extractValue(e),
                        },
                      },
                    }))
                  }
                />
              </div>
              <div>
                <small>自定义主 SQLite 路径（sqlite_path，留空用默认）</small>
                <C.input
                  placeholder="<storage_root>/memory.node.sqlite3"
                  value={
                    draft.host?.memory?.sqlite_path ??
                    effHost?.sqlite_path ??
                    ""
                  }
                  onChange={(e: any) =>
                    updateDraft((c) => ({
                      ...c,
                      host: {
                        memory: {
                          ...(c.host?.memory ?? {}),
                          sqlite_path: extractValue(e),
                        },
                      },
                    }))
                  }
                />
              </div>
              <div>
                <small>
                  自定义本地向量 SQLite 路径（vector_sqlite_path，留空用默认）
                </small>
                <C.input
                  placeholder="<storage_root>/vectors.node.sqlite3"
                  value={
                    draft.host?.memory?.vector_sqlite_path ??
                    effHost?.vector_sqlite_path ??
                    ""
                  }
                  onChange={(e: any) =>
                    updateDraft((c) => ({
                      ...c,
                      host: {
                        memory: {
                          ...(c.host?.memory ?? {}),
                          vector_sqlite_path: extractValue(e),
                        },
                      },
                    }))
                  }
                />
              </div>
              <div>
                <small>单条最大向量分块数（max_chunks_per_ref，1–1024）</small>
                <C.input
                  type="number"
                  value={String(
                    draft.host?.memory?.max_chunks_per_ref ??
                      effHost?.max_chunks_per_ref ??
                      64,
                  )}
                  onChange={(e: any) => {
                    const n = Number(extractValue(e));
                    if (Number.isFinite(n)) {
                      updateDraft((c) => ({
                        ...c,
                        host: {
                          memory: {
                            ...(c.host?.memory ?? {}),
                            max_chunks_per_ref: Math.trunc(n),
                          },
                        },
                      }));
                    }
                  }}
                />
              </div>
            </div>
          </section>

          <section>
            <h2>外部数据库与远端记忆服务接入</h2>
            {(() => {
              const cur = dbConnDrafts.vector_db;
              const saved = snapshot?.dbConnections?.vector_db;
              const provider = (cur.provider as ExternalVectorProvider) || "qdrant";
              return (
                <div className="bs-host" style={{ marginTop: 10, padding: 16 }}>
                  <div className="bs-grant">
                    <div>
                      <strong>外部向量数据库（Qdrant / Milvus / HTTP）</strong>
                      <small>
                        当上方向量后端选择外部数据库时生效，查询侧强制执行租户与空间权限校验。
                      </small>
                    </div>
                    <small>
                      {saved?.base_url
                        ? `已配置 · ${saved.provider ?? "qdrant"} · ${saved.collection ?? "best_memory"}${saved.has_api_key ? " · 凭据已保存" : ""}`
                        : "未配置（使用本地向量库）"}
                    </small>
                  </div>
                  <div className="bs-grid">
                    <div>
                      <C.choice
                        label="数据库类型（provider）"
                        value={provider}
                        choices={["qdrant", "milvus", "http"]}
                        names={{
                          qdrant: "Qdrant（REST API）",
                          milvus: "Milvus（v2 RESTful API）",
                          http: "通用 HTTP 向量服务（pgvector / 网关）",
                        }}
                        change={(v) =>
                          setDbConnDrafts((prev) => ({
                            ...prev,
                            vector_db: {
                              ...prev.vector_db,
                              provider: v as ExternalVectorProvider,
                            },
                          }))
                        }
                      />
                    </div>
                    <div>
                      <small>服务地址（Base URL）</small>
                      <C.input
                        placeholder={
                          provider === "qdrant"
                            ? "http://127.0.0.1:6333"
                            : provider === "milvus"
                              ? "http://127.0.0.1:19530"
                              : "http://127.0.0.1:8090"
                        }
                        value={cur.base_url}
                        onChange={(e: any) =>
                          setDbConnDrafts((prev) => ({
                            ...prev,
                            vector_db: {
                              ...prev.vector_db,
                              base_url: extractValue(e),
                            },
                          }))
                        }
                      />
                    </div>
                    <div>
                      <small>集合名称（Collection）</small>
                      <C.input
                        placeholder="best_memory"
                        value={cur.collection ?? ""}
                        onChange={(e: any) =>
                          setDbConnDrafts((prev) => ({
                            ...prev,
                            vector_db: {
                              ...prev.vector_db,
                              collection: extractValue(e),
                            },
                          }))
                        }
                      />
                    </div>
                    {provider === "milvus" ? (
                      <div>
                        <small>数据库名称（dbName，可选）</small>
                        <C.input
                          placeholder="default"
                          value={cur.db_name ?? ""}
                          onChange={(e: any) =>
                            setDbConnDrafts((prev) => ({
                              ...prev,
                              vector_db: {
                                ...prev.vector_db,
                                db_name: extractValue(e),
                              },
                            }))
                          }
                        />
                      </div>
                    ) : null}
                    <div>
                      <small>向量维度（可选，留空自动推断）</small>
                      <C.input
                        type="number"
                        placeholder="1792"
                        value={cur.dimension ? String(cur.dimension) : ""}
                        onChange={(e: any) => {
                          const raw = extractValue(e).trim();
                          const n = raw ? Number(raw) : undefined;
                          setDbConnDrafts((prev) => ({
                            ...prev,
                            vector_db: {
                              ...prev.vector_db,
                              dimension:
                                n && Number.isFinite(n) ? Math.trunc(n) : undefined,
                            },
                          }));
                        }}
                      />
                    </div>
                    <div>
                      <small>API Key / Token（留空沿用已保存凭据）</small>
                      <C.input
                        type="password"
                        placeholder={
                          saved?.has_api_key ? "••••••••（已保存）" : "可选"
                        }
                        value={cur.api_key ?? ""}
                        onChange={(e: any) =>
                          setDbConnDrafts((prev) => ({
                            ...prev,
                            vector_db: {
                              ...prev.vector_db,
                              api_key: extractValue(e),
                            },
                          }))
                        }
                      />
                    </div>
                  </div>
                  <div className="bs-actions">
                    <C.action
                      className="bs-primary"
                      disabled={busy || !cur.base_url.trim()}
                      onClick={() => void handleSaveDbConnection("vector_db")}
                    >
                      保存向量库连接
                    </C.action>
                    <C.action
                      disabled={busy || (!cur.base_url.trim() && !saved?.base_url)}
                      onClick={() => void handleTestDbConnection("vector_db")}
                    >
                      测试连通性
                    </C.action>
                    {saved ? (
                      <C.action
                        disabled={busy}
                        onClick={() => handleDeleteDbConnection("vector_db")}
                      >
                        删除连接
                      </C.action>
                    ) : null}
                  </div>
                </div>
              );
            })()}

            {(() => {
              const cur = dbConnDrafts.remote_http;
              const saved = snapshot?.dbConnections?.remote_http;
              return (
                <div className="bs-host" style={{ marginTop: 12, padding: 16 }}>
                  <div className="bs-grant">
                    <div>
                      <strong>远端 BestMemory HTTP 服务（可选）</strong>
                      <small>
                        用于跨进程共享独立部署的 BestMemory HTTP 服务并进行健康检查。
                      </small>
                    </div>
                    <small>
                      {saved?.base_url
                        ? `已配置 · ${saved.base_url}${saved.has_api_key ? " · 令牌已保存" : ""}`
                        : "未配置（使用本机嵌入式引擎）"}
                    </small>
                  </div>
                  <div className="bs-grid">
                    <div>
                      <small>服务地址（Base URL）</small>
                      <C.input
                        placeholder="http://127.0.0.1:8787"
                        value={cur.base_url}
                        onChange={(e: any) =>
                          setDbConnDrafts((prev) => ({
                            ...prev,
                            remote_http: {
                              ...prev.remote_http,
                              base_url: extractValue(e),
                            },
                          }))
                        }
                      />
                    </div>
                    <div>
                      <small>租户标识（tenant_id）</small>
                      <C.input
                        placeholder="dsh-owner"
                        value={cur.tenant_id ?? ""}
                        onChange={(e: any) =>
                          setDbConnDrafts((prev) => ({
                            ...prev,
                            remote_http: {
                              ...prev.remote_http,
                              tenant_id: extractValue(e),
                            },
                          }))
                        }
                      />
                    </div>
                    <div>
                      <small>Bearer Token（留空沿用已保存凭据）</small>
                      <C.input
                        type="password"
                        placeholder={
                          saved?.has_api_key ? "••••••••（已保存）" : "可选"
                        }
                        value={cur.api_key ?? ""}
                        onChange={(e: any) =>
                          setDbConnDrafts((prev) => ({
                            ...prev,
                            remote_http: {
                              ...prev.remote_http,
                              api_key: extractValue(e),
                            },
                          }))
                        }
                      />
                    </div>
                  </div>
                  <div className="bs-actions">
                    <C.action
                      className="bs-primary"
                      disabled={busy || !cur.base_url.trim()}
                      onClick={() => void handleSaveDbConnection("remote_http")}
                    >
                      保存服务连接
                    </C.action>
                    <C.action
                      disabled={busy || (!cur.base_url.trim() && !saved?.base_url)}
                      onClick={() => void handleTestDbConnection("remote_http")}
                    >
                      健康检查
                    </C.action>
                    {saved ? (
                      <C.action
                        disabled={busy}
                        onClick={() => handleDeleteDbConnection("remote_http")}
                      >
                        删除连接
                      </C.action>
                    ) : null}
                  </div>
                </div>
              );
            })()}
          </section>
        </>
      ) : null}

      {page === 2 ? (
        <>
          <section>
            <h2>内置插件管理（含目录与视图插件）</h2>
            <p>
              展示全部 {effectivePlugins.length} 个内置插件及其生效状态。修改开关后点击顶部「保存配置」生效。
            </p>
            <div className="bs-metrics">
              <div>
                <strong>{effectivePlugins.length}</strong>
                <span>内置插件总数</span>
              </div>
              <div>
                <strong>{enabledCount}</strong>
                <span>当前已开启</span>
              </div>
              <div>
                <strong>{presetCount}</strong>
                <span>预设默认开启（{activePreset}）</span>
              </div>
              <div>
                <strong>{overrideCount}</strong>
                <span>手动覆盖（开启/禁用）</span>
              </div>
            </div>

            <div className="bs-actions" style={{ marginTop: 12 }}>
              <C.choice
                label="状态"
                value={pluginStatusFilter}
                choices={["all", "enabled", "inactive", "override"]}
                names={{
                  all: `全部 (${effectivePlugins.length})`,
                  enabled: `已开启 (${enabledCount})`,
                  inactive: `未开启 (${effectivePlugins.length - enabledCount})`,
                  override: `手动覆盖 (${overrideCount})`,
                }}
                change={(v) =>
                  setPluginStatusFilter(
                    v as "all" | "enabled" | "inactive" | "override",
                  )
                }
              />
              <C.choice
                label="分组"
                value={pluginGroupFilter}
                choices={groupChoices}
                names={groupNames}
                change={setPluginGroupFilter}
              />
              <div style={{ flex: 1, minWidth: 200 }}>
                <C.input
                  placeholder="搜索插件 ID、名称、端口、分组..."
                  value={pluginQuery}
                  onChange={(e: any) => setPluginQuery(extractValue(e))}
                />
              </div>
              {overrideCount > 0 ? (
                <C.action
                  disabled={busy}
                  onClick={() => {
                    updateDraft((cur) => ({
                      ...cur,
                      memory: {
                        ...(cur.memory ?? {}),
                        enabled_plugins: [],
                        disabled_plugins: [],
                      },
                    }));
                    setMessage("已清除手动插件覆盖，点击「保存配置」恢复预设默认。");
                  }}
                >
                  清除手动覆盖
                </C.action>
              ) : null}
            </div>
          </section>

          <section>
            <h2>
              插件列表（显示 {filteredPlugins.length} / {effectivePlugins.length}）
            </h2>
            <div style={{ display: "grid", gap: 10 }}>
              {filteredPlugins.map((item) => {
                const badgeText =
                  item.source === "preset"
                    ? "已开启 · 预设"
                    : item.source === "user"
                      ? "已开启 · 手动"
                      : item.source === "disabled"
                        ? "已禁用 · 手动"
                        : "未启用";
                return (
                  <div
                    key={item.pluginId}
                    className="bs-host"
                    style={{
                      border: item.enabled
                        ? "1px solid var(--dsw-alias-brand-primary, #536bf4)"
                        : "0.5px solid var(--dsw-alias-border-l2, transparent)",
                    }}
                  >
                    <div className="bs-grant">
                      <div>
                        <strong>{item.title}</strong>{" "}
                        <code style={{ fontSize: 12 }}>{item.pluginId}</code>{" "}
                        <small
                          style={{
                            display: "inline",
                            marginLeft: 6,
                            color: item.enabled
                              ? "var(--dsw-alias-brand-primary, #536bf4)"
                              : undefined,
                          }}
                        >
                          [{badgeText}]
                        </small>
                      </div>
                      <C.action
                        className={item.enabled ? "" : "bs-primary"}
                        disabled={busy || !item.toggleable}
                        onClick={() => togglePlugin(item)}
                      >
                        {!item.toggleable
                          ? "核心必选"
                          : item.enabled
                            ? "关闭"
                            : "开启"}
                      </C.action>
                    </div>
                    <p style={{ marginTop: 4 }}>
                      {item.description || "BestMemory 内置插件"}
                    </p>
                    <small>
                      分组：{item.group} · 端口：{item.portName} ({item.port})
                      {item.bindings.length
                        ? ` · 绑定实例：${item.bindings.join(", ")}`
                        : ""}
                      {item.requires.length
                        ? ` · 必选依赖：${item.requires.join(", ")}`
                        : ""}
                    </small>
                  </div>
                );
              })}
            </div>
          </section>
        </>
      ) : null}

      {page === 3 ? (
        <>
          <section>
            <div className="bs-grant" style={{ flexWrap: "wrap", gap: 12 }}>
              <div style={{ minWidth: 260, flex: 1 }}>
                <C.choice
                  label="查看空间（仅切换数据视角，不影响全局配置）"
                  value={viewScope}
                  choices={scopeIds}
                  names={scopeNames}
                  change={(v) => {
                    viewScopeManualRef.current = true;
                    setViewScope(v);
                    setRecallResults([]);
                    setMemoryList([]);
                  }}
                  searchPlaceholder="搜索工作区 / 会话 / 全局共享"
                />
              </div>
              <div className="bs-actions">
                <C.action
                  className={browserTab === "files" ? "bs-primary" : ""}
                  onClick={() => setBrowserTab("files")}
                >
                  AI 视图（只读 VFS）
                </C.action>
                <C.action
                  className={browserTab === "storage" ? "bs-primary" : ""}
                  onClick={() => setBrowserTab("storage")}
                >
                  真实存储（宿主管理）
                </C.action>
                <C.action
                  className={browserTab === "recall" ? "bs-primary" : ""}
                  onClick={() => setBrowserTab("recall")}
                >
                  召回与写入
                </C.action>
                <C.action
                  className={browserTab === "ai" ? "bs-primary" : ""}
                  onClick={() => setBrowserTab("ai")}
                >
                  AI 上下文预览
                </C.action>
              </div>
            </div>
          </section>

          {browserTab === "files" ? (
            <section>
              <h2>AI 看到的只读文件视图（BestVFS · MemoryViewVolume）</h2>
              <p>
                严格按当前空间授权投影出的虚拟目录树（<code>/memory/*</code> 与 <code>/sources</code>），仅含有效最新版本与纯净正文，不含内部元数据与已撤回版本——所见即 AI 或沙盒挂载 <code>/memory</code> 时逐字读到的内容。
              </p>
              <MemoryFileExplorer host={host} scope={viewScope} />
            </section>
          ) : null}

          {browserTab === "storage" ? (
            <section>
              <h2>真实存储文件管理（宿主所有者视角）</h2>
              <p>
                直接查看底层 SQLite <code>versions</code> 表记录（含全部历史版本、已撤回记录、<code>claims</code>、上游证据链与原文引文坐标）以及磁盘落盘文件（<code>memory.node.sqlite3</code>、<code>vectors.node.sqlite3</code>、<code>bodies/*.md</code>）。仅宿主管理可见，绝不直接暴露给 AI。
              </p>
              <MemoryStorageExplorer
                host={host}
                scope={viewScope}
                onError={setError}
                onChanged={() => void load()}
              />
            </section>
          ) : null}

          {browserTab === "recall" ? (
            <>
              <section>
                <h2>实时召回调试</h2>
                <p>
                  在所选空间中直接运行一次授权召回，验证 BM25 / 向量 / 重排融合效果。
                </p>
                <div className="bs-actions" style={{ marginTop: 10 }}>
                  <div style={{ flex: 1, minWidth: 220 }}>
                    <C.input
                      placeholder="输入查询词，例如：项目发布规范 / 用户偏好..."
                      value={recallQuery}
                      onChange={(e: any) => setRecallQuery(extractValue(e))}
                    />
                  </div>
                  <C.action
                    className="bs-primary"
                    disabled={busy || !recallQuery.trim()}
                    onClick={() => void handleRecall()}
                  >
                    执行召回
                  </C.action>
                </div>
                {recallResults.length ? (
                  <div style={{ marginTop: 14, display: "grid", gap: 10 }}>
                    {recallResults.map((item) => (
                      <div
                        key={`${item.kind}:${item.id}:${item.version}`}
                        className="bs-host"
                      >
                        <div className="bs-grant">
                          <strong>
                            [{item.layer}] {item.title || item.id}
                          </strong>
                          <small>
                            speaker: {item.speaker} · score: {item.score.toFixed(4)}
                          </small>
                        </div>
                        <p style={{ marginTop: 6, whiteSpace: "pre-wrap" }}>
                          {item.text}
                        </p>
                      </div>
                    ))}
                  </div>
                ) : null}
              </section>

              <section>
                <h2>手动写入观察 & 列举 / 撤回记忆</h2>
                <div className="bs-grid">
                  <div>
                    <small>发言人（speaker）</small>
                    <C.input
                      value={manualSpeaker}
                      onChange={(e: any) => setManualSpeaker(extractValue(e))}
                    />
                  </div>
                  <div>
                    <small>记忆内容</small>
                    <C.input
                      placeholder="输入要记录的事实或规则..."
                      value={manualText}
                      onChange={(e: any) => setManualText(extractValue(e))}
                    />
                  </div>
                </div>
                <div className="bs-actions">
                  <C.action
                    className="bs-primary"
                    disabled={busy || !manualText.trim()}
                    onClick={() => void handleObserve()}
                  >
                    写入记忆
                  </C.action>
                  <C.action
                    disabled={busy}
                    onClick={() => void handleListMemories()}
                  >
                    列举当前空间记忆
                  </C.action>
                  <C.action
                    disabled={busy}
                    onClick={() => void handleRunDreaming()}
                  >
                    立即离线整理（Dreaming）
                  </C.action>
                </div>
                {memoryList.length ? (
                  <div style={{ marginTop: 14, display: "grid", gap: 8 }}>
                    {memoryList.map((item) => (
                      <div
                        key={`${item.kind}:${item.id}:${item.version}`}
                        className="bs-host"
                      >
                        <div className="bs-grant">
                          <strong>
                            [{item.layer}] {item.id} (v{String(item.version)})
                          </strong>
                          <div className="bs-actions">
                            <C.choice
                              label="投递"
                              value={item.deliveryMode ?? "per_turn"}
                              choices={[
                                "always_on",
                                "index_only",
                                "per_turn",
                                "pull_only",
                                "hidden",
                                ...(item.deliverySource === "manual"
                                  ? ["__auto__"]
                                  : []),
                              ]}
                              names={{
                                always_on: "常驻全文 (always_on)",
                                index_only: "常驻目录 (index_only)",
                                per_turn: "按轮召回 (per_turn)",
                                pull_only: "仅按需查 (pull_only)",
                                hidden: "隐藏原料 (hidden)",
                                __auto__: "恢复自动/默认",
                              }}
                              change={(v: string) =>
                                void handleSetDeliveryMode(item, v)
                              }
                            />
                            <C.action
                              disabled={busy}
                              onClick={() => void handleWithdraw(item)}
                            >
                              撤回
                            </C.action>
                          </div>
                        </div>
                        {item.deliveryMode ? (
                          <small style={{ display: "block", marginTop: 4 }}>
                            当前投递：{item.deliveryMode} · 来源：
                            {item.deliverySource === "manual"
                              ? "人工覆写"
                              : item.deliverySource === "auto"
                                ? "Dreaming 自动"
                                : "层默认"}
                            {item.deliveryReason
                              ? `（${item.deliveryReason}）`
                              : ""}
                          </small>
                        ) : null}
                        <p style={{ marginTop: 4 }}>{item.text}</p>
                      </div>
                    ))}
                  </div>
                ) : null}
              </section>
            </>
          ) : null}

          {browserTab === "ai" ? (
            <section>
              <h2>AI 实际看到的上下文（System Prompt 注入预览）</h2>
              <p>
                逐字展示当前空间注入给模型的 <code>best-memory:context</code> 系统提示与已暴露工具。输入模拟提问可即时预览自动召回效果。
              </p>
              <div className="bs-actions" style={{ marginTop: 10 }}>
                <div style={{ flex: 1, minWidth: 220 }}>
                  <C.input
                    placeholder="可选：输入模拟提问，实时预览自动召回拼入的上下文..."
                    value={aiPreviewQuery}
                    onChange={(e: any) => setAiPreviewQuery(extractValue(e))}
                  />
                </div>
                <C.action
                  className="bs-primary"
                  disabled={busy}
                  onClick={() => void loadAiPreview(aiPreviewQuery, viewScope)}
                >
                  刷新预览
                </C.action>
              </div>
              {aiPreview ? (
                <>
                  <div className="bs-metrics" style={{ marginTop: 12 }}>
                    <div>
                      <strong>{aiPreview.preset}</strong>
                      <span>当前预设</span>
                    </div>
                    <div>
                      <strong>{aiPreview.recalledCount} 条</strong>
                      <span>自动召回条目</span>
                    </div>
                    <div>
                      <strong>{aiPreview.systemPromptText.length} 字符</strong>
                      <span>注入长度</span>
                    </div>
                    <div>
                      <strong>{aiPreview.tools.length} 个</strong>
                      <span>已暴露记忆工具</span>
                    </div>
                  </div>
                  <pre
                    style={{
                      marginTop: 10,
                      padding: 12,
                      borderRadius: 8,
                      overflow: "auto",
                      maxHeight: 300,
                      whiteSpace: "pre-wrap",
                      fontSize: 12,
                      lineHeight: "18px",
                      background:
                        "var(--dsw-alias-bg-module-platform, rgba(0,0,0,0.04))",
                    }}
                  >
                    {aiPreview.systemPromptText ||
                      "（当前已禁用 BestMemory，不会注入任何记忆上下文）"}
                  </pre>
                  {aiPreview.tools.length ? (
                    <div style={{ marginTop: 10 }}>
                      <small>已向 AI 暴露的授权记忆工具：</small>
                      <div className="bs-actions" style={{ marginTop: 6 }}>
                        {aiPreview.tools.map((t) => (
                          <code
                            key={t.name}
                            title={t.description}
                            style={{
                              padding: "3px 8px",
                              borderRadius: 6,
                              fontSize: 12,
                              background:
                                "var(--dsw-alias-bg-module-platform, rgba(0,0,0,0.05))",
                            }}
                          >
                            {t.name}
                          </code>
                        ))}
                      </div>
                    </div>
                  ) : null}
                </>
              ) : null}
            </section>
          ) : null}
        </>
      ) : null}

      {page === 4 ? (
        <>
          <section>
            <h2>TOML 源码配置</h2>
            <p>
              表单与 TOML 共用同一份全局草稿（保存路径：<code>{snapshot?.configPath ?? "~/.best-memory/dsh/global.toml"}</code>）。可先点「预览生效配置」核对，再点顶部「保存配置」。
            </p>
            <textarea
              className="bm-textarea"
              style={{
                width: "100%",
                minHeight: 240,
                marginTop: 10,
                padding: 12,
                fontFamily: "monospace",
                fontSize: 13,
                borderRadius: 8,
                border: "1px solid var(--dsw-alias-border-l2, #d0d7de)",
                background: "var(--dsw-alias-bg-module-platform, transparent)",
                color: "inherit",
              }}
              value={tomlText}
              onChange={(e) => setTomlText(e.target.value)}
            />
            <div className="bs-actions" style={{ marginTop: 10 }}>
              <C.action disabled={busy} onClick={() => void handlePreview()}>
                预览生效配置
              </C.action>
              <C.action disabled={busy} onClick={handleDownloadToml}>
                下载 TOML
              </C.action>
            </div>
            {previewText ? (
              <pre
                style={{
                  marginTop: 12,
                  padding: 12,
                  borderRadius: 8,
                  overflow: "auto",
                  background:
                    "var(--dsw-alias-bg-module-platform, rgba(0,0,0,0.04))",
                }}
              >
                {previewText}
              </pre>
            ) : null}
          </section>

          <section>
            <h2>宿主诊断日志</h2>
            {snapshot?.recentDiagnostics?.length ? (
              <pre
                style={{
                  marginTop: 8,
                  padding: 12,
                  borderRadius: 8,
                  overflow: "auto",
                  maxHeight: 240,
                  fontSize: 12,
                  lineHeight: "18px",
                  background:
                    "var(--dsw-alias-bg-module-platform, rgba(0,0,0,0.04))",
                }}
              >
                {snapshot.recentDiagnostics.join(String.fromCharCode(10))}
              </pre>
            ) : (
              <p>近期无异常诊断记录。</p>
            )}
          </section>
        </>
      ) : null}

      {confirmAction ? (
        <C.confirm
          message={confirmAction.message}
          close={() => setConfirmAction(null)}
          run={confirmAction.run}
        />
      ) : null}
      {footer}
    </div>
  );
}
