"""Build the TOML member tables and field index from both public JSON schemas."""

import argparse
import json
import re
import tomllib
from collections import defaultdict
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
PROFILE = "permissions.*"
# Each note supplies the runtime default and the behavior that JSON Schema
# cannot express. Types, bounds, enum choices and required keys come from Schema.
NOTES = {
    "mounts": (
        "`{}`",
        "受信宿主目录映射。分层时整表替换，目标名不能和程序提供的挂载重复。",
    ),
    "mounts.*": (
        None,
        "星号替换为顶级目录名，如 project 对应 /project。以小写字母开头，后续可用小写字母、数字、下划线和短横线。最多 255 个字符。可使用 /workspace，不能覆盖临时目录或系统路径，也不能使用 Windows 设备名。",
    ),
    "mounts.*.type": (None, "指定目录卷。服务卷通过程序构造。"),
    "mounts.*.path": (
        None,
        "宿主机已存在的专用目录的绝对路径，不能使用文件系统根目录。",
    ),
    "mounts.*.mode": (
        '`"sync"`',
        "sync 使用同步副本。bind 直接挂载整个目录，限本地 Linux 和 Docker。",
    ),
    "mounts.*.writable": (
        "`false`",
        "开启全部修改能力，仍受会话权限限制。bind 会立即修改源文件，退出失败也不撤销。",
    ),
    "backend.docker.lifecycle": (
        '`"execution"`',
        "execution 每次运行使用独立容器。session 在同一会话内复用容器，失败、超时或视图变化时回收。",
    ),
    "workspace_mode": (
        "sync",
        "所有同步卷的传输方式，增量传输要求双向通道。后层可覆盖。",
    ),
    "workspace_commit": (
        "success",
        "执行成功、完整退出或由宿主手动提交。后层可覆盖。",
    ),
    "lifecycle": (
        "按字段默认",
        "SDK 的[会话生命周期](../concepts/session#expiry)。按字段继承。已配置时不能在 create 中重复指定。",
    ),
    "limits": (
        "按平台默认",
        "宿主资源上限。后层可覆盖。详见[资源限制](../concepts/isolation#资源限制)。",
    ),
    "runtimes": (
        'Python `["bash", "python"]`，Node `["bash", "ts"]`',
        "按顺序启用脚本入口。显式列表整体替换默认值，执行端要安装对应解释器。分层时整体替换。",
    ),
    "default_permissions": (
        "不选命名模板",
        "填入 [permissions](./permissions) 中的模板名。未选择模板时禁止联网，文件拒绝列表为空。管理员限制仍然生效。",
    ),
    "env": ("`{}`", "向脚本和回调传入普通字符串。加载顺序和保留名称见 [env](./env)。"),
    "env.*": (
        "变量不存在",
        "每个键代表一个变量名。名称匹配 `[A-Za-z_][A-Za-z0-9_]*`，还需避开[保留名和前缀](../concepts/environment#校验规则)。值允许空字符串，禁止 NUL。",
    ),
    "backend": (
        "自动选择本机后端",
        "选择执行环境并设置各后端参数。后层整体替换。上层已有挂载时必须重新声明或清空挂载。详见 [backend](./backend)。",
    ),
    "permissions": (
        "`{}`",
        "按名称组织可复用的权限模板。用 [default_permissions](./sandbox#default-permissions) 或创建时的 `profile` 选择。",
    ),
    PROFILE: (
        "无预设模板",
        "星号代表自定义模板名，如 `reports`。每个模板可以独立配置网络与文件规则，也可以继承一个父模板。",
    ),
    PROFILE + ".extends": (
        "无父模板",
        "从一个已定义的模板继承规则。先合并父模板，再覆盖子模板中的同名键。不存在的父级和循环引用会导致加载失败。",
    ),
    PROFILE + ".network": (
        "禁止联网",
        "设置[网络模式与域名列表](./network)。存在父模板时先继承父级设置。",
    ),
    PROFILE + ".filesystem": (
        "无额外拒绝规则",
        "限制[逻辑路径的读取与写入](./filesystem)。同名数组会替换父模板中的整个列表。",
    ),
    "backend.type": (
        '`"local"`',
        "指定后端。选择 `local` 时，macOS、Linux 和 Windows 分别读取 `macos`、`linux` 和 `wsl` 表。其他值直接选择同名表。",
    ),
    "backend.macos.volume_mode": (
        '`"webdav"`',
        "WebDAV 用系统客户端按需读取只读服务卷。可写卷使用同步回写。显式选择 `fuse` 需要 macFUSE 5，实时服务卷只支持读取。TypeScript SDK 在此模式需要 `koffi`。",
    ),
    "backend.macos.runtime_paths": (
        "空数组",
        "最多 32 个受信依赖的绝对路径。只读授权给单个文件或目录树，不会自动加入 PATH。",
    ),
    "backend.macos.python": (
        'Python SDK 用 `sys.executable`，Node SDK 用 `"python3"`',
        "在宿主上解析 Python 解释器名称或路径。用于 Python 脚本，解释器及依赖必须能在 Seatbelt 限制下读取。",
    ),
    "backend.linux.volume_mode": (
        '`"fuse"`',
        "通过 FUSE 按需访问服务卷，要求可访问 `/dev/fuse` 且安装 libfuse 2 或 libfuse 3 和卸载工具。TypeScript SDK 的实时挂载还需要 `koffi`。选 `sync` 时在执行前准备文件视图。",
    ),
    "backend.wsl.distribution": (
        "系统默认发行版",
        "填写 `wsl.exe --list --quiet` 显示的 WSL2 注册名。限 1–128 个字符，以英文字母或数字开头，还可含点、下划线、连字符和非末尾空格。",
    ),
    "backend.wsl.volume_mode": (
        '`"fuse"`',
        "在 WSL2 发行版内挂载服务卷。使用 `fuse` 需要发行版内的 FUSE 设备、libfuse 2 或 libfuse 3 和卸载工具。TypeScript SDK 还需要 Linux 版 `koffi`。选 `sync` 可跳过这些挂载依赖。",
    ),
    "backend.projfs.volume_mode": (
        '`"projfs"`',
        "通过 Windows 可选组件 Client-ProjFS 按需读取只读服务卷。可写卷同步回写。选 `sync` 时无需加载该组件。",
    ),
    "backend.winfsp.volume_mode": (
        '`"fuse"`',
        "使用 WinFsp 2.x 实时读写授权卷。宿主需能创建目录符号链接，每个并发实时卷占用一个空闲盘符。选 `sync` 无需驱动或盘符。",
    ),
    "backend.docker.image": (
        None,
        "Docker 已有的本地镜像引用，支持标签和摘要。至少两个字符，首字符为英文字母或数字，其余可用英文字母、数字和 `./_:@-`。镜像需包含所选解释器。",
    ),
    "backend.microvm.host": (
        None,
        "SSH 目的地址，可写主机名、SSH 别名或 `user@host`。以英文字母或数字开头，后续还允许 `._@:-`。端口使用单独的 `port` 字段。",
    ),
    "backend.microvm.port": (
        "由 SSH 配置决定，通常为 `22`",
        "指定连接端口。设置后以 `-p` 传给 SSH 客户端。",
    ),
    "backend.microvm.ssh": (
        '`"ssh"`',
        "宿主 OpenSSH 客户端的名称或路径。只写单个可执行文件，不在其中拼接参数。",
    ),
    "backend.microvm.identity_file": (
        "由 SSH 客户端选择",
        "宿主私钥文件路径，以 `-i` 参数传递。建议使用绝对路径，确保启动 SDK 的用户可以读取。",
    ),
    "backend.microvm.volume_mode": (
        '`"sync"`',
        "在 SSH 通道上传输文件快照。选择 `fuse` 会通过同一通道处理实时卷回调，需要在虚拟机内配置 FUSE。TypeScript SDK 的实时挂载还需要来宾能加载 Linux 版 `koffi`。",
    ),
    "backend.agentenv.template": (
        None,
        "交给 `aenv start` 的模板标识。以英文字母或数字开头，后续还允许 `_./:@-`。模板需包含 Bash、Bubblewrap、对应 SDK 的解释器和所用脚本的解释器。SDK 可自动上传执行模块。",
    ),
    "backend.agentenv.cli": (
        '`"aenv"`',
        "宿主 AgentENV 客户端的名称或路径。由部署方完成认证，SDK 用它启动、执行和回收实例。",
    ),
    "backend.cube.endpoint": (
        None,
        "Cube 控制面 API 地址，用于分配、续租和删除虚拟机。使用带主机名的 HTTP 或 HTTPS URL，不含账号、密码、查询参数或片段。",
    ),
    "backend.cube.sandbox_url": (
        None,
        "来宾服务地址，用于命令和回调通信。使用带主机名的 HTTP 或 HTTPS URL，不含账号、密码、查询参数或片段。确保宿主能访问来宾入口。",
    ),
}

