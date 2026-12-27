// Install @best-memory/dsh into a DSH Web profile using local packed tarballs.
import { execFileSync } from "node:child_process";
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  readFileSync,
  realpathSync,
  writeFileSync,
} from "node:fs";
import { homedir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";

const NL = String.fromCharCode(10);

export const manifest = JSON.parse(
  readFileSync(new URL("../adapters/dsh-memory/package.json", import.meta.url)),
);

export function installLocal(run, profile, dir, packs) {
  const memVersion = JSON.parse(
    readFileSync(
      new URL("../packages/memory/typescript/package.json", import.meta.url),
    ),
  ).version;
  const vfsVersion = JSON.parse(
    readFileSync(
      new URL("../packages/vfs/typescript/package.json", import.meta.url),
    ),
  ).version;
  const tarballs = [
    join(packs, `best-memory-${memVersion}.tgz`),
    join(packs, `best-memory-ui-${manifest.version}.tgz`),
    join(packs, `best-memory-dsh-${manifest.version}.tgz`),
    join(packs, `best-vfs-${vfsVersion}.tgz`),
  ];
  const data = JSON.parse(readFileSync(join(dir, "package.json"), "utf8"));
  if (!data.dsh.profile.bundles.includes("@deepseek-ai/dsh-web-app")) {
    throw Error("Expected a DSH Web profile");
  }
  const workspace = join(dir, "pnpm-workspace.yaml");
  const original = readFileSync(workspace, "utf8");
  const local = join(dir, "best-memory-packs");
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

  const additions = [
    `  "best-memory": ${JSON.stringify("file:" + sdk)}`,
    `  "@best-memory/ui": ${JSON.stringify("file:" + ui)}`,
  ];
  if (!original.includes('"best-vfs":')) {
    additions.push(`  "best-vfs": ${JSON.stringify("file:" + vfs)}`);
  }
  const hasOverrides = new RegExp("^[ " + String.fromCharCode(9) + "]*overrides:", "m").test(
    original,
  );
  const nextWorkspace = hasOverrides
    ? original.replace(
        new RegExp("^[ " + String.fromCharCode(9) + "]*overrides:[ " + String.fromCharCode(9) + "]*" + String.fromCharCode(13) + "?" + NL, "m"),
        "overrides:" + NL + additions.join(NL) + NL,
      )
    : original + NL + "overrides:" + NL + additions.join(NL) + NL;
  writeFileSync(workspace, nextWorkspace);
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
    const loaded = JSON.parse(readFileSync(join(dir, "package.json"), "utf8"));
    if (!loaded.dsh.profile.bundles.includes(manifest.name)) {
      throw Error("DSH did not enable " + manifest.name);
    }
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
  if (!manifest.engines.dsh.split(" || ").includes(runtime)) {
    throw Error("Unsupported DSH version " + runtime);
  }
  const profile = process.argv[2] || "best-memory";
  if (!/^[a-z0-9][a-z0-9_-]*$/i.test(profile)) {
    throw Error("Invalid profile name");
  }
  const dir = resolve(
    process.env.DSH_HOME || join(homedir(), ".dsh"),
    "profiles",
    profile,
  );
  if (!existsSync(dir)) {
    run("--profile", profile, "--from-default-profile", "web", "--dump-config");
  }
  installLocal(run, profile, dir, resolve("dist/memory-dsh-packs"));
  console.log(
    `Installed ${manifest.name} ${manifest.version} in ${dir}${NL}Start with dsh --profile ${profile}`,
  );
}
