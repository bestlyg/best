import { copyFileSync, mkdirSync, readdirSync, unlinkSync } from "node:fs";

// tsc leaves removed entry points in dist. Keep them out of local tarballs.
const sources = new Set(
  readdirSync(new URL("../packages/sandbox/typescript/src/", import.meta.url)),
);
const dist = new URL("../packages/sandbox/typescript/dist/", import.meta.url);
mkdirSync(dist, { recursive: true });
copyFileSync(
  new URL("../packages/sandbox/python/src/best_sandbox/_guest.sh", import.meta.url),
  new URL("_guest.txt", dist),
);
for (const file of readdirSync(dist)) {
  const source = file.replace(/\.(?:mjs|d\.mts)$/, ".mts");
  if (source !== file && !sources.has(source)) unlinkSync(new URL(file, dist));
}
