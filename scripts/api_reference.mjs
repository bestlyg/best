/** Refresh the declaration blocks in the two hand-written API guides. */
import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { basename, resolve } from "node:path";
import { format } from "prettier";

const ts = createRequire(resolve("typescript/package.json"))("typescript");
const read = (path) => readFileSync(path, "utf8");
const manifest = JSON.parse(read("typescript/package.json"));
const sourceBase = "https://github.com/bestlyg/best-sandbox/blob/main/";

function declaration(node) {
  if (ts.isVariableDeclaration(node)) return node.parent.parent;
  if (!ts.isClassDeclaration(node)) return node;
  // A private constructor is relevant to consumers. Hide implementation state.
  const members = node.members.filter(
    (m) =>
      ts.isConstructorDeclaration(m) ||
      (!(m.name && ts.isPrivateIdentifier(m.name)) &&
        !(ts.getCombinedModifierFlags(m) & ts.ModifierFlags.Private)),
  );
  return ts.factory.updateClassDeclaration(
    node,
    node.modifiers,
    node.name,
    node.typeParameters,
    node.heritageClauses,
    members,
  );
}

function kind(node) {
  if (ts.isClassDeclaration(node)) return "类";
  if (ts.isInterfaceDeclaration(node)) return "接口";
  if (ts.isTypeAliasDeclaration(node)) return "类型";
  if (ts.isFunctionDeclaration(node)) return "函数";
  if (ts.isVariableDeclaration(node)) return "常量";
  throw Error("Unsupported declaration: " + node.getText());
}

async function typescriptSymbols() {
  const entries = Object.entries(manifest.exports).map(([key, entry]) => [
    key === "." ? "" : key.slice(2) + ".",
    resolve("typescript", entry.types),
  ]);
  const program = ts.createProgram(
    entries.map(([, file]) => file),
    {
      module: ts.ModuleKind.NodeNext,
      skipLibCheck: true,
      types: [],
      noLib: true,
    },
  );
  const checker = program.getTypeChecker();
  const printer = ts.createPrinter({ newLine: ts.NewLineKind.LineFeed });
  const result = {};
  const sources = new Map();
  async function add(key, node, helper = false) {
    const file = node.getSourceFile();
    const path = "typescript/src/" + basename(file.fileName, ".d.mts") + ".mts";
    if (!sources.has(path))
      sources.set(
        path,
        ts.createSourceFile(path, read(path), ts.ScriptTarget.Latest),
      );
    const source = sources.get(path);
    const original = source.statements.find((s) =>
      ts.isVariableStatement(s)
        ? s.declarationList.declarations.some(
            (d) => d.name.getText(source) === node.name.text,
          )
        : s.name?.text === node.name.text,
    );
    if (!original) throw Error("Missing source for " + key);
    const line =
      source.getLineAndCharacterOfPosition(original.getStart(source)).line + 1;
    const text = printer.printNode(
      ts.EmitHint.Unspecified,
      declaration(node),
      file,
    );
    const code = (
      await format(text, { parser: "typescript", printWidth: 76 })
    ).trim();
    result[key] = {
      kind: kind(node),
      code,
      source: path + "#L" + line,
      helper,
    };
  }

  for (const [prefix, path] of entries) {
    const file = program.getSourceFile(path);
    if (!file) throw Error("Build the TypeScript package first: " + path);
    for (let symbol of checker.getExportsOfModule(
      checker.getSymbolAtLocation(file),
    )) {
      const key = prefix + symbol.name;
      if (symbol.flags & ts.SymbolFlags.Alias)
        symbol = checker.getAliasedSymbol(symbol);
      await add(key, symbol.declarations[0]);
    }
  }
  // Resolve the local names used in public signatures without advertising them as exports.
  for (const [module, names] of Object.entries({
    core: ["Shared", "RunOptions"],
    config: ["Table"],
    backends: ["Local", "CubeOptions"],
    harness: ["Runner", "ToolOptions"],
    piagent: ["parameters"],
  })) {
    const file = program.getSourceFile(
      resolve("typescript/dist", module + ".d.mts"),
    );
    for (const statement of file.statements) {
      const node = ts.isVariableStatement(statement)
        ? statement.declarationList.declarations[0]
        : statement;
      if (names.includes(node.name?.text))
        await add(node.name.text, node, true);
    }
  }
  return result;
}

function render(language, key, entry) {
  const py = language === "python";
  const parts = key.split(".");
  const name = parts.pop();
  const helper = entry.helper || name.startsWith("_");
  let path = py ? "best_sandbox" : manifest.name;
  if (parts.length) path += (py ? "." : "/") + parts[0];
  const type = ["类型", "接口"].includes(entry.kind) ? "type " : "";
  const statement = py
    ? "from " + path + " import " + name
    : "import " + type + "{ " + name + ' } from "' + path + '"';
  const lines = [
    (helper ? "签名依赖，非公开导出" : entry.kind + " · `" + statement + "`") +
      " · [源码](" +
      sourceBase +
      entry.source +
      ")",
  ];
  if (entry.attrs?.length)
    lines.push(
      "实例属性包括 " + entry.attrs.map((a) => "`" + a + "`").join("、") + "。",
    );
  if (entry.kind === "模块") {
    if (entry.code) lines.push("> " + entry.code);
  } else
    lines.push("```" + (py ? "python" : "ts") + "\n" + entry.code + "\n```");
  return lines.join("\n\n");
}

function refresh(language, entries) {
  const path = "docs/api/" + language + ".md";
  const before = read(path);
  const unused = new Set(Object.keys(entries));
  const after = before.replace(
    /<!-- api:([\w.]+) -->[\s\S]*?<!-- \/api -->/g,
    (_, key) => {
      if (!unused.delete(key))
        throw Error(path + " unknown or duplicate symbol: " + key);
      return (
        "<!-- api:" +
        key +
        " -->\n\n" +
        render(language, key, entries[key]) +
        "\n\n<!-- /api -->"
      );
    },
  );
  if (unused.size)
    throw Error(path + " missing symbols: " + [...unused].join(", "));
  if (before !== after) {
    if (process.argv.includes("--check"))
      throw Error("Stale definitions in " + path + ". Run pnpm run docs:api.");
    writeFileSync(path, after);
  }
  console.log(path, Object.keys(entries).length, "definitions checked");
}

const python = JSON.parse(
  execFileSync(
    process.env.PYTHON ?? "python3",
    ["-I", "scripts/python_api.py"],
    { encoding: "utf8" },
  ),
);
refresh("python", python);
refresh("typescript", await typescriptSymbols());
