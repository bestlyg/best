import { readFileSync } from "node:fs";
import { apiCatalog } from "../../../scripts/api_catalog.mjs";

type Entry = {
  key: string;
  slug: string;
  summary: string;
  members: [string, string][];
};

declare const data: Record<string, Entry[]>;
export { data };

// Keep full tables out of the landing pages. Only names and anchor targets
// are needed for member search and navigation.
export default {
  watch: [
    "../../api/*.md",
    "../../api/*/*.md",
    "../../toml.md",
    "../../toml/*.md",
  ],
  load() {
    const index: typeof data = {};
    for (const language of ["python", "typescript", "toml"]) {
      const directory = language === "toml" ? "toml" : `api/${language}`;
      index[language] = apiCatalog(language).flatMap(({ items }) =>
        items.map((item) => {
          const source = readFileSync(
            `docs/${directory}/${item.slug}.md`,
            "utf8",
          );
          const members = Array.from(
            source.matchAll(
              /class="api-member" id="([^"]+)" data-path="([^"]+)"/g,
            ),
            ([, id, path]): [string, string] => [
              path.replace(/&#(\d+);/g, (_, code) =>
                String.fromCharCode(Number(code)),
              ),
              id,
            ],
          );
          return { ...item, members };
        }),
      );
    }
    return index;
  },
};
