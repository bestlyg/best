/** Read only the public package entry points using the TypeScript compiler. */
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import { relative, resolve } from "node:path";

const ts = createRequire(resolve("packages/sandbox/typescript/package.json"))(
  "typescript",
);

export function publicExports(packages) {
  const entries = packages.map((pkg) =>
    resolve("packages", pkg.split("/")[0], "typescript/src", (pkg.split("/")[1] ?? "index") + ".mts"),
  );
  const program = ts.createProgram(entries, {
    target: ts.ScriptTarget.ES2023,
    module: ts.ModuleKind.NodeNext,
    skipLibCheck: true,
  });
  const checker = program.getTypeChecker();
  return Object.fromEntries(
    entries.map((file, index) => {
      const entry = program.getSourceFile(file);
      const symbols = checker.getExportsOfModule(
        checker.getSymbolAtLocation(entry),
      );
      const rows = Object.create(null);
      for (const exported of symbols) {
        const symbol =
          exported.flags & ts.SymbolFlags.Alias
            ? checker.getAliasedSymbol(exported)
            : exported;
        const node = symbol.declarations?.[0];
        const source = node?.getSourceFile();
        const name = exported.name;
        if (
          !source ||
          !node ||
          ts.getJSDocTags(node).some((tag) => tag.tagName.text === "internal")
        )
          continue;
        const typeOnly = !(symbol.flags & ts.SymbolFlags.Value);
        const declaration =
          ts.isTypeAliasDeclaration(node) || ts.isInterfaceDeclaration(node)
            ? node.getText()
            : undefined;
        const members = {};
        if (ts.isTypeAliasDeclaration(node) && ts.isUnionTypeNode(node.type)) {
          for (const member of node.type.types)
            if (
              ts.isLiteralTypeNode(member) &&
              ts.isStringLiteral(member.literal)
            )
              members[member.literal.text] = member.getText();
        }
        if (typeOnly)
          for (const member of checker
            .getDeclaredTypeOfSymbol(symbol)
            .getProperties()) {
            if (member.declarations?.[0]?.getSourceFile() === source)
              members[member.name] = checker.typeToString(
                checker.getTypeOfSymbolAtLocation(member, node),
              );
          }
        rows[name] = {
          typeOnly,
          declaration,
          members,
          source: relative(process.cwd(), source.fileName),
          line: source.getLineAndCharacterOfPosition(node.getStart()).line + 1,
        };
      }
      return [packages[index], rows];
    }),
  );
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(resolve(process.argv[1])).href
)
  process.stdout.write(JSON.stringify(publicExports(process.argv.slice(2))));
