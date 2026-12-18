import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import Ajv from "ajv/dist/2020.js";
import standalone from "ajv/dist/standalone/index.js";
const schema = JSON.parse(
  readFileSync("../docs/public/sandbox.schema.json", "utf8"),
);
const ajv = new Ajv({
  code: { source: true },
  ownProperties: true,
  strict: false,
});
// Compile once for hosts whose Content Security Policy forbids runtime eval.
mkdirSync("dist", { recursive: true });
writeFileSync("dist/validate.cjs", standalone(ajv, ajv.compile(schema)));
writeFileSync(
  "src/generated.ts",
  "export const fields:Record<string,any> = " +
    JSON.stringify(schema.properties) +
    ";\nexport const nativeFields=" +
    JSON.stringify(schema.$defs.native) +
    ";\nexport const styles=" +
    JSON.stringify(readFileSync("src/style.css", "utf8")) +
    ";\n",
);
