import { createRequire } from "node:module";
import type { SandboxPlugin } from "./plugins.mjs";

/** Use the host's OpenTelemetry providers without configuring an exporter. */
export function openTelemetryPlugin(): SandboxPlugin {
  let api: typeof import("@opentelemetry/api");
  try {
    api = createRequire(import.meta.url)("@opentelemetry/api");
  } catch {
    throw Error("Install @opentelemetry/api to enable telemetry");
  }
  const tracer = api.trace.getTracer("best-sandbox");
  const meter = api.metrics.getMeter("best-sandbox");
  const duration = meter.createHistogram("best_sandbox.execution.duration", {
    unit: "ms",
  });
  const transfer = meter.createCounter("best_sandbox.workspace.transfer", {
    unit: "By",
  });
  const spans = new Map<string, import("@opentelemetry/api").Span>();
  const key = (e: { sandboxId: string; callId: string }) =>
    JSON.stringify([e.sandboxId, e.callId]);
  return {
    name: "opentelemetry",
    onExecutionStart(e) {
      spans.set(
        key(e),
        tracer.startSpan("best_sandbox.execute", {
          attributes: {
            "sandbox.backend": e.backend,
            "sandbox.runtime": e.kind,
          },
        }),
      );
    },
    onExecutionEnd(e) {
      const span = spans.get(key(e));
      spans.delete(key(e));
      if (span) {
        try {
          span.setAttribute("sandbox.status", e.status);
          if (e.status === "failed" || e.status === "timed_out")
            span.setStatus({ code: api.SpanStatusCode.ERROR });
        } finally {
          span.end();
        }
      }
      duration.record(e.elapsedMs, {
        "sandbox.backend": e.backend,
        "sandbox.status": e.status,
      });
    },
    onWorkspaceTransfer(e) {
      transfer.add(e.sentBytes, {
        "sandbox.backend": e.backend,
        "sandbox.direction": "sent",
      });
      transfer.add(e.receivedBytes, {
        "sandbox.backend": e.backend,
        "sandbox.direction": "received",
      });
    },
  };
}