for backend in ("winfsp", "projfs"):
    NOTES[f"backend.{backend}.python"] = (
        "在宿主 PATH 查找 `python.exe`",
        "Windows Python 可执行文件。使用 AppContainer 可读取的系统级安装，建议用 TOML 单引号保留路径中的反斜杠。",
    )

for backend, mode in (("cube", "fuse"), ("e2b", "sync")):
    for name, note in {
        "template": (
            None,
            "创建实例时使用的模板标识。模板需提供 Bash、Bubblewrap、对应 SDK 的解释器和所用脚本的解释器。SDK 可自动上传 Linux 执行模块。",
        ),
        "api_key_file": (
            None,
            "宿主上的密钥文件绝对路径。构建后端时读取文件并去掉首尾空白，剩余内容不能为空。此字段不向脚本注入密钥。",
        ),
        "max_instances": (
            "`4`",
            "单个后端对象的实例总上限，包含使用中和空闲实例。容量不足时先尝试回收空闲实例，仍无容量则报错。",
        ),
        "failure_retention_seconds": (
            "`0`",
            "最后一次命令明确返回非零状态后，关闭会话时隔离保留实例的最长秒数。默认关闭。保留实例占用配额，容量不足、关闭后端或提供方回收可提前结束。授权撤销时应调用会话失效接口。",
        ),
        "idle_seconds": (
            "`0`",
            "会话结束后保留健康实例的秒数。`0` 立即回收。正数允许相同隔离键和版本的会话复用空闲实例，不保证工作区持久化。",
        ),
        "volume_mode": (
            f'`"{mode}"`',
            "选择 `sync` 在来宾中暂存文件，或选择 `fuse` 通过回调按需访问服务卷。后者需要模板提供 FUSE 环境。TypeScript SDK 的实时挂载还需要来宾能加载 Linux 版 `koffi`。",
        ),
    }.items():
        NOTES[f"backend.{backend}.{name}"] = note

