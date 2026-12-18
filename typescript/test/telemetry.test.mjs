import { test } from "node:test";
import assert from "node:assert/strict";
import { trace, metrics, SpanStatusCode } from "@opentelemetry/api";
import { openTelemetryPlugin } from "../dist/index.mjs";

test("OpenTelemetry correlates concurrent calls without exposing payloads", (t) => {
  const spans = [],
    observations = [];
  trace.setGlobalTracerProvider({
    getTracer: () => ({
      startSpan(name, { attributes }) {
        const s = {
          name,
          attributes,
          setAttribute(k, v) {
            attributes[k] = v;
          },
          setStatus({ code }) {
            s.code = code;
          },
          end() {
            spans.push(s);
          },
        };
        return s;
      },
    }),
  });
  metrics.setGlobalMeterProvider({
    getMeter: () => ({
      createHistogram: (name) => ({
        record: (...a) => observations.push([name, ...a]),
      }),
      createCounter: (name) => ({
        add: (...a) => observations.push([name, ...a]),
      }),
    }),
  });
  t.after(() => {
    trace.disable();
    metrics.disable();
  });
  const plugin = openTelemetryPlugin();
  const a = {
    sandboxId: "private",
    callId: "secret",
    backend: "test",
    kind: "bash",
    code: "secret",
    elapsedMs: 7,
  };
  const b = { ...a, sandboxId: "second", kind: "js" };
  plugin.onExecutionStart(a);
  plugin.onExecutionStart(b);
  plugin.onWorkspaceTransfer({ ...a, sentBytes: 9, receivedBytes: 5 });
  plugin.onExecutionEnd({ ...b, status: "failed" });
  plugin.onExecutionEnd({ ...a, status: "succeeded" });
  assert.equal(spans.length, 2);
  assert.equal(spans[0].code, SpanStatusCode.ERROR);
  assert.deepEqual(spans[0].attributes, {
    "sandbox.backend": "test",
    "sandbox.runtime": "js",
    "sandbox.status": "failed",
  });
  assert.deepEqual(
    observations.map(([, n]) => n),
    [9, 5, 7, 7],
  );
  assert.doesNotMatch(JSON.stringify([observations, spans]), /private|secret/);
});
