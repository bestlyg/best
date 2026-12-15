import { execFileSync } from "node:child_process";
import { copyFileSync, chmodSync, mkdirSync, renameSync } from "node:fs";
import { fileURLToPath } from "node:url";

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