for name, description in {
    "macos": "在 macOS 上使用 Seatbelt 隔离本机进程。",
    "linux": "在 Linux 上通过 Bubblewrap 运行脚本。",
    "wsl": "在 Windows 上使用 WSL2 的 Linux 执行环境。",
    "projfs": "在 Windows AppContainer 中按需读取只读卷。",
    "winfsp": "在 Windows AppContainer 中通过 WinFsp 实时读写。",
    "docker": "指定已准备的本机容器镜像。",
    "microvm": "通过 SSH 访问已创建的 Linux 虚拟机。",
    "agentenv": "通过 AgentENV CLI 按模板创建临时环境。",
    "e2b": "选择 E2B 云模板、凭据和实例池参数。",
    "cube": "配置 Cube 控制面、来宾入口和实例池。",
}.items():
    NOTES[f"backend.{name}"] = (
        None if name in {"docker", "microvm", "agentenv", "e2b", "cube"} else "`{}`",
        f"{description}参见 [{name} 字段](./{name})。",
    )

LIMITS = {
    "network": (
        "禁止联网",
        "规定应用可获得的最大网络权限。只要提供了管理员文件，即使省略该表，管理员网络策略也默认为 `deny`。",
    ),
    "filesystem": (
        "无额外拒绝规则",
        "管理员拒绝路径与应用拒绝路径合并。子模板和会话都不能撤销管理员的限制。",
    ),
}
for key, note in {
    "network.mode": (
        '`"deny"`',
        "`deny` 禁止联网，`allow` 不增加网络限制，`allowlist` 仅允许列表内的域名。内置后端只接受最终网络策略为 `deny` 的会话。",
    ),
    "network.allowed_domains": (
        "`[]`",
        "模式为 `allowlist` 时必须提供非空列表。其余模式应省略或留空。多个白名单按完全相同的域名条目求交集，交集为空时禁止联网。",
    ),
    "filesystem.deny_read": (
        "`[]`",
        "拒绝读取指定逻辑路径及其子路径，同时禁止写入。按完整路径段匹配，`/workspace/raw` 不会匹配 `/workspace/raw2`。",
    ),
    "filesystem.deny_write": (
        "`[]`",
        "拒绝在指定逻辑路径及其子路径下创建、修改和删除文件。读取仍取决于卷能力和读权限。",
    ),
}.items():
    NOTES[f"{PROFILE}.{key}"] = note
    LIMITS[key] = note


