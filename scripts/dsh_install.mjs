// Keep unpublished SDK tarballs alongside a dedicated profile so removing the
// checkout or rebuilding dist/ cannot break pnpm installs in DSH.
import { execFileSync } from "node:child_process";
import {
  mkdirSync,
  copyFileSync,
  readFileSync,
  writeFileSync,
  existsSync,
  realpathSync,
} from "node:fs";
import { homedir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";

export const manifest = JSON.parse(
  readFileSync(new URL("../adapters/dsh/package.json", import.meta.url)),
);
export function installLocal(run, profile, dir, packs) {
  const tarballs = ["", "-ui", "-dsh"].map((part) =>
    join(packs, "best-sandbox" + part + "-" + manifest.version + ".tgz"),
  );
  const vfsVersion = JSON.parse(
    readFileSync(
      new URL("../packages/vfs/typescript/package.json", import.meta.url),
    ),
  ).version;
  tarballs.push(join(packs, "best-vfs-" + vfsVersion + ".tgz"));
  const data = JSON.parse(readFileSync(join(dir, "package.json")));
  if (!data.dsh.profile.bundles.includes("@deepseek-ai/dsh-web-app"))
    throw Error("Expected a DSH Web profile");
  const workspace = join(dir, "pnpm-workspace.yaml");
  const original = readFileSync(workspace, "utf8");
  if (/^[ \t]*overrides:/m.test(original))
    throw Error("Existing pnpm overrides found. Choose a fresh profile.");
  const local = join(dir, "best-sandbox-packs");
  mkdirSync(local, { recursive: true });
  const [sdk, ui, plugin, vfs] = tarballs.map((t) => {
    const hash = createHash("sha256")
      .update(readFileSync(t))
      .digest("hex")
      .slice(0, 16);
    const dest = join(local, hash + ".tgz");
    copyFileSync(t, dest);
    return realpathSync(dest);
  });
  writeFileSync(
    workspace,
    original +
      '\noverrides:\n  "best-sandbox": ' +
      JSON.stringify("file:" + sdk) +
      '\n  "@best-sandbox/ui": ' +
      JSON.stringify("file:" + ui) +
      '\n  "best-vfs": ' +
      JSON.stringify("file:" + vfs) +
      "\n",
  );
  try {
    run(
      "plugin",
      "--profile",
      profile,
      "add",
      plugin,
      "--ignore-scripts",
      "--prefer-offline",
    );
    const loaded = JSON.parse(readFileSync(join(dir, "package.json")));
    if (!loaded.dsh.profile.bundles.includes(manifest.name))
      throw Error("DSH did not enable " + manifest.name);
  } catch (err) {
    writeFileSync(workspace, original);
    throw err;
  }
}
if (
  process.argv[1] &&
  resolve(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  const cli = process.env.DSH_BIN || "dsh";
  const run = (...args) =>
    execFileSync(cli, args, {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "inherit"],
      maxBuffer: 16 << 20,
    });
  const runtime = run("--version").trim();
  if (!manifest.engines.dsh.split(" || ").includes(runtime))
    throw Error("Unsupported DSH version " + runtime);
  const profile = process.argv[2] || "best-sandbox";
  if (!/^[a-z0-9][a-z0-9_-]*$/i.test(profile))
    throw Error("Invalid profile name");
  const dir = resolve(
    process.env.DSH_HOME || join(homedir(), ".dsh"),
    "profiles",
    profile,
  );
  if (existsSync(dir))
    throw Error(
      "Profile already exists. Use a new name to avoid replacing user settings.",
    );
  run("--profile", profile, "--from-default-profile", "web", "--dump-config");
  installLocal(run, profile, dir, resolve("dist/console-packs"));
  console.log(
    "Installed " +
      manifest.name +
      " " +
      manifest.version +
      " in " +
      dir +
      "\nStart with dsh --profile " +
      profile,
  );
}
