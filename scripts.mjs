import { cpSync, rmSync } from "node:fs";
for (const dir of ["typescript/runtime", "python/src/best_sandbox/_runtime"]) {
  rmSync(dir, { recursive: true, force: true });
  cpSync("runtime", dir, {
    recursive: true,
    filter: (p) => !p.includes("__pycache__"),
  });
}
