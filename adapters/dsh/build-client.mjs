import { build } from "esbuild";
// DSH loads a classic script in the browser and supplies its own React runtime.
const options = {
  entryPoints: ["src/client.tsx"],
  bundle: true,
  platform: "browser",
  external: ["react", "react/*"],
};
await build({ ...options, format: "esm", outfile: "dist/client.js" });
await build({
  ...options,
  format: "cjs",
  outfile: "dist/web.js",
  banner: {
    js: 'window.__ModuleLoader__.load({ id: "@best-sandbox/dsh", factory: require => { const module = {exports:{}}; const exports = module.exports;',
  },
  footer: {
    js: "return module.exports; }, meta: () => ({stylesheets:{}}) });",
  },
});
