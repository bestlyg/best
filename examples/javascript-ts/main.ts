import { BashRuntime, NodeRuntime, PythonRuntime, Sandbox } from "best-sandbox";

const box = Sandbox.create({
  runtimes: [new BashRuntime(), new PythonRuntime(), new NodeRuntime("js")],
});
try {
  const s = await box.spawn();
  try {
    const first = await s.bash("echo 15 > workspace/value");
    if (first.exitCode) throw Error(first.stderr);
    const result = await s.js(
      `import { readFile, writeFile } from "node:fs/promises"
       const n = Number(await readFile("workspace/value", "utf8"))
       await writeFile("workspace/total", String(n * Number(process.env.FACTOR)))`,
      { env: { FACTOR: "2" } },
    );
    if (result.exitCode) throw Error(result.stderr);
    const last = await s.run("python", "print(open('workspace/total').read())");
    if (last.exitCode) throw Error(last.stderr);
    console.log(last.stdout.trim());
  } finally {
    await s.close();
  }
} finally {
  await box.close();
}
