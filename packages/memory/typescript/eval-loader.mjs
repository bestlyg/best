import { registerHooks } from "node:module";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const packagesRoot = resolve(here, "../..");
const vfsEntry = join(packagesRoot, "vfs", "typescript", "dist", "index.mjs");
const tsDepsDir = process.env.BEST_MEMORY_TS_DEPS || "";

function tryResolveIn(baseDir, specifier) {
  if (!baseDir) return null;
  const pkgDir = join(baseDir, specifier);
  const pkgJson = join(pkgDir, "package.json");
  if (!existsSync(pkgJson)) return null;
  return pathToFileURL(pkgJson).href;
}

registerHooks({
  resolve(specifier, context, nextResolve) {
    if (specifier === "best-vfs" && existsSync(vfsEntry)) {
      return { url: pathToFileURL(vfsEntry).href, shortCircuit: true };
    }
    try {
      return nextResolve(specifier, context);
    } catch (err) {
      if (tsDepsDir && !specifier.startsWith(".") && !specifier.startsWith("/") && !specifier.startsWith("node:")) {
        const fakeParent = tryResolveIn(tsDepsDir, specifier);
        if (fakeParent) {
          return nextResolve(specifier, { ...context, parentURL: fakeParent });
        }
      }
      throw err;
    }
  },
});
