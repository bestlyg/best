import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../packages/sandbox/examples/", import.meta.url));
const expected = {
  backend: "report,42",
  bridge: "orders,42",
  daytona: "orders,42",
  rclone: "orders,42",
  "dsh-py": "DSH Python 42",
  "dsh-ts": "DSH 42",
  "dsh-python-ts": "DSH → Python 42",
  environment: "once\n42\nonce\nsession",
  "freehand-py": "42\n[exit 0]",
  javascript: "30",
  "langchain-middleware": "LangChain middleware 42",
  "langchain-tools": "LangChain 42",
  piagent: "Pi Agent 42",
  plugins: "plugins 1 succeeded",
  reactive: "reactive 1 failed",
  probe: { darwin: "macos ok", win32: "wsl ok", linux: "linux ok" }[
    process.platform
  ],
  volumes: "21\n42",
  quickstart: "report-1\n10",
  "typed-command": "42\n2",
};
const projects = readdirSync(root, { withFileTypes: true })
  .filter(
    (entry) =>
      entry.isDirectory() &&
      !entry.name.startsWith(".") &&
      entry.name !== "node_modules",
  )
  .map((entry) => entry.name)
  .sort();
const names = Object.keys(expected).flatMap((name) =>
  /-(py|ts)$/.test(name) ? [name] : [name + "-py", name + "-ts"],
);
assert.deepEqual(
  projects,
  names.sort(),
  "Keep every example in the launch matrix",
);

for (const project of projects) {
  const cwd = join(root, project);
  const python = project.endsWith("-py");
  assert.equal(existsSync(join(cwd, "pyproject.toml")), python, project);
  assert.equal(existsSync(join(cwd, "package.json")), !python, project);
  // Use the active pnpm entry point on Windows instead of executing a .cmd shim.
  const cli =
    process.platform === "win32" &&
    /\.[cm]?js$/i.test(process.env.npm_execpath ?? "")
      ? process.env.npm_execpath
      : undefined;
  const output = execFileSync(
    python ? "uv" : cli ? process.execPath : "pnpm",
    python
      ? ["run", "--isolated", "--no-dev", "--locked", "python", "main.py"]
      : [...(cli ? [cli] : []), "--silent", "start"],
    {
      cwd,
      encoding: "utf8",
      timeout: 120000,
      stdio: ["ignore", "pipe", "inherit"],
    },
  )
    .replaceAll("\r\n", "\n")
    .trim();
  assert.equal(
    output,
    expected[project] ?? expected[project.replace(/-(py|ts)$/, "")],
    project,
  );
  console.log(project, output.replaceAll("\n", " "));
}
console.log(`${projects.length} examples passed`);
