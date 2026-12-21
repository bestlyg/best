import { build } from "esbuild";
import { copyFile, writeFile } from "node:fs/promises";
// DSH primitives are registered by its browser loader. They are not an ESM
// package that Node or a standalone bundler can import directly.
const primitives = "@deepseek-ai/dsh-client-ui-primitives/client";
// Bundle the same JS that tsc checked and emitted for the DSH SDK.
await copyFile("src/native.css", "dist/native.css");
const { outputFiles } = await build({
  entryPoints: ["dist/client.js"],
  bundle: true,
  platform: "browser",
  external: ["react", "react/*", primitives],
  loader: { ".css": "text" },
  format: "cjs",
  write: false,
});
const factory = `require => {
  const module = {exports:{}};
  const exports = module.exports;
  ${outputFiles[0].text}
  return module.exports;
}`;
await writeFile(
  "dist/web.js",
  `window.__ModuleLoader__.load({
  id: "@best-sandbox/dsh", factory: ${factory}, meta: () => ({stylesheets:{}})
});`,
);
await writeFile(
  "dist/client-module.js",
  `
import * as react from "react";
import * as jsx from "react/jsx-runtime";
const factory = ${factory};
export function createClient(primitives) {
  return factory(name => {
    if (name === "react") return react;
    if (name === "react/jsx-runtime") return jsx;
    if (name === "${primitives}") return primitives;
    throw Error("Unsupported DSH client import: " + name);
  });
}
`,
);
await writeFile(
  "dist/client-module.d.ts",
  `export declare function createClient(
  primitives: typeof import("${primitives}")
): typeof import("./client.js");\n`,
);

// Ship only the guest entry and its SDK filesystem helpers. No DSH install,
// network listener or package resolution is required inside the guest.
await build({
  entryPoints: ["src/guest.mts"],
  format: "esm",
  platform: "node",
  bundle: true,
  outfile: "dist/guest.mjs",
  external: [
    "e2b",
    "koffi",
    "opendal",
    "fflate",
    "yauzl",
    "@opentelemetry/api",
  ],
});
