"""Extract public Python signatures from the installed SDK source."""

import ast
import json
import sys
import types
from pathlib import Path
from textwrap import dedent, indent

ROOT = Path(__file__).resolve().parents[1]
VFS = ROOT / "packages/vfs/python/src/best_vfs"
PACKAGE = ROOT / "packages/sandbox/python/src/best_sandbox"
FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)


def assigned_name(node):
    if isinstance(node, ast.AnnAssign):
        return node.target.id
    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
        return node.targets[0].id


def type_alias(node):
    return (
        isinstance(node, ast.AnnAssign) and ast.unparse(node.annotation) == "TypeAlias"
    )


def signature(node, lines):
    """Keep declaration spelling, decorators, defaults and docstrings, eliding bodies."""
    first = min([node.lineno] + [d.lineno for d in node.decorator_list])
    body = node.body[0]
    doc = ast.get_docstring(node)
    if body.lineno == node.lineno or (
        isinstance(body, ast.Expr)
        and isinstance(body.value, ast.Constant)
        and body.value.value is Ellipsis
    ):
        return dedent("\n".join(lines[first - 1 : body.end_lineno]))
    last = body.end_lineno if doc else body.lineno - 1
    while lines[last - 1].lstrip().startswith("#") or not lines[last - 1].strip():
        last -= 1
    header = dedent("\n".join(lines[first - 1 : last]))
    if isinstance(node, FUNCTION):
        return header + ("\n    ..." if doc else " ...")
    fields = []
    members = []
    for child in node.body:
        if isinstance(child, FUNCTION):
            if not child.name.startswith("_") or child.name in ("__init__", "__call__"):
                members.append(signature(child, lines))
        elif (name := assigned_name(child)) and not name.startswith("_"):
            fields.append(ast.unparse(child))
    sections = (["\n".join(fields)] if fields else []) + members
    return header + "\n" + indent("\n\n".join(sections) or "...", "    ")


def members(node):
    """Collect public members, including unannotated attributes assigned by __init__."""
    rows = {}

    def add(key, role, annotation=None, default=None):
        row = {"role": role, "type": ast.unparse(annotation) if annotation else ""}
        if default is not None:
            row["default"] = ast.unparse(default)
        rows[key] = row

    def function(fn, name):
        if any(ast.unparse(d) == "property" for d in fn.decorator_list):
            add(name, "属性", fn.returns)
            rows[name]["readonly"] = True
            return
        if name:
            add(name, "构造" if name == "__init__" else "方法", fn.returns)
            if isinstance(fn, ast.AsyncFunctionDef):
                rows[name]["async"] = not any(
                    ast.unparse(d) == "asynccontextmanager" for d in fn.decorator_list
                )
            if any(
                ast.unparse(d) in ("classmethod", "staticmethod")
                for d in fn.decorator_list
            ):
                rows[name]["static"] = True
        args = fn.args
        positional = args.posonlyargs + args.args
        defaults = [None] * (len(positional) - len(args.defaults)) + args.defaults
        prefix = name + "." if name else ""
        for arg, value in zip(
            positional + args.kwonlyargs, defaults + args.kw_defaults, strict=True
        ):
            if arg.arg not in ("self", "cls"):
                add(prefix + arg.arg, "参数", arg.annotation, value)
                if arg in args.kwonlyargs:
                    rows[prefix + arg.arg]["keyword"] = True
        for arg, stars in [(args.vararg, "*"), (args.kwarg, "**")]:
            if arg:
                add(prefix + stars + arg.arg, "透传", arg.annotation)
        if not name:
            add("return", "返回", fn.returns)

    if isinstance(node, ast.ClassDef):
        data = next(
            (d for d in node.decorator_list if ast.unparse(d).startswith("dataclass")),
            None,
        )
        frozen = isinstance(data, ast.Call) and any(
            kw.arg == "frozen" and ast.unparse(kw.value) == "True"
            for kw in data.keywords
        )
        custom_init = any(
            isinstance(x, FUNCTION) and x.name == "__init__" for x in node.body
        )
        for child in node.body:
            if isinstance(child, FUNCTION):
                if child.name == "__init__":
                    for attr in ast.walk(child):
                        if (
                            isinstance(attr, ast.Attribute)
                            and isinstance(attr.ctx, ast.Store)
                            and isinstance(attr.value, ast.Name)
                            and attr.value.id == "self"
                            and not attr.attr.startswith("_")
                        ):
                            add(attr.attr, "属性")
                if child.name in ("__init__", "__call__") or not child.name.startswith(
                    "_"
                ):
                    function(child, child.name)
            elif (key := assigned_name(child)) and not key.startswith("_"):
                value = child.value
                role = "字段" if data and not custom_init else "属性"
                if isinstance(value, ast.Call) and ast.unparse(value.func) == "field":
                    options = {kw.arg: kw.value for kw in value.keywords}
                    if "init" in options and not options["init"].value:
                        role = "固定"
                    value = options.get("default")
                    if "default_factory" in options:
                        value = ast.Call(options["default_factory"], [], [])
                add(key, role, getattr(child, "annotation", None), value)
                if frozen:
                    rows[key]["readonly"] = True
    elif isinstance(node, FUNCTION):
        function(node, "")
    elif type_alias(node):
        add("value", "类型", node.value)
        if (
            isinstance(node.value, ast.Subscript)
            and ast.unparse(node.value.value) == "Literal"
        ):
            for item in node.value.slice.elts:
                add(item.value, "取值", item)
    else:
        add("value", "常量", getattr(node, "annotation", None), node.value)
    return rows


