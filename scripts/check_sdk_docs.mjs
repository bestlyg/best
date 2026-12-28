import { readdirSync, readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { publicExports } from "./sdk_typescript_exports.mjs";

const ts = publicExports(["sandbox", "vfs", "memory"]);
const py = JSON.parse(
  execFileSync(
    "uv",
    [
      "run",
      "--locked",
      "python",
      "-c",
      [
        "import sys,json",
        "sys.path[:0]=['packages/'+pkg+'/python/src' for pkg in ['sandbox','vfs','memory']]",
        "import best_vfs, best_sandbox, best_memory",
        "print(json.dumps({'vfs':best_vfs.__all__, 'sandbox':best_sandbox.__all__, 'memory':best_memory.__all__}))",
      ].join("; "),
    ],
    { encoding: "utf8" },
  ),
);
const errors = [];
for (const file of readdirSync("docs", { recursive: true })) {
  if (!/\.(mdx?|txt)$/.test(file) || file.startsWith("blog/")) continue;
  const source = readFileSync("docs/" + file, "utf8");
  for (const block of source.matchAll(/^```[^\r\n]*\r?\n([\s\S]*?)^```/gm)) {
    const line = source.slice(0, block.index).split("\n").length;
    const code = block[1];
    for (const [, pkg, imports] of code.matchAll(
      /^\s*from best_(vfs|sandbox|memory) import\s+(\([^)]*\)|[^\n]+)/gm,
    )) {
      const names = imports
        .replace(/[()]/g, "")
        .split(",")
        .map((part) => part.trim().split(/\s+/)[0]);
      for (const name of names)
        if (name && !py[pkg].includes(name))
          errors.push(
            `\${file}:\${line} best_\${pkg} does not export \${name}`,
          );
    }
    for (const [, imports, pkg] of code.matchAll(
      /^\s*import\s+(?:type\s+)?\{([^}]+)\}\s+from\s+["']best-(vfs|sandbox|memory)["']/gm,
    )) {
      const names = imports.split(",").map(
        (part) =>
          part
            .trim()
            .replace(/^type\s+/, "")
            .split(/\s+/)[0],
      );
      for (const name of names)
        if (name && !Object.hasOwn(ts[pkg], name))
          errors.push(
            `\${file}:\${line} best-\${pkg} does not export \${name}`,
          );
    }
  }
}
if (errors.length) throw Error(errors.join("\n"));
console.log(
  "Public SDK imports in documentation match the package entry points",
);
