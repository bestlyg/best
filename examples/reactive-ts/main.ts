import assert from "node:assert/strict";
import { Subject, filter } from "rxjs";
import {
  Sandbox,
  type SandboxEvent,
  type ExecutionEndEvent,
} from "best-sandbox";

const events = new Subject<SandboxEvent>();
const failures: ExecutionEndEvent[] = [];
const subscription = events
  .pipe(
    filter(
      (e): e is ExecutionEndEvent =>
        e.op === "execution.end" && e.status === "failed",
    ),
  )
  .subscribe((event) => failures.push(event));

const box = Sandbox.create({
  plugins: [{ name: "rxjs", onEvent: (event) => events.next(event) }],
});
const session = await box.spawn();
try {
  await session.bash("true", { callId: "ok" });
  await session.bash("exit 7", { callId: "bad" });
} finally {
  await session.close();
  await box.close();
  events.complete();
  subscription.unsubscribe();
}
assert.deepEqual(
  failures.map((event) => event.callId),
  ["bad"],
);
console.log("reactive", failures.length, failures[0].status);