def schema_fields(schema):
    def walk(node, path=""):
        children = dict(node.get("properties", {}))
        if isinstance(node.get("additionalProperties"), dict):
            children["*"] = node["additionalProperties"]
        for name, child in children.items():
            key = f"{path}.{name}" if path else name
            if "$ref" in child:
                child = schema["$defs"][child["$ref"].split("/")[-1]]
            yield key, child, name in node.get("required", [])
            yield from walk(child, key)

    return list(walk(schema))


def page_for(path):
    parts = path.split(".")
    if path == "mounts":
        return "mounts"
    if len(parts) == 1 or parts[0] in ("limits", "lifecycle"):
        return "sandbox"
    if parts[0] == "backend" and len(parts) == 3:
        return parts[1]
    if parts[0] == "permissions" and len(parts) == 4:
        return parts[2]
    return parts[0]


def signature(field):
    enum = field.get("enum") or field.get("items", {}).get("enum")
    kind = field.get("type", "string")
    types = {
        "array": "字符串数组",
        "string": "字符串",
        "integer": "整数",
        "boolean": "布尔值",
        "object": "表",
    }
    constraints = []
    if enum:
        constraints.append("取值 " + "、".join(f'`"{v}"`' for v in enum))
    if field.get("minLength") or field.get("items", {}).get("minLength"):
        constraints.append("元素不能为空字符串" if kind == "array" else "非空")
    if field.get("minItems"):
        constraints.append(f"至少 {field['minItems']} 项")
    if field.get("uniqueItems"):
        constraints.append("不可重复")
    if "minimum" in field:
        constraints.append(f"{field['minimum']}–{field['maximum']}")
    return types[kind], "，".join(constraints)


