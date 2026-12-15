import assert from "node:assert/strict";
import { Sandbox } from "best-sandbox";
import { sandboxTools } from "best-sandbox/langchain";

const box = Sandbox.create();
const session = await box.spawn();
try {
  const [bash, ts] = sandboxTools(session, { timeout: 10 });
  const first = JSON.parse(
    await bash.invoke({ code: "echo 21 > workspace/value" }),
  );
  assert.equal(first.exitCode, 0, first.stderr);
  const result = JSON.parse(
    await ts.invoke({
      code: "import {readFileSync} from 'node:fs'; const n: number = Number(readFileSync('workspace/value','utf8')); console.log(n*2)",
    }),
  );
  assert.equal(result.exitCode, 0, result.stderr);
  assert.equal(result.stdout.trim(), "42");
  console.log("LangChain", result.stdout.trim());
} finally {
  await session.close();
  await box.close();
}
