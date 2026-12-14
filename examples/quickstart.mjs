import {
  Sandbox,
  Command,
  Mount,
  MemoryVolume,
  localBackend,
} from "best-sandbox";
const box = Sandbox.create({
  backend: localBackend({ volumeMode: "sync" }),
  mounts: [
    new Mount("/input", new MemoryVolume({ "numbers.txt": "2\n3\n5\n" })),
  ],
  commands: [new Command("job_label", (scope) => scope.executionId + "\n")],
});
const session = await box.spawn({
  conversationId: "demo",
  executionId: "report-1",
});
try {
  const first = await session.bash("job_label > workspace/report.txt");
  if (first.exitCode) throw Error(first.stderr);
  const second = await session.python(`
total = sum(int(line) for line in open('input/numbers.txt'))
with open('workspace/report.txt', 'a') as f:
    print(total, file=f)
`);
  if (second.exitCode) throw Error(second.stderr);
  console.log((await session.readFile("/workspace/report.txt")).trim());
} finally {
  await session.close();
  await box.close();
}