def describe(path, node):
    lines = path.read_text().splitlines()
    if isinstance(node, ast.ClassDef):
        kind = "类"
    elif isinstance(node, FUNCTION):
        kind = "函数"
    elif type_alias(node):
        kind = "类型"
    else:
        kind = "常量"
    code = ast.unparse(node) if kind in ("常量", "类型") else signature(node, lines)
    ast.parse(code)
    return {
        "kind": kind,
        "code": code,
        "members": members(node),
        "source": f"{path.relative_to(ROOT).as_posix()}#L{node.lineno}",
    }


def main():
    sys.path[:0] = [str(PACKAGE.parent), str(VFS.parent)]
    import best_sandbox

    # The root package also exports module objects.
    modules = []
    roots = {}
    for name in best_sandbox.__all__:
        value = getattr(best_sandbox, name)
        if isinstance(value, types.ModuleType):
            modules.append(name)
        else:
            roots[name] = value

    # Public modules may re-export symbols from several implementation files.
    # Keep their import paths separate from the source links.
    exports = {}
    paths = set(PACKAGE.glob("[a-z]*.py")) | set(VFS.glob("[a-z]*.py"))
    public_names = {}
    for module in modules:
        owner = getattr(best_sandbox, module)
        if not hasattr(owner, "__all__"):
            continue
        exports[module] = []
        for name in owner.__all__:
            value = getattr(owner, name)
            key = name if name in roots and roots[name] is value else f"{module}.{name}"
            exports[module].append(key)
            origin = getattr(value, "__module__", "")
            if origin.startswith("best_sandbox."):
                paths.add(PACKAGE / (origin.split(".")[-1] + ".py"))
                public_names[origin, name] = key

    symbols = {}
    for path in sorted(paths):
        module = path.stem
        owner = sys.modules.get(f"{path.parent.name}.{module}")
        tree = ast.parse(path.read_text())
        if path.parent == PACKAGE and (module in modules or ast.get_docstring(tree)):
            symbols[module] = {
                "kind": "模块",
                "exports": exports.get(module),
                "code": ast.get_docstring(tree) or "",
                "source": path.relative_to(ROOT).as_posix(),
            }
        for node in tree.body:
            name = (
                node.name
                if isinstance(node, (ast.ClassDef, *FUNCTION))
                else assigned_name(node)
            )
            if not name or name.startswith("_"):
                continue
            # Generic aliases report their origin's __module__, not the declaring module.
            exported = name in roots and getattr(owner, name, None) is roots[name]
            if (
                path.parent == VFS
                and not exported
                and not (
                    module in modules
                    and getattr(getattr(best_sandbox, module), name, None)
                    is getattr(owner, name, None)
                    and hasattr(owner, name)
                )
            ):
                continue
            key = public_names.get(
                (f"{path.parent.name}.{module}", name),
                name if exported else f"{module}.{name}",
            )
            symbols[key] = describe(path, node)
            if isinstance(node, ast.ClassDef):
                for base in node.bases:
                    parent = ast.unparse(base)
                    if parent in ("_Projection", "_Stream", "_Indexed"):
                        symbols[key]["code"] = symbols[key]["code"].replace(
                            f"({parent})", "(Volume)", 1
                        )
                        parent = "Volume"
                    if parent in symbols or parent in roots:
                        symbols[key]["parent"] = parent
    expected = set(best_sandbox.__all__)
    for names in exports.values():
        expected.update(names)
    missing = expected - symbols.keys()
    if missing:
        raise ValueError(f"Missing root definitions: {missing}")
    print(json.dumps(symbols))


if __name__ == "__main__":
    main()