def render(path, field, required, note, admin):
    default, description = note
    # A backend table is necessary when the selected backend has required keys.
    required = required or bool(field.get("required"))
    if required != (default is None):
        raise ValueError(f"{path}: required flag and documented default disagree")
    status = "选用此后端时必填 · 无默认值" if required else "可选"
    if path.startswith("mounts.") and required:
        status = "声明此挂载时必填 · 无默认值"
    if path.endswith(".allowed_domains"):
        status = "allowlist 模式必填"
    if default is not None:
        status += " · 默认 " + default
    if "default" in field and default != f"`{json.dumps(field['default'])}`":
        raise ValueError(f"{path}: documented default differs from schema")
    kind, bounds = signature(field)
    if bounds:
        description = bounds + "。" + description
    anchor = (
        path.replace("*", "name" if path.startswith(("mounts.", "env.")) else "profile")
        .replace(".", "-")
        .replace("_", "-")
    )
    key = ("requirements.toml · " if admin else "sandbox.") + path
    display = ("" if admin else "sandbox.") + path.replace("*", "&#42;")
    member = (
        f'<a class="api-member" id="{anchor}" data-path="{key}" href="#{anchor}"><code>{display}</code></a>'
        f'<br><code class="api-type">{kind}</code><br><small>{status}</small>'
    )
    return anchor, f"| {member} | {description} |"


def check_example(source, paths, page):
    # Each example is a standalone file and demonstrates every row on its page.
    sample = tomllib.loads(re.search(r"```toml\n(.*?)\n```", source, re.DOTALL)[1])

    if page != "requirements":
        sample = sample["sandbox"]

    def present(value, parts):
        if not parts:
            return True
        if parts[0] == "*":
            return any(present(item, parts[1:]) for item in value.values())
        return parts[0] in value and present(value[parts[0]], parts[1:])

    for path in paths:
        if not present(sample, path.split(".")):
            raise ValueError(f"{page} example is missing {path}")


