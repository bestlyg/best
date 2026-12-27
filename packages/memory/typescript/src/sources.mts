import {
  type Source,
  type SourceQuery,
  type SourceConnection,
  type SourcePolicy,
  type ReadScope,
  type SourceRef,
  PermissionDenied,
  ProviderUnavailable,
  nonempty,
  refKey,
  spaceKey,
} from "./models.mjs";
import type { SourceProvider } from "./ports.mjs";

const defaults: SourcePolicy = {
  persistReference: true,
  persistContent: true,
  indexContent: true,
  persistDerivations: true,
  recheckAccessOnUse: false,
};
export class InlineSourceProvider implements SourceProvider {
  providerId = "inline";
  async readMany(
    _: SourceConnection,
    rows: readonly Source[],
    scope: ReadScope,
  ) {
    return rows.map((row) => ({
      ref: row.ref,
      status: !scope.canRead(row.ref.space)
        ? ("denied" as const)
        : row.withdrawn
          ? ("deleted" as const)
          : row.text == null
            ? ("no_content" as const)
            : ("ok" as const),
      text:
        scope.canRead(row.ref.space) && !row.withdrawn
          ? (row.text ?? undefined)
          : undefined,
      actualVersion: row.ref.sourceVersion,
    }));
  }
}
export class Sources {
  #connections = new Map<
    string,
    {
      connection: SourceConnection;
      provider: SourceProvider;
      policy: SourcePolicy;
    }
  >();
  constructor(
    connections: readonly SourceConnection[] = [
      { connectionId: "inline", providerId: "inline" },
    ],
    providers: readonly SourceProvider[] = [],
  ) {
    const registry = new Map<string, SourceProvider>();
    for (const p of providers) {
      if (registry.has(p.providerId)) throw Error("Duplicate source provider");
      registry.set(p.providerId, p);
    }
    if (!registry.has("inline")) {
      registry.set("inline", new InlineSourceProvider());
    }
    for (const c of connections) {
      nonempty(c.connectionId);
      const provider = registry.get(c.providerId);
      if (!provider || this.#connections.has(c.connectionId))
        throw Error("Missing provider or duplicate connection");
      const policy = { ...defaults, ...c.policy };
      if (
        Object.entries(policy).some(
          ([k, v]) => !Object.hasOwn(defaults, k) || typeof v !== "boolean",
        )
      )
        throw Error("Invalid source policy");
      this.#connections.set(c.connectionId, {
        connection: structuredClone(c),
        provider,
        policy: Object.freeze(policy),
      });
    }
  }
  get(id: string) {
    const value = this.#connections.get(id);
    if (!value) throw Error("Unknown source connection");
    return value;
  }
  allowsModel(refs: SourceRef[]) {
    return refs.every((ref) => {
      const p = this.get(ref.connectionId).policy;
      return (
        p.indexContent &&
        p.persistReference &&
        p.persistContent &&
        p.persistDerivations
      );
    });
  }
  async query(scope: ReadScope, request: SourceQuery) {
    if (!scope.canRead(request.space))
      throw new PermissionDenied("Missing read grant");
    const { connection, provider } = this.get(request.connectionId);
    if (!provider.query) throw Error("Provider does not support live search");
    const rows = await provider.query(
      structuredClone(connection),
      structuredClone(request),
      scope.narrow([request.space]),
    );
    for (const row of rows) {
      if (
        row.ref.connectionId !== request.connectionId ||
        spaceKey(row.ref.space) !== spaceKey(request.space)
      )
        throw new PermissionDenied("Provider exceeded query scope");
      provider.validateLocator?.(row.locator ?? {});
    }
    return rows.filter((r) => !r.withdrawn);
  }
  async read(scope: ReadScope, rows: Source[], strict = false) {
    const ready = new Map<string, string>();
    const groups = new Map<string, Source[]>();
    for (const row of rows) {
      if (row.withdrawn || !scope.canRead(row.ref.space)) continue;
      const { policy } = this.get(row.ref.connectionId);
      if (
        row.text != null &&
        policy.persistContent &&
        !policy.recheckAccessOnUse
      ) {
        ready.set(refKey(row.ref), row.text);
        continue;
      }
      const key = JSON.stringify([
        spaceKey(row.ref.space),
        row.ref.connectionId,
      ]);
      const group = groups.get(key) ?? [];
      group.push(row);
      groups.set(key, group);
    }
    for (const group of groups.values()) {
      const { connection, provider } = this.get(group[0].ref.connectionId);
      const pending = new Set(group.map((r) => refKey(r.ref)));
      const results = await provider.readMany(
        structuredClone(connection),
        structuredClone(group),
        scope.narrow([group[0].ref.space]),
      );
      for (const item of results) {
        const key = refKey(item.ref);
        if (!pending.delete(key))
          throw Error("Unexpected or duplicate provider result");
        if (strict && item.status === "unavailable")
          throw new ProviderUnavailable("Source temporarily unavailable");
        if (
          item.status === "ok" &&
          item.actualVersion === item.ref.sourceVersion &&
          typeof item.text === "string"
        )
          ready.set(key, item.text);
      }
      if (pending.size) throw Error("Missing provider result");
    }
    return ready;
  }
}
