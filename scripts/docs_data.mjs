import { readFileSync, readdirSync, existsSync } from "node:fs";
import matter from "gray-matter";
import { apiCatalog } from "./api_catalog.mjs";

// Only names and anchor targets are needed for member search.
export function referenceData() {
  const index = {};
  for (const language of ["python", "typescript", "toml"]) {
    const directory = language === "toml" ? "toml" : `api/${language}`;
    index[language] = apiCatalog(language).flatMap(({ items }) =>
      items.map((item) => {
        const file = `docs/${directory}/${item.slug}.md`;
        const source = readFileSync(
          existsSync(file) ? file : file + "x",
          "utf8",
        );
        const members = Array.from(
          source.matchAll(
            /class(?:Name)?="api-member" id="([^"]+)" data-path="([^"]+)"/g,
          ),
          ([, id, path]) => [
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
}

export function posts() {
  return readdirSync("docs/blog")
    .filter((name) => /\.mdx?$/.test(name))
    .map((name) => {
      const {
        data: { title, date, description, order = Number.MAX_SAFE_INTEGER },
      } = matter.read("docs/blog/" + name);
      if (
        !title ||
        !description ||
        !Number.isSafeInteger(order) ||
        order < 1 ||
        typeof date !== "string" ||
        !/^\d{4}-\d{2}-\d{2}$/.test(date)
      ) {
        throw new Error(
          name +
            " needs a title, description, quoted YYYY-MM-DD date and optional positive integer order",
        );
      }
      return {
        title,
        date,
        order,
        description,
        url: "/blog/" + name.replace(/\.mdx?$/, ""),
      };
    })
    .sort(
      (a, b) =>
        b.date.localeCompare(a.date) ||
        a.order - b.order ||
        a.url.localeCompare(b.url),
    );
}
