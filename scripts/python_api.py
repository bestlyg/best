"""Extract public Python signatures without loading optional framework packages."""

import ast
import json
import sys
import types
from pathlib import Path
from textwrap import dedent, indent

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "python/src/best_sandbox"
FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)


def assigned_name(node):
    if isinstance(node, ast.AnnAssign):
        return node.target.id
    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
        return node.targets[0].id


def signature(node, lines):
    """Keep declaration spelling, decorators, defaults and docstrings, eliding bodies."""
    first = min([node.lineno] + [d.lineno for d in node.decorator_list])
    body = node.body[0]
    doc = ast.get_docstring(node)
    if body.lineno == node.lineno:  # A one-line abstract method.
        return dedent("\n".join(lines[first - 1 : node.lineno]))
    last = body.end_lineno if doc else body.lineno - 1
    while lines[last - 1].lstrip().startswith("#") or not lines[last - 1].strip():
        last -= 1
    header = dedent("\n".join(lines[first - 1 : last]))
    if isinstance(node, FUNCTION):
        # Include the tool signatures and their model-facing docstrings.
        tools = [
            signature(f, lines)
            for f in node.body
            if isinstance(f, FUNCTION) and ast.get_docstring(f)
        ]
        if tools:
            return header + "\n\n" + indent("\n\n".join(tools), "    ") + "\n    ..."
        return header + ("\n    ..." if doc else " ...")
    fields = []
    members = []
    for child in node.body:
        if isinstance(child, FUNCTION):
            if not child.name.startswith("_") or child.name == "__init__":
                members.append(signature(child, lines))
        elif (name := assigned_name(child)) and not name.startswith("_"):
            fields.append(ast.unparse(child))
    sections = (["\n".join(fields)] if fields else []) + members
    return header + "\n" + indent("\n\n".join(sections) or "...", "    ")


def describe(path, node):
    lines = path.read_text().splitlines()
    attrs = []
    if isinstance(node, ast.ClassDef):
        kind = "类"
        for method in node.body:
            if isinstance(method, ast.FunctionDef) and method.name == "__init__":
                attrs = sorted(
                    {
                        a.attr
                        for a in ast.walk(method)
                        if isinstance(a, ast.Attribute)
                        and isinstance(a.ctx, ast.Store)
                        and isinstance(a.value, ast.Name)
                        and a.value.id == "self"
                        and not a.attr.startswith("_")
                    }
                )
    elif isinstance(node, FUNCTION):
        kind = "函数"
    else:
        kind = "常量"
    code = ast.unparse(node) if kind == "常量" else signature(node, lines)
    ast.parse(code)
    return {
        "kind": kind,
        "code": code,
        "attrs": attrs,
        "source": f"{path.relative_to(ROOT).as_posix()}#L{node.lineno}",
    }


def main():
    sys.path.insert(0, str(PACKAGE.parent))
    import best_sandbox

    # __all__ is computed at import time and includes module objects.
    modules = []
    roots = {}
    for name in best_sandbox.__all__:
        value = getattr(best_sandbox, name)
        if isinstance(value, types.ModuleType):
            modules.append(name)
        else:
            roots[name] = value.__module__.split(".")[-1]

    symbols = {}
    for path in sorted(PACKAGE.glob("[a-z]*.py")):
        module = path.stem
        tree = ast.parse(path.read_text())
        if module in modules or ast.get_docstring(tree):
            symbols[module] = {
                "kind": "模块",
                "code": ast.get_docstring(tree) or "",
                "source": path.relative_to(ROOT).as_posix(),
            }
        for node in tree.body:
            name = (
                node.name
                if isinstance(node, (ast.ClassDef, *FUNCTION))
                else assigned_name(node)
            )
            if not name or (name.startswith("_") and name != "_Local"):
                continue
            key = name if roots.get(name) == module else f"{module}.{name}"
            symbols[key] = describe(path, node)
    missing = set(best_sandbox.__all__) - symbols.keys()
    if missing:
        raise ValueError(f"Missing root definitions: {missing}")
    print(json.dumps(symbols))


if __name__ == "__main__":
    main()
