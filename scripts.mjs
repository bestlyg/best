import { copyFileSync, mkdirSync } from "node:fs";

// Resolve from this file so root and workspace lifecycle commands behave alike.
const worker = new URL(
  "./python/src/best_sandbox/_runtime/runner.py",
  import.meta.url,
);
const runtime = new URL("./typescript/runtime/", import.meta.url);
mkdirSync(runtime, { recursive: true });
copyFileSync(worker, new URL("runner.py", runtime));
