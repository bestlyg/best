import { resourceLimits, tomlLimits, type ResourceLimits } from "./limits.mjs";

function wire(values: ResourceLimits): Record<string, number> {
  return Object.fromEntries(
    Object.entries(resourceLimits(values)).map(([key, n]) => [
      key.replace(/[A-Z]/g, (c) => "_" + c.toLowerCase()),
      n,
    ]),
  );
}
function record(value: unknown): value is Record<string, unknown> {
  return (
    !!value &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    [Object.prototype, null].includes(Object.getPrototypeOf(value))
  );
}

/** One host-owned set of adjustable resource limits. Registration, authorization
 * and when to create the next sandbox remain with the calling framework. */
export class SandboxManager {
  private readonly high: Record<string, number>;
  private readonly low: Record<string, number>;
  private readonly initial: Record<string, number>;
  private current: Record<string, number>;

  constructor(
    ceilings: ResourceLimits,
    defaults: ResourceLimits = {},
    minimums: ResourceLimits = {},
  ) {
    this.high = wire(ceilings);
    this.low = {
      ...Object.fromEntries(Object.keys(this.high).map((k) => [k, 1])),
      ...wire(minimums),
    };
    this.initial = { ...this.high, ...wire(defaults) };
    this.validate(this.low);
    this.validate(this.initial);
    this.current = this.initial;
  }
  private validate(patch: Record<string, unknown>) {
    if (!Object.keys(patch).length) throw Error("Expected non-empty limits");
    for (const [k, n] of Object.entries(patch)) {
      if (!Object.hasOwn(this.high, k)) throw Error("Limit is not delegated");
      if (
        typeof n !== "number" ||
        !Number.isSafeInteger(n) ||
        n < this.low[k] ||
        n > this.high[k]
      )
        throw Error(
          `Expected integer ${k} in [${this.low[k]}, ${this.high[k]}]`,
        );
    }
  }
  /** Only delegated values, in SDK spelling. Merge into trusted host settings. */
  get limits(): ResourceLimits {
    return tomlLimits(this.current);
  }
  /** JSON Schema for a framework's tool declaration. Wire keys follow TOML. */
  parameters(): Record<string, unknown> {
    return {
      type: "object",
      additionalProperties: false,
      required: ["action"],
      properties: {
        action: {
          type: "string",
          enum: ["inspect", "preview", "update", "reset"],
        },
        limits: {
          type: "object",
          minProperties: 1,
          additionalProperties: false,
          properties: Object.fromEntries(
            Object.entries(this.high).map(([k, maximum]) => [
              k,
              { type: "integer", minimum: this.low[k], maximum },
            ]),
          ),
        },
      },
      oneOf: [
        {
          properties: { action: { enum: ["preview", "update"] } },
          required: ["limits"],
        },
        {
          properties: { action: { enum: ["inspect", "reset"] } },
          not: { required: ["limits"] },
        },
      ],
    };
  }
  /** Validate atomically. Preview reports the candidate without changing state. */
  handle(request: unknown): {
    action: "inspect" | "preview" | "update" | "reset";
    changed: boolean;
    limits: Record<string, number>;
    defaults: Record<string, number>;
    minimums: Record<string, number>;
    ceilings: Record<string, number>;
  } {
    if (
      !record(request) ||
      !Object.hasOwn(request, "action") ||
      Object.keys(request).some((k) => k !== "action" && k !== "limits")
    )
      throw Error("Invalid sandbox_manager request");
    const { action } = request;
    let next = this.current;
    if (action === "preview" || action === "update") {
      const limits = request.limits;
      if (!Object.hasOwn(request, "limits") || !record(limits))
        throw Error("Expected limits");
      const patch = { ...limits };
      this.validate(patch);
      next = { ...this.current, ...(patch as Record<string, number>) };
    } else if (
      (action === "inspect" || action === "reset") &&
      !Object.hasOwn(request, "limits")
    ) {
      if (action === "reset") next = this.initial;
    } else throw Error("Invalid sandbox_manager action or fields");
    const changed = Object.keys(next).some((k) => next[k] !== this.current[k]);
    if (action === "update" || action === "reset") this.current = next;
    return {
      action,
      changed,
      limits: { ...next },
      defaults: { ...this.initial },
      minimums: { ...this.low },
      ceilings: { ...this.high },
    };
  }
}
