import { build } from "esbuild";
import { copyFile, writeFile } from "node:fs/promises";

const primitives = "@deepseek-ai/dsh-client-ui-primitives/client";

await copyFile("src/native.css", "dist/native.css");

// 1. Self-contained Web Client bundle for DSH browser module loader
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
  id: "@best-memory/dsh", factory: ${factory}, meta: () => ({stylesheets:{}})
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
): typeof import("./client.js");
`,
);

// 2. Self-contained Host bundle so DSH can install adapters/dsh-memory directly
// via plugin_manager without requiring workspace:* overrides in the profile.
await build({
  entryPoints: ["dist/index.js"],
  bundle: true,
  platform: "node",
  format: "esm",
  outfile: "dist/host-bundle.js",
  external: [
    "@deepseek-ai/*",
    "node:*",
    "fflate",
    "yauzl",
    "opendal",
    "koffi",
    "@opentelemetry/api",
  ],
});
