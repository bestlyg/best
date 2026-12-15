import { readdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";
const files = readdirSync("examples", { recursive: true })
  .filter((file) => /\.(py|mjs)$/.test(file))
  .sort();
for (const file of files) {
  const cmd = file.endsWith(".py")
    ? (process.env.PYTHON ?? "python3")
    : process.execPath;
  const args = file.startsWith("probe.") ? ["contracts/base.toml"] : [];
  const output = execFileSync(cmd, [`examples/${file}`, ...args], {
    encoding: "utf8",
    timeout: 60000,
  }).trim();
  if (file.startsWith("quickstart.")) assert.equal(output, "report-1\n10");
  if (file.startsWith("javascript.")) assert.equal(output, "30");
  if (file.startsWith("environment."))
    assert.equal(output, "once\n42\nonce\nsession");
  console.log(file, output.replaceAll("\n", " "));
}
console.log(`${files.length} examples passed`);
