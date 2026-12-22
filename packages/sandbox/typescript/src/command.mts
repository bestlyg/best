import { parseArgs } from "node:util";
import { z } from "zod";

type Field = {
  type?: string;
  anyOf?: Field[];
  items?: Field;
};

function kind(field: Field) {
  const types = new Set((field.anyOf ?? [field]).map((f) => f.type));
  types.delete("null");
  return types.size === 1 ? types.values().next().value : undefined;
}

function decode(value: string | boolean, type?: string) {
  if (typeof value !== "string" || type === "string") return value;
  if (
    ["number", "integer", "boolean", "object", "array"].includes(type ?? "") ||
    value.startsWith("{") ||
    value.startsWith("[")
  ) {
    const decoded = JSON.parse(value, (_key, v) => {
      if (typeof v === "number" && !Number.isFinite(v))
        throw Error("Invalid number");
      return v;
    });
    if (
      (type === "integer" || type === "number") &&
      typeof decoded !== "number"
    )
      throw TypeError("Expected a numeric option");
    return decoded;
  }
  return value;
}

/** Compile Zod's input shape once. Validation and transforms stay in Zod. */
export function commandParser(
  input: z.ZodType,
  positionals: readonly string[],
  fileInput?: string,
  fileOutput?: string,
) {
  const schema = z.toJSONSchema(input, { io: "input", unrepresentable: "any" });
  if (schema.type !== "object" || !schema.properties)
    throw TypeError("Command input must declare named object fields");
  const options: Record<
    string,
    { type: "string" | "boolean"; multiple: true }
  > = Object.create(null);
  const fields = new Map<string, { multiple: boolean; type?: string }>();
  for (const [key, field] of Object.entries(
    schema.properties as Record<string, Field>,
  )) {
    if (!/^[A-Za-z][A-Za-z0-9_-]*$/.test(key) || key.startsWith("no-"))
      throw TypeError("Invalid command option name");
    const type = kind(field);
    options[key] = {
      type: type === "boolean" ? "boolean" : "string",
      multiple: true,
    };
    const array = (field.anyOf ?? [field]).find((f) => f.type === "array");
    fields.set(key, {
      multiple: type === "array",
      type: type === "array" ? kind(array?.items ?? {}) : type,
    });
  }
  const fileFields = [fileInput, fileOutput].filter(
    (k): k is string => k !== undefined,
  );
  const keys = [...positionals, ...fileFields];
  if (
    new Set(keys).size !== keys.length ||
    keys.some(
      (k) =>
        !fields.has(k) ||
        (fields.get(k)!.multiple &&
          (k !== positionals.at(-1) || fields.get(k)!.type !== "string")) ||
        fields.get(k)!.type === "boolean",
    ) ||
    fileFields.some((k) => fields.get(k)?.type !== "string")
  )
    throw Error("Invalid positional or file field");
  return (args: string[], file?: string) => {
    // There is no positional tail after an option terminator.
    if (args.includes("--")) throw TypeError("Unexpected option terminator");
    const { values, positionals: rest } = parseArgs({
      args,
      options,
      allowNegative: true,
      strict: true,
      allowPositionals: positionals.length > 0,
    });
    if (
      rest.length > positionals.length &&
      !fields.get(positionals.at(-1)!)?.multiple
    )
      throw Error("Too many positional arguments");
    rest.slice(0, positionals.length).forEach((s, i) => {
      const k = positionals[i];
      if (Object.hasOwn(values, k)) throw Error("Duplicate argument");
      values[k] = fields.get(k)!.multiple ? rest.slice(i) : [s];
    });
    if (fileInput && Object.hasOwn(values, fileInput)) {
      if (file === undefined) throw Error("Missing file");
      values[fileInput] = [file];
    } else if (file !== undefined) throw Error("Unexpected file");
    const result: Record<string, unknown> = Object.create(null);
    for (const [key, items] of Object.entries(values)) {
      const field = fields.get(key);
      if (
        !field ||
        !Array.isArray(items) ||
        (!field.multiple && items.length !== 1)
      )
        throw TypeError("Invalid command option");
      result[key] = field.multiple
        ? items.map((v) => decode(v, field.type))
        : decode(items[0], field.type);
    }
    return result;
  };
}
