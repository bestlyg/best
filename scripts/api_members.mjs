import { explain } from "./api_notes.mjs";

// These shapes cross a dict, Record or Callable boundary in the public API.
// Keep them distinct from declarations so the guides identify usage contracts.
function contracts(entries, py) {
  const str = py ? "str" : "string",
    num = py ? "int" : "number";
  function fields(owner, prefix, types, role = "字段") {
    const rows = entries[owner].members;
    for (const [name, type] of Object.entries(types)) {
      const path = prefix + name.replace(/\?$/, "");
      if (!Object.hasOwn(rows, path))
        rows[path] = {
          role,
          type,
          optional: name.endsWith("?"),
          contract: true,
        };
    }
  }
  for (const choice of ["run", "open"]) {
    const callback =
      entries.SandboxBackend.members[
        (py ? "create." : "create.options.") + choice
      ];
    callback.condition = "二选一";
  }
  const limitMap = py ? "dict[str, int]" : "Record<string, number>";
  fields("SandboxManager", "handle.request.", {
    action: str,
    "limits?": limitMap,
  });
  fields("SandboxManager", "handle.return.", {
    action: str,
    changed: py ? "bool" : "boolean",
    limits: limitMap,
    defaults: limitMap,
    minimums: limitMap,
    ceilings: limitMap,
  });
  const table = py ? "dict" : "TomlTable";
  fields("SandboxConfig", (py ? "__init__" : "constructor") + ".data.", {
    "workspace_mode?": str,
    "workspace_commit?": str,
    "limits?": table,
    "lifecycle?": table,
    "lifecycle.session_idle_seconds?": num,
    "lifecycle.session_max_seconds?": num,
    "lifecycle.cleanup_interval_seconds?": num,
    "backend?": table,
    "mounts?": table,
    "env?": py ? "Mapping[str, str]" : "Record<string, string>",
    "runtimes?": py ? "list[RuntimeKind]" : "RuntimeKind[]",
    "permissions?": py ? "dict[str, dict]" : "Record<string, TomlTable>",
    "default_permissions?": str,
  });
  if (!py) {
    fields("BackendFrame", "mounts.[key].", {
      mode: '"sync" | "bind" | "fuse" | "webdav" | "projfs"',
      writable: "boolean",
      "files?": "BackendFileTree",
      "source?": "string",
    });
  }
  if (py) {
    fields("SandboxPermissions", "parse.data.", {
      "filesystem?": "dict",
      "filesystem.deny_read?": "list[str]",
      "filesystem.deny_write?": "list[str]",
      "network?": "dict",
      "network.mode?": "str",
      "network.allowed_domains?": "list[str]",
    });
    fields(
      "Command",
      "handler.",
      { scope: "SessionScope", input: "_Input" },
      "参数",
    );
    fields(
      "Command",
      "handler.",
      { return: "_Output | Awaitable[_Output]" },
      "返回",
    );
    for (const [owner, name] of [
      ["Sandbox", "list"],
      ["Sandbox", "get"],
      ["SandboxSession", "inspect"],
    ])
      fields(owner, name + ".return.", {
        sandboxId: str,
        instanceId: "str | None",
        mounts: "list[str]",
        executions: "dict[str, str]",
      });
  } else {
    if (entries.VolumeFileNotFoundError)
      fields(
        "VolumeFileNotFoundError",
        "",
        { name: str, message: str, "stack?": str, "cause?": "unknown" },
        "属性",
      );
    entries.BackendFrame.members.entry.condition = "按文件执行时必填";
    fields("BackendDispatch", "frame.", {
      op: '"command" | "commandChunk" | "volume" | "workspace" | "phase"',
      "stage?": '"execute" | "collect"',
      "details?": "boolean",
      "file?": str,
      "name?": str,
      "args?": "string[]",
      "path?": str,
      "method?": str,
      "offset?": num,
      "length?": num,
      "size?": num,
      "to?": str,
      "data?": str,
    });
    fields(
      "SandboxServices",
      "handler.",
      { scope: "SessionScope", input: "any" },
      "参数",
    );
    fields("SandboxServices", "handler.", { return: "any" }, "返回");
  }
}

