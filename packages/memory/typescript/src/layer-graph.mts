import type { SpaceProcessor } from "./ports.mjs";

export const SOURCE_LAYER = "source";

export interface LayerNode {
  name: string;
  pluginId: string;
  role: "processor" | "producer";
  consumesLayers: readonly string[];
  producesLayers: readonly string[];
  eager: boolean;
}

export interface MissingUpstream {
  processor: string;
  pluginId: string;
  missingLayers: readonly string[];
}

export interface EagerOrderIssue {
  consumer: string;
  producer: string;
  layer: string;
}

export interface LayerContractReport {
  producedLayers: readonly string[];
  externalLayers: readonly string[];
  nodes: readonly LayerNode[];
  missingUpstream: readonly MissingUpstream[];
  eagerOrderIssues: readonly EagerOrderIssue[];
  topologicalOrder: readonly string[];
  unreachable: readonly string[];
  readonly ok: boolean;
  summary(): string;
}

function normalizeLayers(raw: unknown): string[] {
  if (!Array.isArray(raw)) return [];
  const seen = new Set<string>();
  const out: string[] = [];
  for (const item of raw) {
    if (typeof item === "string" && item && !seen.has(item)) {
      seen.add(item);
      out.push(item);
    }
  }
  return out;
}

export function validateLayerContracts(options: {
  processors: Readonly<
    Record<
      string,
      SpaceProcessor & {
        consumesLayers?: readonly string[];
        producesLayers?: readonly string[];
      }
    >
  >;
  eagerProcessors?: readonly string[];
  externalLayers?: readonly string[];
  strict?: boolean;
}): LayerContractReport {
  const ext = normalizeLayers([...(options.externalLayers ?? [])]);
  const eagerList = [...(options.eagerProcessors ?? [])];
  const eagerSet = new Set(eagerList);
  const produced = [SOURCE_LAYER, ...ext];
  const producedSet = new Set(produced);
  const nodes: LayerNode[] = [];

  for (const [name, proc] of Object.entries(options.processors)) {
    const consumes = normalizeLayers(
      proc.consumesLayers ?? (proc.sourceOnly ? [SOURCE_LAYER] : []),
    );
    const produces = normalizeLayers(proc.producesLayers ?? []);
    nodes.push({
      name,
      pluginId: proc.constructor?.name ?? name,
      role: "processor",
      consumesLayers: consumes,
      producesLayers: produces,
      eager: eagerSet.has(name),
    });
    for (const l of produces) {
      if (!producedSet.has(l)) {
        produced.push(l);
        producedSet.add(l);
      }
    }
  }

  const missingUpstream: MissingUpstream[] = [];
  for (const node of nodes) {
    if (!node.consumesLayers.length) continue;
    const unmet = node.consumesLayers.filter((l) => !producedSet.has(l));
    if (unmet.length) {
      missingUpstream.push({
        processor: node.name,
        pluginId: node.pluginId,
        missingLayers: unmet,
      });
    }
  }

  const producersByLayer = new Map<string, string[]>();
  for (const node of nodes) {
    for (const l of node.producesLayers) {
      const list = producersByLayer.get(l) ?? [];
      list.push(node.name);
      producersByLayer.set(l, list);
    }
  }

  const eagerOrderIssues: EagerOrderIssue[] = [];
  const eagerIndex = new Map(eagerList.map((n, i) => [n, i]));
  for (const node of nodes) {
    if (!node.eager) continue;
    const ci = eagerIndex.get(node.name) ?? -1;
    for (const layer of node.consumesLayers) {
      if (layer === SOURCE_LAYER || ext.includes(layer)) continue;
      const scheduled = (producersByLayer.get(layer) ?? []).filter(
        (producer) => producer !== node.name && eagerIndex.has(producer),
      );
      if (!scheduled.some((producer) => eagerIndex.get(producer)! < ci)) {
        for (const producer of scheduled)
          eagerOrderIssues.push({ consumer: node.name, producer, layer });
      }
    }
  }

  const available = new Set([SOURCE_LAYER, ...ext]);
  const pending = new Set(nodes);
  const topologicalOrder: string[] = [];
  for (;;) {
    const ready = [...pending].filter((node) =>
      node.consumesLayers.every((layer) => available.has(layer)),
    );
    if (!ready.length) break;
    for (const node of ready) {
      pending.delete(node);
      topologicalOrder.push(node.name);
      for (const layer of node.producesLayers) available.add(layer);
    }
  }
  const unreachable = [...pending].map((node) => node.name);

  const report: LayerContractReport = {
    producedLayers: produced,
    externalLayers: ext,
    nodes,
    missingUpstream,
    eagerOrderIssues,
    topologicalOrder,
    unreachable,
    get ok() {
      return (
        !missingUpstream.length &&
        !eagerOrderIssues.length &&
        !unreachable.length
      );
    },
    summary() {
      const parts: string[] = [];
      for (const m of missingUpstream) {
        parts.push(
          `processor '${m.processor}' (${m.pluginId}) consumes layer(s) [${m.missingLayers.join(", ")}] with no producer`,
        );
      }
      for (const issue of eagerOrderIssues) {
        parts.push(
          `eager processor '${issue.consumer}' consumes layer '${issue.layer}' before producer '${issue.producer}' runs`,
        );
      }
      if (unreachable.length && !missingUpstream.length)
        parts.push("No reachable inputs for: " + unreachable.join(", "));
      return parts.join("; ");
    },
  };
  if (options.strict && !report.ok) {
    throw Error(`Layer contract violation: ${report.summary()}`);
  }
  return report;
}
