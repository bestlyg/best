import { readFile, writeFile } from "node:fs/promises";
import { execFileSync } from "node:child_process";

const value = Number(await readFile("workspace/value", "utf8"));
const label = execFileSync("job_label", ["--suffix", "total"], {
  encoding: "utf8",
});
await writeFile("workspace/report", `${label}:${value * 2}`);
console.log(
  process.env.LABEL,
  typeof document,
  typeof process.env.HOST_ONLY_MARKER,
);
