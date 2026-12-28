import { z } from "zod";
import { Command, Sandbox, localBackend } from "best-sandbox";
import { MemoryVolume } from "best-vfs";

const source = new MemoryVolume({
  "numbers.txt": "20 22",
  "sum.mts": `import { readFile } from "node:fs/promises"
const raw: string = await readFile(process.env.INPUT_FILE!, "utf8")
console.log(raw.split(" ").reduce((sum, n) => sum + Number(n), 0))
`,
});
const box = Sandbox.create({
  backend: localBackend({ volumeMode: "sync" }),
  env: { INPUT_FILE: "input/numbers.txt", LABEL: "default" },
  mounts: { "/input": source },
  commands: [
    new Command("job_label", {
      input: z.strictObject({}),
      output: z.string(),
      handler: (scope) => scope.env.LABEL + "\n",
    }),
  ],
});
try {
  const s = await box.spawn({ env: { LABEL: "session" } });
  try {
    const run = await s.ts(
      `
      import { execFileSync } from "node:child_process"
      console.log(process.env.LABEL)
      await import("./input/sum.mts")
      process.stdout.write(execFileSync("job_label"))
    `,
      { env: { LABEL: "once" } },
    );
    if (run.exitCode) throw Error(run.stderr);
    const after = await s.ts("console.log(process.env.LABEL)");
    if (after.exitCode) throw Error(after.stderr);
    process.stdout.write(run.stdout + after.stdout);
  } finally {
    await s.close();
  }
} finally {
  await box.close();
}
