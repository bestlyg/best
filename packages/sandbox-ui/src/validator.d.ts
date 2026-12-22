declare module "*.cjs" {
  const validate: import("ajv").ValidateFunction;
  export default validate;
}