def generate_limits(fields, check):
    """Generate SDK literals without a runtime dependency on the documentation site."""

    def write(file, body, markers=None):
        source = file.read_text() if file.exists() else ""
        if markers:
            start, end = markers
            offset = source.index(start)
            body = source[:offset] + body + source[source.index(end, offset) :]
        if body != source:
            if check:
                raise ValueError(f"{file} is out of date. Run pnpm run docs:toml")
            file.write_text(body)

    def camel(key):
        return re.sub(r"_([a-z])", lambda m: m[1].upper(), key)

    for key, spec in fields.items():
        if spec["type"] != "integer" or spec["minimum"] != 1:
            raise ValueError(f"Unexpected resource limit type or lower bound: {key}")
        default = "共用输出预算" if key == "stderr_bytes" else "使用后端默认"
        if "default" in spec:
            default = f"`{spec['default']}`"
        NOTES[f"limits.{key}"] = default, spec["description"]

    py = DOCS.parent / "packages/sandbox/python/src/best_sandbox"
    ts = DOCS.parent / "packages/sandbox/typescript/src/limits.mts"
    header = "Generated from sandbox.schema.json by pnpm run docs:toml."
    tables = {"maximum": "_MAX_LIMITS", "default": "_DEFAULT_LIMITS"}
    constants = f"# {header}\n"
    declarations = f"// {header}\nexport type ResourceLimits = Readonly<{{\n"
    declarations += "".join(f"  {camel(k)}?: number;\n" for k in fields) + "}>;\n"
    for name, variable in tables.items():
        values = {k: v[name] for k, v in fields.items() if name in v}
        constants += variable + " = {\n"
        constants += "".join(f'    "{k}": {v},\n' for k, v in values.items()) + "}\n"
        declarations += (
            "const maximum = {\n"
            if name == "maximum"
            else "export const limitDefaults = {\n"
        )
        declarations += (
            "".join(f"  {camel(k)}: {v},\n" for k, v in values.items()) + "};\n"
        )
    write(py / "_limit_values.py", constants)
    write(
        py / "config.py",
        f"    # {header}\n"
        + "".join(f"    {k}: int | None = None\n" for k in fields)
        + "\n",
        ("    # Generated from sandbox.schema.json", "    def __post_init__("),
    )
    write(
        ts,
        declarations,
        ("// Generated from sandbox.schema.json", "export function resourceLimits"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check

    def update(file, body):
        source = file.read_text()
        mdx = file.suffix == ".mdx"
        if mdx:
            body = body.replace(' class="', ' className="').replace("<br>", "<br />")
        before, start, rest = source.partition(
            "{/* fields */}" if mdx else "<!-- fields -->"
        )
        _, end, after = rest.partition("{/* /fields */}" if mdx else "<!-- /fields -->")
        if not start or not end:
            raise ValueError(f"Missing field markers in {file}")
        result = f"{before}{start}\n\n{body}\n\n{end}{after}"
        if result != source:
            if check:
                raise ValueError(f"{file} is out of date. Run pnpm run docs:toml")
            file.write_text(result)
        return result

    pages = defaultdict(dict)
    for name, notes in [("sandbox", NOTES), ("requirements", LIMITS)]:
        schema = json.loads((DOCS / "public" / f"{name}.schema.json").read_text())
        if name == "sandbox":
            schema = {**schema["properties"]["sandbox"], "$defs": schema["$defs"]}
            generate_limits(schema["properties"]["limits"]["properties"], check)
            for name_, spec in schema["properties"]["lifecycle"]["properties"].items():
                NOTES[f"lifecycle.{name_}"] = (
                    f"`{spec['default']}`",
                    spec["description"],
                )
        fields = schema_fields(schema)
        if diff := {key for key, _, _ in fields} ^ notes.keys():
            raise ValueError(f"{name} fields and notes differ: {sorted(diff)}")
        for key, field, required in fields:
            admin = name == "requirements"
            page = name if admin else page_for(key)
            pages[page][key] = render(key, field, required, notes[key], admin)

    root = DOCS / "toml"
    sources = {p.stem: p for p in root.iterdir() if p.suffix in (".md", ".mdx")}
    if diff := sources.keys() ^ pages.keys():
        raise ValueError(f"TOML pages differ from schema: {sorted(diff)}")
    for page, items in pages.items():
        table = ["| 字段与类型 | 用途与约束 |", "| --- | --- |"]
        table.extend(row for _, row in items.values())
        source = update(sources[page], "\n".join(table))
        check_example(source, items, page)

    index = []
    seen = set()
    for section, entries in [
        (
            "应用与权限",
            ["sandbox", "env", "mounts", "permissions", "network", "filesystem"],
        ),
        (
            "执行后端",
            [
                "backend",
                "macos",
                "linux",
                "wsl",
                "projfs",
                "winfsp",
                "docker",
                "microvm",
                "agentenv",
                "e2b",
                "cube",
            ],
        ),
        ("管理员策略", ["requirements"]),
    ]:
        index.append(f"### {section}\n")
        for page in entries:
            seen.add(page)
            label = {
                "sandbox": "sandbox.toml",
                "requirements": "requirements.toml",
                "network": "permissions.*.network",
                "filesystem": "permissions.*.filesystem",
            }.get(
                page,
                page
                if page in ("env", "permissions", "backend", "mounts")
                else "backend." + page,
            )
            if page not in ("sandbox", "requirements"):
                label = "sandbox." + label
            title = sources[page].read_text().split("# ", 1)[1].splitlines()[0]
            index.append(f"- [{label}](./toml/{page}) {title}")
            prefix = "" if page == "requirements" else "sandbox."
            links = [
                f'<a href="./toml/{page}#{anchor}">{prefix}{path.replace("*", "&#42;")}</a>'
                for path, (anchor, _) in pages[page].items()
            ]
            index.append('  <span class="toml-links">' + " ".join(links) + "</span>")
        index.append("")
    if seen != pages.keys():
        raise ValueError("Missing TOML index entries")
    update(DOCS / "toml.mdx", "\n".join(index).strip())
    print(
        f"TOML: {len(pages)} pages, {len(NOTES)} sandbox fields, {len(LIMITS)} administrator fields checked"
    )


if __name__ == "__main__":
    main()
