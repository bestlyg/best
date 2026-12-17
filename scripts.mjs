import { execFileSync } from "node:child_process";
import {
  copyFileSync,
  chmodSync,
  mkdirSync,
  renameSync,
  readdirSync,
  unlinkSync,
} from "node:fs";
import { fileURLToPath } from "node:url";

if (!process.argv.includes("--sdk-only")) {
  const crate = new URL("./runtime/", import.meta.url);
  const bin =
    "best-sandbox-runner" + (process.platform === "win32" ? ".exe" : "");
  const target = new URL("target/", crate);
  execFileSync(
    "cargo",
    ["build", "--release", "--locked", "--target-dir", fileURLToPath(target)],
    {
      cwd: crate,
      stdio: "inherit",
    },
  );
  const dir = new URL(
    `./typescript/runtime/${process.platform}-${process.arch}/`,
    import.meta.url,
  );
  mkdirSync(dir, { recursive: true });
  const dest = new URL(bin, dir);
  // Replace atomically so a running Linux session can keep using the old inode.
  const staged = new URL(".runner-" + process.pid, dir);
  copyFileSync(new URL("release/" + bin, target), staged);
  chmodSync(staged, 0o755);
  renameSync(staged, dest);
}

// tsc leaves removed entry points in dist. Keep them out of local tarballs.
const sources = new Set(
  readdirSync(new URL("./typescript/src/", import.meta.url)),
);
const dist = new URL("./typescript/dist/", import.meta.url);
mkdirSync(dist, { recursive: true });
copyFileSync(
  new URL("./python/src/best_sandbox/_guest.sh", import.meta.url),
  new URL("_guest.txt", dist),
);
for (const file of readdirSync(dist)) {
  const source = file.replace(/\.(?:mjs|d\.mts)$/, ".mts");
  if (source !== file && !sources.has(source)) unlinkSync(new URL(file, dist));
}
