import {
  Command,
  MemoryVolume,
  Mount,
  Sandbox,
  localBackend,
} from "best-sandbox";

const source = new MemoryVolume({
  "numbers.txt": "20 22",
  "sum.py": `import os
with open(os.environ["INPUT_FILE"]) as data:
    print(sum(map(int, data.read().split())))
`,
});
const box = Sandbox.create({
  backend: localBackend({ volumeMode: "sync" }),
  env: { INPUT_FILE: "input/numbers.txt", LABEL: "default" },
  mounts: [new Mount("/input", source)],
  commands: [new Command("job_label", (scope) => scope.env.LABEL + "\n")],
});
try {
  const s = await box.spawn({ env: { LABEL: "session" } });
  try {
    const run = await s.bash(
      'set -e\nprintf "%s\\n" "$LABEL"\npython3 input/sum.py\njob_label',
      { env: { LABEL: "once" } },
    );
    if (run.exitCode) throw Error(run.stderr);
    const after = await s.python('import os; print(os.environ["LABEL"])');
    if (after.exitCode) throw Error(after.stderr);
    process.stdout.write(run.stdout + after.stdout);
  } finally {
    await s.close();
  }
} finally {
  await box.close();
}
