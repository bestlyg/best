import type { Evidence, Json, MemoryRecord } from "./models.mjs";

/** An installed semantic contract. Validation sees a record with its body loaded. */
export interface LayerDefinition {
  readonly id: string;
  readonly accepts?: (record: Readonly<MemoryRecord>) => boolean;
  readonly indexes?: Readonly<Record<string, string>>;
  readonly render?: (
    record: Readonly<MemoryRecord>,
    evidence: Readonly<Evidence>,
  ) => string;
}

/** Infer the renderer's data type from a host-supplied type guard. */
export function defineDataLayer<T extends Record<string, Json>>(options: {
  id: string;
  acceptsData: (data: unknown) => data is T;
  indexes?: Readonly<Record<string, string>>;
  render?: (data: T, evidence: Readonly<Evidence>) => string;
}): LayerDefinition {
  const { id, acceptsData, indexes, render } = options;
  return {
    id,
    indexes,
    accepts: (row) => acceptsData(row.data),
    ...(render && {
      render: (row, evidence) => {
        const data = row.data;
        if (!acceptsData(data)) throw Error("Invalid layer data: " + id);
        return render(data, evidence);
      },
    }),
  };
}

export class LayerRegistry {
  readonly #definitions = new Map<string, LayerDefinition>();

  constructor(definitions: readonly LayerDefinition[]) {
    for (const def of definitions) {
      if (
        typeof def.id !== "string" ||
        !/^[a-z][a-z0-9_-]*$/.test(def.id) ||
        def.id === "source" ||
        this.#definitions.has(def.id)
      )
        throw Error("Invalid or duplicate memory layer: " + def.id);
      this.#definitions.set(
        def.id,
        Object.freeze({
          ...def,
          indexes: Object.freeze({ ...def.indexes }),
        }),
      );
    }
  }

  get(id: string) {
    return this.#definitions.get(id);
  }

  require(id: string) {
    const def = this.get(id);
    if (!def) throw Error("Unknown memory layer: " + id);
    return def;
  }

  definitions() {
    return this.#definitions.values();
  }

  status(record: MemoryRecord): Evidence["layerStatus"] {
    const definition = this.get(record.layer);
    if (!definition) return "unregistered";
    if (definition.accepts && !definition.accepts(record)) return "invalid";
    return undefined;
  }

  render(record: MemoryRecord, evidence: Evidence): string {
    const layer = this.get(record.layer);
    const loaded = { ...record, content: evidence.text };
    if (layer?.render && !evidence.layerStatus)
      return layer.render(loaded, evidence);
    const title = (evidence.title || record.title || "").trim();
    const body = evidence.text.trim();
    return title && body && !body.startsWith(title)
      ? title + ": " + body
      : body || title;
  }
}
