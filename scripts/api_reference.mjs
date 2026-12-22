/** Refresh the member tables and declarations in both API guides. */
import { execFileSync } from "node:child_process";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { basename, resolve } from "node:path";
import { format } from "prettier";
import { apiCatalog } from "./api_catalog.mjs";
import { renderMembers } from "./api_members.mjs";

const ts = createRequire(resolve("packages/sandbox/typescript/package.json"))("typescript");
const read = (path) => readFileSync(path, "utf8");
const manifest = JSON.parse(read("packages/sandbox/typescript/package.json"));
const sourceBase = "https://github.com/bestlyg/best/blob/main/";

function declaration(node) {
  if (ts.isVariableDeclaration(node)) return node.parent.parent;
  if (!ts.isClassDeclaration(node)) return node;
  // A private constructor is relevant to consumers. Hide implementation state.
  const members = node.members.filter(
    (m) =>
      ts.isConstructorDeclaration(m) ||
      (!(m.name && ts.isPrivateIdentifier(m.name)) &&
        !(
          ts.getCombinedModifierFlags(m) &
          (ts.ModifierFlags.Private | ts.ModifierFlags.Protected)
        )),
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

// Read member types from the shipped declarations. Keep paths for inline objects
// (e.g. CloudVM.commands.run.opts) so unrelated fields never share a description.
function memberInfo(node, checker) {
  const rows = Object.create(null);
  const text = (t) => t?.getText().replace(/\s+/g, " ").trim() ?? "";
  function add(path, role, type, optional = false) {
    const value = typeof type === "string" ? type : text(type);
    const previous = rows[path];
    if (previous && previous.role !== role)
      throw Error("Ambiguous member " + path);
    // Union branches may exclude a callback with "field?: never".
    // Document the accepted type, independent of the order of the branches.
    if (previous && value === "never") {
      previous.optional = true;
      return;
    }
    rows[path] = {
      role,
      type:
        previous && previous.type !== "never" && previous.type !== value
          ? [
              ...new Set([previous.type, value].flatMap((v) => v.split(" | "))),
            ].join(" | ")
          : value,
      optional: optional || !!previous?.optional,
    };
  }
  function generics(n, prefix) {
    for (const param of n.typeParameters ?? []) {
      add(
        prefix + param.name.text,
        "泛型",
        text(param.constraint) || "unknown",
      );
      if (param.default)
        rows[prefix + param.name.text].default = text(param.default);
    }
  }
  function callable(n, prefix, result) {
    generics(n, prefix);
    for (const param of n.parameters) {
      if (ts.isObjectBindingPattern(param.name)) {
        const options = checker.getTypeAtLocation(param.type);
        for (const field of param.name.elements) {
          const name = text(field.propertyName ?? field.name);
          const prop = options.getProperty(name)?.declarations?.[0];
          if (!prop?.type) throw Error("Unknown binding: " + name);
          const key = prefix + name;
          add(
            key,
            "参数",
            prop.type,
            !!param.questionToken || !!prop.questionToken,
          );
          rows[key].binding = text(param.type);
          expand(prop.type, key + ".");
        }
        continue;
      }
      const key = prefix + text(param.name);
      add(key, "参数", param.type, !!param.questionToken);
      expand(param.type, key + ".");
    }
    if (result) add(prefix + "return", "返回", n.type);
    expand(n.type, prefix + "return.");
  }
  function object(members, prefix) {
    for (const m of members) {
      if (
        ts.getCombinedModifierFlags(m) &
          (ts.ModifierFlags.Private | ts.ModifierFlags.Protected) ||
        (m.name && ts.isPrivateIdentifier(m.name))
      )
        continue;
      const ctor = ts.isConstructorDeclaration(m);
      const path =
        prefix +
        (ctor
          ? "constructor"
          : ts.isIndexSignatureDeclaration(m)
            ? "[key]"
            : text(m.name));
      if (ctor || ts.isMethodDeclaration(m) || ts.isMethodSignature(m)) {
        add(
          path,
          ctor ? "构造" : "方法",
          ctor ? node.name.text : m.type,
          !!m.questionToken,
        );
        callable(m, path + ".", false);
      } else {
        add(
          path,
          ts.isGetAccessorDeclaration(m) ? "属性" : "字段",
          m.type ?? m.initializer,
          !!m.questionToken,
        );
        expand(m.type, path + ".");
      }
      const flags = ts.getCombinedModifierFlags(m);
      if (flags & ts.ModifierFlags.Static) rows[path].static = true;
      if (flags & ts.ModifierFlags.Readonly || ts.isGetAccessorDeclaration(m))
        rows[path].readonly = true;
    }
  }
  function expand(t, prefix) {
    if (!t) return;
    if (ts.isTypeLiteralNode(t)) object(t.members, prefix);
    else if (
      ts.isTypeReferenceNode(t) &&
      ["Readonly", "Promise", "Array"].includes(text(t.typeName))
    ) {
      expand(t.typeArguments?.[0], prefix);
      if (text(t.typeName) === "Readonly")
        for (const [name, row] of Object.entries(rows))
          if (name.startsWith(prefix)) row.readonly = true;
    } else if (ts.isParenthesizedTypeNode(t)) expand(t.type, prefix);
    else if (ts.isArrayTypeNode(t)) expand(t.elementType, prefix);
    else if (ts.isIntersectionTypeNode(t) || ts.isUnionTypeNode(t))
      for (const part of t.types) expand(part, prefix);
    else if (ts.isFunctionTypeNode(t)) callable(t, prefix, true);
  }
  if (ts.isClassDeclaration(node) || ts.isInterfaceDeclaration(node)) {
    generics(node, "");
    object(node.members, "");
  } else if (ts.isFunctionDeclaration(node)) callable(node, "", true);
  else {
    generics(node, "");
    expand(node.type, "");
    if (!Object.keys(rows).length || ts.isVariableDeclaration(node))
      add("value", ts.isVariableDeclaration(node) ? "常量" : "类型", node.type);
  }
  if (ts.isTypeAliasDeclaration(node) && ts.isUnionTypeNode(node.type)) {
    for (const part of node.type.types)
      if (ts.isLiteralTypeNode(part)) add(part.literal.text, "取值", part);
  }
  const parent = node.heritageClauses?.find(
    (c) => c.token === ts.SyntaxKind.ExtendsKeyword,
  )?.types[0];
  return { members: rows, parent: parent && text(parent.expression) };
}

// The package declarations identify public members but erase parameter defaults.
// Read only the matching initializers from the implementation, never run it.
function defaults(rows, original, source) {
  function apply(path, init) {
    if (!rows[path] || !init) return;
    rows[path].default = init.getText(source).replace(/\s+/g, " ");
  }
  function parameters(fn, prefix) {
    for (const param of fn.parameters) {
      if (ts.isObjectBindingPattern(param.name)) {
        for (const field of param.name.elements) {
          const key = (field.propertyName ?? field.name).getText(source);
          const initial =
            param.initializer && ts.isObjectLiteralExpression(param.initializer)
              ? param.initializer.properties.find(
                  (p) => p.name?.getText(source) === key,
                )?.initializer
              : undefined;
          apply(prefix + key, field.initializer ?? initial);
        }
      } else apply(prefix + param.name.getText(source), param.initializer);
    }
  }
  if (ts.isFunctionDeclaration(original)) parameters(original, "");
  if (ts.isClassDeclaration(original))
    for (const m of original.members) {
      if (ts.isMethodDeclaration(m))
        parameters(m, m.name.getText(source) + ".");
      if (ts.isConstructorDeclaration(m)) parameters(m, "constructor.");
    }
}

async function typescriptSymbols() {
  const entries = Object.entries(manifest.exports).map(([key, entry]) => [
    key === "." ? "" : key.slice(2) + ".",
    resolve("packages/sandbox/typescript", entry.types),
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
    const path = (file.fileName.includes("/vfs/typescript/") ? "packages/vfs/" : "packages/sandbox/") + "typescript/src/" + basename(file.fileName, ".d.mts") + ".mts";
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
    let code = (
      await format(text, { parser: "typescript", printWidth: 76 })
    ).trim();
    const info = memberInfo(node, checker);
    // Expose the public base class instead of SDK-private projection helpers.
    if (["StreamVolume", "Projection", "IndexedVolume"].includes(info.parent)) {
      code = code.replace("extends " + info.parent, "extends Volume");
      info.parent = "Volume";
    }
    defaults(info.members, original, source);
    result[key] = {
      ...info,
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
    core: ["SharedSandboxOptions"],
    session: ["SandboxRunOptions"],
    config: ["TomlTable"],
    cloud: ["CubeBackendOptions"],
  })) {
    const file = program.getSourceFile(
      resolve("packages/sandbox/typescript/dist", module + ".d.mts"),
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

function render(language, key, entry, members, entries, slugs) {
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
  if (entry.kind === "模块") {
    if (entry.code) lines.push("> " + entry.code);
    const symbols = [...slugs].filter(
      ([symbol]) =>
        symbol !== key &&
        (entry.exports
          ? entry.exports.includes(symbol)
          : entries[symbol].source.split("#")[0] ===
            entry.source.split("#")[0]),
    );
    if (symbols.length)
      lines.push(
        "## 模块成员",
        symbols
          .map(([symbol, slug]) => "- [" + symbol + "](./" + slug + ")")
          .join("\n"),
      );
  } else {
    lines.push(
      members,
      [
        "## 定义与源码注释",
        "",
        "```" + (py ? "python" : "ts"),
        entry.code,
        "```",
      ].join("\n"),
    );
  }
  return lines.join("\n\n");
}

function refresh(language, entries) {
  const dir = "docs/api/" + language;
  const catalog = apiCatalog(language).flatMap((group) => group.items);
  const slugs = new Map(catalog.map(({ key, slug }) => [key, slug]));
  const unused = new Set(Object.keys(entries));
  const files = new Set(
    readdirSync(dir).filter((file) => file.endsWith(".md")),
  );
  for (const [key, slug] of slugs) {
    if (!unused.delete(key) || !files.delete(slug + ".md"))
      throw Error(dir + " invalid API index entry: " + key);
  }
  if (unused.size || files.size)
    throw Error(
      dir + " missing from index: " + [...unused, ...files].join(", "),
    );

  const members = renderMembers(language, entries, slugs);
  let count = 0;
  for (const [key, slug] of slugs) {
    const path = dir + "/" + slug + ".md";
    const before = read(path);
    const heading = "# " + key + " {#" + slug + "}";
    const marker = "<!-- api:" + key + " -->";
    const intro = before.split(marker)[0].split(heading)[1]?.trim();
    if (
      !intro?.includes("\n\n") ||
      (before.match(/<!-- api:/g) ?? []).length !== 1 ||
      !before.includes(marker) ||
      !before.trimEnd().endsWith("<!-- /api -->")
    )
      throw Error(
        path +
          " expected heading, navigation, introduction and API markers for " +
          key,
      );
    const after =
      before.split(marker)[0] +
      marker +
      "\n\n" +
      render(language, key, entries[key], members.get(key), entries, slugs) +
      "\n\n<!-- /api -->\n";
    count += (after.match(/class="api-member"/g) ?? []).length;
    if (before !== after) {
      if (process.argv.includes("--check"))
        throw Error(
          "Stale definitions in " + path + ". Run pnpm run docs:api.",
        );
      writeFileSync(path, after);
    }
  }
  console.log(dir, slugs.size, "pages,", count, "member rows checked");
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
