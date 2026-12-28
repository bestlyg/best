import { z } from "zod";
import { Sandbox, Command, localBackend } from "best-sandbox";
import { VolumeCapabilities, MemoryVolume } from "best-vfs";
const box = Sandbox.create({
  backend: localBackend({ volumeMode: "sync" }),
  mounts: { "/input": new MemoryVolume({ "numbers.txt": "2\n3\n5\n" }) },
  commands: [
    new Command("job_label", {
      input: z.strictObject({}),
      output: z.string(),
      handler: (scope) => scope.executionId + "\n",
    }),
  ],
});
const session = await box.spawn({
  mounts: {
    "/workspace": new MemoryVolume(
      {},
      { capabilities: VolumeCapabilities.readWrite() },
    ),
  },
  executionId: "report-1",
});
try {
  const first = await session.bash("job_label > workspace/report.txt");
  if (first.exitCode) throw Error(first.stderr);
  const second = await session.ts(`
import { readFile, appendFile } from "node:fs/promises"
const data: string = await readFile("input/numbers.txt", "utf8")
const total = data.trim().split("\\n").reduce((sum, line) => sum + Number(line), 0)
await appendFile("workspace/report.txt", String(total) + "\\n")
`);
  if (second.exitCode) throw Error(second.stderr);
  console.log((await session.vfs.readFile("/workspace/report.txt")).trim());
} finally {
  await session.close();
  await box.close();
}
