import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import Ajv from "ajv/dist/2020.js";
import standalone from "ajv/dist/standalone/index.js";
const schema = JSON.parse(
  readFileSync("../docs/public/sandbox.schema.json", "utf8"),
);
const volumeTypes = JSON.parse(readFileSync("volume-types.json", "utf8"));
const ajv = new Ajv({
  code: { source: true },
  ownProperties: true,
  strict: false,
});
// Compile once for hosts whose Content Security Policy forbids runtime eval.
mkdirSync("dist", { recursive: true });
const settings = JSON.parse(
  readFileSync("../docs/public/dsh-settings.schema.json", "utf8"),
);
writeFileSync("dist/settings.cjs", standalone(ajv, ajv.compile(settings)));
// Extend the console validator only. SDK files cannot grant access to host sources.
const mounts = schema.properties.mounts;
mounts.additionalProperties = {
  anyOf: [
    mounts.additionalProperties,
    {
      type: "object",
      required: ["type"],
      additionalProperties: false,
      properties: {
        type: { enum: Object.keys(volumeTypes) },
        writable: { type: "boolean" },
      },
    },
  ],
};
writeFileSync("dist/validate.cjs", standalone(ajv, ajv.compile(schema)));
mounts.additionalProperties = mounts.additionalProperties.anyOf[0];
writeFileSync(
  "src/generated.ts",
  "export const volumeTypes=" +
    JSON.stringify(volumeTypes) +
    " as const;\n" +
    "export const fields:Record<string,any> = " +
    JSON.stringify(schema.properties) +
    ";\nexport const nativeFields=" +
    JSON.stringify(schema.$defs.native) +
    ";\nexport const styles=" +
    JSON.stringify(readFileSync("src/style.css", "utf8")) +
    ";\n",
);
