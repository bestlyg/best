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
  processors: Readonly<Record<string, SpaceProcessor & { consumesLayers?: readonly string[]; producesLayers?: readonly string[] }>>;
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
    const consumes = normalizeLayers(proc.consumesLayers ?? (proc.sourceOnly ? [SOURCE_LAYER] : []));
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
      for (const producer of producersByLayer.get(layer) ?? []) {
        if (producer === node.name) continue;
        const pi = eagerIndex.get(producer);
        if (pi !== undefined && pi > ci) {
          eagerOrderIssues.push({ consumer: node.name, producer, layer });
        }
      }
    }
  }

  // Kahn topological sort
  const indegree = new Map<string, number>(nodes.map((n) => [n.name, 0]));
  const edges = new Map<string, Set<string>>(nodes.map((n) => [n.name, new Set()]));
  for (const consumer of nodes) {
    for (const layer of consumer.consumesLayers) {
      for (const producer of producersByLayer.get(layer) ?? []) {
        if (producer !== consumer.name && !edges.get(producer)!.has(consumer.name)) {
          edges.get(producer)!.add(consumer.name);
          indegree.set(consumer.name, (indegree.get(consumer.name) ?? 0) + 1);
        }
      }
    }
  }
  const queue = nodes.filter((n) => indegree.get(n.name) === 0).map((n) => n.name);
  const topologicalOrder: string[] = [];
  while (queue.length) {
    const cur = queue.shift()!;
    topologicalOrder.push(cur);
    for (const nxt of edges.get(cur) ?? []) {
      const nextDeg = (indegree.get(nxt) ?? 1) - 1;
      indegree.set(nxt, nextDeg);
      if (nextDeg === 0) queue.push(nxt);
    }
  }
  for (const n of nodes) {
    if (!topologicalOrder.includes(n.name)) topologicalOrder.push(n.name);
  }

  const report: LayerContractReport = {
    producedLayers: produced,
    externalLayers: ext,
    nodes,
    missingUpstream,
    eagerOrderIssues,
    topologicalOrder,
    get ok() {
      return !missingUpstream.length && !eagerOrderIssues.length;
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
      return parts.join("; ");
    },
  };
  if (options.strict && !report.ok) {
    throw Error(`Layer contract violation: ${report.summary()}`);
  }
  return report;
}
