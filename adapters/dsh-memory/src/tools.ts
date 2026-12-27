import { randomBytes } from "node:crypto";
import type { Context } from "@deepseek-ai/cordis";
import { defineTool } from "@deepseek-ai/dsh-tools";
import { isSource } from "best-memory";
import type { MemoryHost } from "./host.js";

function sessionContext(exec: any): {
  scope: string;
  sessionId?: string;
  workspacePath?: string;
} {
  const session = exec?.agent?.session;
  const sessionId = session?.id as string | undefined;
  const cwd = session?.header?.cwd as string | undefined;
  return {
    scope: sessionId ? `session:${sessionId}` : "global",
    sessionId,
    workspacePath: cwd,
  };
}

export function registerMemoryTools(ctx: Context, host: MemoryHost): () => void {
  const tools = (ctx as any).tools;
  if (!tools?.register) return () => {};
  const disposers: (() => void)[] = [];

  disposers.push(
    tools.register(
      defineTool({
        name: "memory_recall",
        host: "independent",
        description:
          "Recall authorized, verifiable evidence from BestMemory for the current workspace/session scope. Returns exact citations (source or memory layer, version, speaker, score, and text).",
        parameters: {
          query: {
            type: "string",
            required: true,
            description: "Natural language query to search in BestMemory.",
          },
          budget: {
            type: "integer",
            description: "Optional character budget override (512..200000).",
          },
          limit: {
            type: "integer",
            description: "Optional maximum number of evidence items (1..50).",
          },
        },
        output: {
          schema: { type: "string" },
          render: (_args, value) => [{ type: "text", text: String(value) }],
        },
        presentCall: (args: any) => ({
          card: "generic",
          title: `召回记忆：${String(args?.query ?? "").slice(0, 48)}`,
          kind: "search",
          rawInput: args,
        }),
        async execute(args: any, exec: any) {
          const info = sessionContext(exec);
          const hits = await host.recallFor({
            ...info,
            query: String(args.query),
            budget: typeof args.budget === "number" ? args.budget : undefined,
            limit: typeof args.limit === "number" ? args.limit : undefined,
          });
          if (!hits.length) {
            return JSON.stringify({ count: 0, items: [] }, null, 2);
          }
          return JSON.stringify(
            {
              count: hits.length,
              items: hits.map((h) => ({
                kind: isSource(h.ref) ? "source" : "memory",
                id: isSource(h.ref) ? h.ref.sourceId : h.ref.memoryId,
                version: isSource(h.ref) ? h.ref.sourceVersion : h.ref.version,
                layer: h.layer ?? "source",
                title: h.title,
                speaker: h.speaker,
                score: Number(h.score.toFixed(4)),
                occurredAt: h.occurredAt ?? null,
                text: h.text,
              })),
            },
            null,
            2,
          );
        },
      }),
    ),
  );

  disposers.push(
    tools.register(
      defineTool({
        name: "memory_observe",
        host: "independent",
        description:
          "Record a durable, traceable observation into BestMemory for the current workspace/session scope so future turns and sessions can recall it with exact provenance.",
        parameters: {
          text: {
            type: "string",
            required: true,
            description: "Content to remember (user preference, decision, rule, or fact).",
          },
          speaker: {
            type: "string",
            description: "Speaker attribution (default: user).",
          },
          source_id: {
            type: "string",
            description: "Optional stable source ID for idempotent updates.",
          },
        },
        output: {
          schema: { type: "string" },
          render: (_args, value) => [{ type: "text", text: String(value) }],
        },
        presentCall: (args: any) => ({
          card: "generic",
          title: "写入记忆",
          kind: "edit",
          rawInput: args,
        }),
        async execute(args: any, exec: any) {
          const info = sessionContext(exec);
          const sourceId =
            typeof args.source_id === "string" && args.source_id.trim()
              ? args.source_id.trim()
              : `agent-${Date.now()}-${randomBytes(4).toString("hex")}`;
          const receipts = await host.observeMessage({
            ...info,
            sourceId,
            speaker:
              typeof args.speaker === "string" && args.speaker.trim()
                ? args.speaker.trim()
                : "user",
            text: String(args.text),
          });
          return JSON.stringify(
            {
              recorded: true,
              source_id: sourceId,
              receipts: receipts.length,
            },
            null,
            2,
          );
        },
      }),
    ),
  );

  disposers.push(
    tools.register(
      defineTool({
        name: "memory_facts",
        host: "independent",
        description:
          "Query resolved, conflict-free structured facts from BestMemory in the current authorized scope.",
        parameters: {
          subject: { type: "string", description: "Optional subject filter." },
          predicate: { type: "string", description: "Optional predicate filter." },
        },
        output: {
          schema: { type: "string" },
          render: (_args, value) => [{ type: "text", text: String(value) }],
        },
        presentCall: (args: any) => ({
          card: "generic",
          title: "查询结构化事实",
          kind: "read",
          rawInput: args,
        }),
        async execute(args: any, exec: any) {
          const info = sessionContext(exec);
          const facts = await host.readFactsFor({
            ...info,
            subject: typeof args.subject === "string" ? args.subject : undefined,
            predicate:
              typeof args.predicate === "string" ? args.predicate : undefined,
          });
          return JSON.stringify(
            {
              count: facts.length,
              facts: facts.map((f) => ({
                id: f.ref.memoryId,
                version: f.ref.version,
                subject: f.subject,
                predicate: f.claim.predicate,
                value: f.claim.value,
                quote: f.evidence.text,
              })),
            },
            null,
            2,
          );
        },
      }),
    ),
  );

  disposers.push(
    tools.register(
      defineTool({
        name: "memory_withdraw",
        host: "independent",
        description:
          "Withdraw a previously recorded source or memory version so it and its derivations immediately stop appearing in recall.",
        parameters: {
          kind: {
            type: "string",
            required: true,
            enum: ["source", "memory"],
            description: "Whether to withdraw a source or a derived memory record.",
          },
          id: {
            type: "string",
            required: true,
            description: "The source_id or memory_id returned by memory_recall/memory_observe.",
          },
          version: {
            type: "string",
            required: true,
            description: "The current version string or integer.",
          },
        },
        output: {
          schema: { type: "string" },
          render: (_args, value) => [{ type: "text", text: String(value) }],
        },
        presentCall: (args: any) => ({
          card: "generic",
          title: `撤回记忆：${String(args?.id ?? "")}`,
          kind: "delete",
          rawInput: args,
        }),
        async execute(args: any, exec: any) {
          const info = sessionContext(exec);
          await host.withdrawFor({
            ...info,
            kind: args.kind === "memory" ? "memory" : "source",
            id: String(args.id),
            version: args.version,
          });
          return JSON.stringify({ withdrawn: true, id: args.id }, null, 2);
        },
      }),
    ),
  );

  disposers.push(
    tools.register(
      defineTool({
        name: "memory_status",
        host: "independent",
        description:
          "Inspect the active BestMemory preset, space identity, storage statistics, and setup guidance (DSH 侧栏 → 记忆配置).",
        parameters: {},
        output: {
          schema: { type: "string" },
          render: (_args, value) => [{ type: "text", text: String(value) }],
        },
        presentCall: () => ({
          card: "generic",
          title: "查看记忆引擎状态",
          kind: "read",
        }),
        async execute(_args: any, exec: any) {
          const info = sessionContext(exec);
          host.registerSessionWorkspace(info.sessionId, info.workspacePath);
          const snap = (await host.request({
            op: "snapshot",
            scope: info.scope,
          })) as any;
          return JSON.stringify(
            {
              ui: "DSH 左侧栏 → 记忆配置",
              preset: snap.effective.memory.preset,
              enabled: snap.effective.host.memory.enabled,
              auto_observe: snap.effective.host.memory.auto_observe,
              auto_recall: snap.effective.host.memory.auto_recall,
              space: `${snap.stats.tenantId}/${snap.stats.spaceId}`,
              sources: snap.stats.sources,
              memories: snap.stats.memories,
              facts: snap.stats.facts,
              plugin_count: snap.stats.pluginCount,
              layer_contracts_ok: snap.stats.layerContractsOk,
            },
            null,
            2,
          );
        },
      }),
    ),
  );

  return () => {
    for (const d of disposers) d();
  };
}
