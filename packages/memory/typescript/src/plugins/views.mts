import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { createHash } from "node:crypto";
import {
  type MemoryRecord,
  type ReadScope,
  type Ref,
  type SpaceRef,
  spaceKey,
  positive,
} from "../models.mjs";
import { type Model, callModelComplete } from "../ports.mjs";
import type { SQLiteSemanticStore } from "../storage.mjs";
import type { ViewEntry, ViewPlan, ViewStrategy } from "../views.mjs";

const NL = String.fromCharCode(10);

export interface DirectoryEntry {
  name: string;
  type: "directory" | "file";
  ref?: Ref;
  description?: string;
  space?: SpaceRef;
  content?: string;
}

export interface DirectoryProvider {
  readonly providerId: string;
  list(
    scope: ReadScope,
    space: SpaceRef,
    locator: string,
  ): Promise<DirectoryEntry[]>;
  read?(
    scope: ReadScope,
    space: SpaceRef,
    path: string,
  ): Promise<string | undefined>;
}

export class SQLDirectoryProvider implements DirectoryProvider {
  readonly providerId = "sql-memory";
  constructor(readonly store: SQLiteSemanticStore) {}

  async list(
    scope: ReadScope,
    space: SpaceRef,
    locator: string,
  ): Promise<DirectoryEntry[]> {
    if (!scope.canRead(space)) return [];
    const narrowed = scope.narrow([space]);
    const rows = [...this.store.records(narrowed, locator || undefined)];
    if (!locator) {
      const layers = new Set<string>(["episode", "knowledge", "skill"]);
      for (const r of rows) layers.add(r.layer);
      return [...layers].sort().map((name) => ({ name, type: "directory" }));
    }
    return rows.map((row: MemoryRecord) => ({
      name:
        createHash("sha256")
          .update(row.ref.memoryId)
          .digest("hex")
          .slice(0, 16) + ".md",
      type: "file",
      ref: row.ref,
      description: row.title,
      space: row.ref.space,
    }));
  }
}

export class LocalDirectoryProvider implements DirectoryProvider {
  readonly providerId = "local-directory";
  readonly #roots = new Map<string, string>();

  constructor(
    roots: ReadonlyMap<string, string> | readonly { space: SpaceRef; path: string }[],
    readonly maxBytes = 1024 * 1024,
  ) {
    positive(maxBytes);
    if (roots instanceof Map) {
      for (const [k, v] of roots) this.#roots.set(k, resolve(v));
    } else {
      for (const row of roots as readonly { space: SpaceRef; path: string }[]) {
        this.#roots.set(spaceKey(row.space), resolve(row.path));
      }
    }
  }

  #resolveSafe(space: SpaceRef, rel: string): string | undefined {
    const root = this.#roots.get(spaceKey(space));
    if (!root) return undefined;
    const clean = rel.replace(/^[/]+/, "");
    const target = resolve(root, clean);
    if (target !== root && !target.startsWith(root + "/")) {
      throw Error("Path escapes configured directory root");
    }
    return target;
  }

  async list(
    scope: ReadScope,
    space: SpaceRef,
    locator: string,
  ): Promise<DirectoryEntry[]> {
    if (!scope.canRead(space)) return [];
    const target = this.#resolveSafe(space, locator);
    if (!target) return [];
    try {
      const entries = readdirSync(target, { withFileTypes: true });
      return entries
        .filter((e) => !e.name.startsWith("."))
        .sort((a, b) => a.name.localeCompare(b.name))
        .map((e) => ({
          name: e.name,
          type: e.isDirectory() ? "directory" : "file",
          space,
        }));
    } catch {
      return [];
    }
  }

  async read(
    scope: ReadScope,
    space: SpaceRef,
    path: string,
  ): Promise<string | undefined> {
    if (!scope.canRead(space)) return undefined;
    const target = this.#resolveSafe(space, path);
    if (!target) return undefined;
    const st = statSync(target);
    if (!st.isFile() || st.size > this.maxBytes) {
      throw Error("File exceeds maxBytes or is not a regular file");
    }
    return readFileSync(target, "utf8");
  }
}

export class SourceQualifiedName {
  qualify(entry: DirectoryEntry): string {
    const suffix = entry.space
      ? "@" +
        createHash("sha256")
          .update(spaceKey(entry.space))
          .digest("hex")
          .slice(0, 16)
      : "";
    if (entry.name.endsWith(".md")) {
      return entry.name.slice(0, -3) + suffix + ".md";
    }
    return entry.name + suffix;
  }
}

export class RecursiveUnion {
  merge(
    lists: readonly (readonly DirectoryEntry[])[],
    conflicts = new SourceQualifiedName(),
  ): DirectoryEntry[] {
    const byName = new Map<string, DirectoryEntry[]>();
    for (const list of lists) {
      for (const entry of list) {
        const group = byName.get(entry.name) ?? [];
        group.push(entry);
        byName.set(entry.name, group);
      }
    }
    const out: DirectoryEntry[] = [];
    for (const [name, group] of byName) {
      if (group.length === 1) {
        out.push(group[0]);
      } else if (group.every((g) => g.type === "directory")) {
        out.push({ name, type: "directory" });
      } else {
        for (const item of group) {
          out.push({
            ...item,
            name: item.type === "file" ? conflicts.qualify(item) : item.name,
          });
        }
      }
    }
    return out.sort((a, b) => a.name.localeCompare(b.name));
  }
}

export class MarkdownIndexRenderer {
  async render(path: string, entries: readonly ViewEntry[]): Promise<string> {
    const lines = [`# ${path}`, ""];
    for (const entry of entries) {
      if (entry.synthetic) continue;
      if (entry.type === "directory") {
        lines.push(`- ${entry.name}/`);
      } else {
        lines.push(
          entry.description
            ? `- ${entry.name} — ${entry.description}`
            : `- ${entry.name}`,
        );
      }
    }
    return lines.join(NL) + NL;
  }
}

export class SummaryIndexRenderer {
  constructor(
    readonly model: Model,
    readonly maxEntries = 50,
  ) {
    positive(maxEntries);
  }

  async render(path: string, entries: readonly ViewEntry[]): Promise<string> {
    const visible = entries.filter((e) => !e.synthetic).slice(0, this.maxEntries);
    if (!visible.length) return `# ${path}${NL}`;
    const summary = await callModelComplete(
      this.model,
      "Write a concise Markdown index summarizing the visible directory entries.",
      JSON.stringify({
        path,
        entries: visible.map((e) => ({
          name: e.name,
          type: e.type,
          description: e.description ?? "",
        })),
      }),
      "summary_index",
    );
    return summary.trim() ? summary : `# ${path}${NL}`;
  }
}

export class ViewService {
  constructor(
    readonly strategy: ViewStrategy | ViewPlan,
    readonly providers: readonly DirectoryProvider[],
    readonly merge: RecursiveUnion = new RecursiveUnion(),
    readonly conflicts: SourceQualifiedName = new SourceQualifiedName(),
    readonly renderer: MarkdownIndexRenderer | SummaryIndexRenderer = new MarkdownIndexRenderer(),
  ) {}

  async plan(request: unknown, scope: ReadScope): Promise<ViewPlan> {
    return typeof this.strategy === "function"
      ? await this.strategy(request, scope)
      : this.strategy;
  }

  resolvePath(root: string, name: string): string {
    return join(root, name);
  }
}