// Keep an override with its own parameters, without leaking a base constructor's
// options into a derived class. Reuse source rows for the SDK's utility types.
function resolveMembers(entries, py) {
  const cache = new Map();
  function resolve(symbol) {
    if (cache.has(symbol)) return cache.get(symbol);
    const entry = entries[symbol];
    const own = entry.members;
    const rows = Object.create(null);
    function include(parent, select = () => true, modify = () => ({})) {
      for (const [path, m] of Object.entries(resolve(parent))) {
        const root = path.split(".")[0];
        if (!Object.hasOwn(own, root) && select(root, m))
          rows[path] = { ...m, origin: parent, ...modify(root, m) };
      }
    }
    if (entry.parent && Object.hasOwn(entries, entry.parent))
      // A session-owning driver uses its handle's run, and the static
      // factory creates independent backends, not driver instances.
      include(
        entry.parent,
        (root) =>
          entry.parent !== "SandboxBackend" ||
          (root !== "create" &&
            !(own.open && (root === "run" || root === "platform"))),
      );
    if (!py && entry.kind === "类")
      for (const [path, row] of Object.entries(own)) {
        if (row.role === "字段" && !path.includes(".")) row.role = "属性";
      }
    if (!py) {
      if (["SandboxOptions", "SandboxSpawnOptions"].includes(symbol))
        include("SharedSandboxOptions");
      if (symbol === "SandboxResult")
        include("CommandResult", (name) => name !== "file");
      if (symbol === "CubeBackendOptions") include("CloudBackendOptions");
      if (symbol === "SandboxConfig") {
        for (const [key, value] of Object.entries(resolve("SandboxOptions"))) {
          if (!["permissions", "backend", "T"].includes(key))
            own["create.options." + key] = {
              ...value,
              origin: "SandboxOptions",
            };
        }
      }
      if (symbol === "MacOSSandboxBackend")
        for (const [key, value] of Object.entries(
          resolve("LocalBackendOptions"),
        ))
          own["constructor.opts." + key] = {
            ...value,
            origin: "LocalBackendOptions",
          };
      if (symbol === "localBackend")
        for (const [key, value] of Object.entries(
          resolve("LocalBackendOptions"),
        ))
          own["options." + key] = { ...value, origin: "LocalBackendOptions" };
    }
    Object.assign(rows, own);
    for (const [path, row] of Object.entries(rows)) {
      if (row.role === "构造") row.type = symbol.split(".").at(-1);
      rows[path] = explain(py ? "python" : "typescript", symbol, path, row);
    }
    if (py) {
      // Show each accepted **kwargs key beside the wrapper that accepts it.
      function forward(to, from, owner = symbol, skip = []) {
        const prefix = from + ".";
        const source = owner === symbol ? rows : resolve(owner);
        for (const [path, m] of Object.entries(source)) {
          if (m.role !== "参数" || !path.startsWith(prefix)) continue;
          const name = path.slice(prefix.length);
          if (name.includes(".") || skip.includes(name)) continue;
          const alias = to + "." + name;
          if (!rows[alias])
            rows[alias] = {
              ...m,
              keyword: true,
              contract: true,
              via: from,
              origin: owner,
            };
        }
      }
      if (symbol === "Sandbox") forward("create", "__init__");
      if (symbol === "SandboxSession" || symbol === "VirtualFileSystem") {
        if (symbol === "SandboxSession")
          for (const lang of ["bash", "python", "ts", "js"])
            forward(lang, "run", symbol, ["kind"]);
        forward("write_file", "upload", symbol, ["data"]);
      }
      if (symbol === "CubeSandboxBackend")
        forward("__init__", "__init__", "E2BSandboxBackend");
      if (symbol === "SandboxConfig") {
        forward("create", "create", "Sandbox", ["backend", "permissions"]);
        rows["create.runtimes"].default = "配置中的 runtimes";
        rows["create.runtimes"].description =
          "显式传入时替换配置的入口列表。配置也未指定时，默认启用 bash 和 python。";
      }
    }
    cache.set(symbol, rows);
    return rows;
  }
  return resolve;
}
const method = (row) => ["方法", "构造"].includes(row.role);
const anchor = (slug, path) =>
  slug +
  "-" +
  path
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
const code = (text) => "`" + text.replaceAll("|", "\\|") + "`";
function typeLabel(type, slugs) {
  // Link local and auxiliary names without changing the type spelling.
  return type
    .split(/(\b[A-Za-z_]\w*\b)/)
    .map((token) => {
      if (!token) return "";
      const target =
        slugs.get(token) ??
        slugs.get("backend." + token) ??
        slugs.get("backends." + token);
      if (!target || !/^[A-Z]/.test(token)) return token;
      return '<a href="./' + target + '">' + token + "</a>";
    })
    .join("");
}
function escapeText(text) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll("|", "&#124;")
    .replaceAll("[", "&#91;")
    .replaceAll("]", "&#93;")
    .replaceAll("`", "&#96;")
    .replaceAll("*", "&#42;");
}
function formatType(row, slugs) {
  let type = row.type;
  // Inline return structures have individual rows below. The complete signature
  // is always available in the definition block, including third-party generics.
  if (type.length > 112) {
    if (type.startsWith("{"))
      type = type.endsWith("[]")
        ? "object[]"
        : type.endsWith("undefined")
          ? "object | undefined"
          : "object";
    else if (type.startsWith("Promise<{")) type = "Promise<object>";
    else if (type.startsWith("(cmd:")) type = "(cmd, opts) => Promise<object>";
  }
  return (
    '<code class="api-type">' + typeLabel(escapeText(type), slugs) + "</code>"
  );
}
function metadata(m, slugs, py) {
  const hints = [];
  if (m.static) hints.push(py ? "类方法" : "静态");
  if (m.async) hints.push("async");
  if (m.readonly) hints.push("只读");
  hints.push(
    m.role === "方法" ? "方法返回" : m.role === "泛型" ? "泛型约束" : m.role,
  );
  if (m.binding)
    hints.push(
      m.binding.startsWith("{") ? "选项对象内" : code(m.binding) + " 内",
    );
  if (m.keyword) hints.push(m.via ? "关键字" : "仅限关键字");
  if (m.condition) hints.push(m.condition);
  if (!m.condition && m.default !== undefined && m.role === "参数")
    hints.push("可选");
  if (m.default !== undefined)
    hints.push(
      (m.role === "固定" || m.role === "常量" ? "值 " : "默认 ") +
        code(m.default),
    );
  else if (!m.condition) {
    if (m.optional) hints.push("可选");
    else if (["参数", "字段"].includes(m.role)) hints.push("必填");
  }
  if ((m.contract && !m.via) || m.inferred) hints.push("调用约定");
  if (m.via)
    hints.push(
      "转交 [" +
        code(m.via) +
        "](./" +
        slugs.get(m.origin) +
        "#" +
        anchor(slugs.get(m.origin), m.via) +
        ")",
    );
  else if (m.origin)
    hints.push("来自 [" + m.origin + "](./" + slugs.get(m.origin) + ")");
  return hints.join(" · ");
}
function formatMember(symbol, path, m, root, slugs, py, ids) {
  const id = anchor(slugs.get(symbol), path);
  if (ids.has(id)) throw Error("Duplicate member anchor " + id);
  ids.add(id);
  let name = root && path !== root ? path.slice(root.length + 1) : path;
  if (name === "value") name = symbol.split(".").at(-1);
  if (name === "return") name = "返回值";
  if (name.startsWith("return."))
    name = (root === "list" ? "返回项." : "返回值.") + name.slice(7);
  if (method(m)) name += "()";
  const link =
    '<a class="api-member" id="' +
    id +
    '" data-path="' +
    escapeText(path) +
    '" href="#' +
    id +
    '"><code>' +
    escapeText(name).replaceAll("__", "&#95;&#95;").replaceAll(".", ".<wbr>") +
    "</code></a>";
  return (
    "| " +
    link +
    "<br>" +
    formatType(m, slugs) +
    "<br><small>" +
    metadata(m, slugs, py) +
    "</small> | " +
    m.description +
    " |"
  );
}
export function renderMembers(language, entries, slugs) {
  const py = language === "python";
  contracts(entries, py);
  const resolve = resolveMembers(entries, py);
  const ids = new Set(slugs.values());
  const result = new Map();
  for (const [key, entry] of Object.entries(entries)) {
    if (!slugs.has(key)) throw Error("Missing heading for " + key);
    if (entry.kind === "模块") continue;
    const rows = resolve(key);
    const methods = Object.keys(rows).filter(
      (k) => method(rows[k]) && !k.includes("."),
    );
    methods.sort(
      (a, b) =>
        Number(rows[b].role === "构造") - Number(rows[a].role === "构造"),
    );
    const chunks = [];
    if (methods.length > 3) {
      chunks.push(
        "**方法索引**　" +
          methods
            .map((k) => "[" + code(k) + "](#" + anchor(slugs.get(key), k) + ")")
            .join(" · "),
      );
    }
    const groups = new Map(["", ...methods].map((name) => [name, []]));
    for (const [path, m] of Object.entries(rows)) {
      const root =
        methods.find((k) => k === path || path.startsWith(k + ".")) ?? "";
      groups.get(root).push(formatMember(key, path, m, root, slugs, py, ids));
    }
    for (const [root, lines] of groups) {
      if (!lines.length) continue;
      if (root) chunks.push("## " + code(root));
      else
        chunks.push(
          entry.kind === "函数" ? "## 参数与返回值" : "## 成员与类型",
        );
      const title =
        "[" +
        code(key) +
        "](#" +
        slugs.get(key) +
        ")" +
        (root ? " · " + code(root) : " · 成员与类型");
      chunks.push(
        ["| " + title + " | 作用与约束 |", "| --- | --- |", ...lines].join(
          "\n",
        ),
      );
    }
    if (!chunks.length) throw Error("No documented members for " + key);
    result.set(key, chunks.join("\n\n"));
  }
  return result;
}
