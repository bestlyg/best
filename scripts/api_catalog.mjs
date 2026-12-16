import { readFileSync } from "node:fs";

// The reference indexes set the order of both the sidebar and the
// previous/next links. Details and search data are keyed by the same slugs.
export function apiCatalog(language) {
  const path =
    language === "toml" ? "docs/toml.mdx" : "docs/api/" + language + ".mdx";
  const groups = [];
  const names = new Set();
  const slugs = new Set();
  for (const line of readFileSync(path, "utf8").split("\n")) {
    if (line.startsWith("### "))
      groups.push({ title: line.slice(4), items: [] });
    if (!line.startsWith("- [")) continue;
    const link = /^- \[([\w.*]+)\]\(\.\/(\w+)\/([a-z0-9-]+)\) (.+)$/.exec(line);
    if (!link || link[2] !== language || !groups.length)
      throw Error(path + " invalid catalog entry: " + line);
    const [, key, , slug, summary] = link;
    if (names.has(key) || slugs.has(slug))
      throw Error(path + " duplicate catalog entry: " + line);
    names.add(key);
    slugs.add(slug);
    groups.at(-1).items.push({ key, slug, summary });
  }
  if (!groups.length || groups.some((group) => !group.items.length))
    throw Error(path + " empty API group");
  return groups;
}
