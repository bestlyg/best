import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import Ajv from "ajv/dist/2020.js";
import standalone from "ajv/dist/standalone/index.js";
const schema = JSON.parse(
  readFileSync("../../docs/public/sandbox.schema.json", "utf8"),
);
// Validate the inner table, keeping schema references rooted at the document.
schema.properties = schema.properties.sandbox.properties;
delete schema.required;
const volumeTypes = JSON.parse(readFileSync("volume-types.json", "utf8"));
const ajv = new Ajv({
  code: { source: true },
  ownProperties: true,
  strict: false,
});
// Compile once for hosts whose Content Security Policy forbids runtime eval.
mkdirSync("dist", { recursive: true });
const settings = JSON.parse(
  readFileSync("../../docs/public/dsh-settings.schema.json", "utf8"),
);
writeFileSync(
  "dist/settings.cjs",
  standalone(ajv, ajv.compile(settings.properties.host)),
);
// Extend the console validator only. SDK files cannot grant access to host sources.
const mounts = schema.properties.mounts;
const reference =
  settings.properties.sandbox.properties.mounts.additionalProperties.anyOf[1];
if (
  JSON.stringify(reference.properties.type.enum) !==
  JSON.stringify(Object.keys(volumeTypes))
)
  throw Error("Update DSH schema with the available volume types");
mounts.additionalProperties = {
  anyOf: [mounts.additionalProperties, reference],
};
schema.properties.cwd = settings.properties.sandbox.properties.cwd;
writeFileSync("dist/validate.cjs", standalone(ajv, ajv.compile(schema)));
delete schema.properties.cwd;
mounts.additionalProperties = mounts.additionalProperties.anyOf[0];
writeFileSync(
  "src/generated.ts",
  readFileSync("../sandbox/typescript/src/config-layer.mts", "utf8") +
    "\nexport const volumeTypes=" +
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
