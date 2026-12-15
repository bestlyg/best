// Explanations shared by the two API guides. Declaration types take precedence.
// A [type, explanation] pair supplies the usage type for unannotated Python members.
const group = (prefix, fields) =>
  Object.fromEntries(
    Object.entries(fields).map(([name, value]) => [prefix + "." + name, value]),
  );
const ctor = (name, params, summary) => ({
  constructor: [name, summary],
  ...group("constructor", params),
});

const serviceType = "服务注册表的类型。键是可调用名称，值决定输入与返回类型。";
const env =
  "显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。";
const identity =
  "宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。";
const sessionId =
  "逻辑会话编号，省略时自动生成。复用编号只会复用存储路径，不会共享默认内存卷。";
const executionId =
  "本轮执行编号，省略时自动生成。它参与快照路径计算，与单次脚本调用 ID 分开。";
const runtimes =
  "按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。";
const backend = [
  "SandboxBackend | None",
  "计算提供方。默认按平台选择，首次需要执行脚本时才打开句柄。",
];
const shared = {
  vfs: [
    "VirtualFileSystem | None",
    "复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。含 /workspace 的视图只能传给 spawn。",
  ],
  T: serviceType,
  env,
  mounts: [
    "Sequence[Mount]",
    "要挂载的卷。目标路径必须唯一，默认没有额外挂载。",
  ],
  commands: [
    "Sequence[Command]",
    "允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。",
  ],
  services: [
    "Mapping[str, Callable] | None",
    "按名注册宿主函数，仅能由会话的 call 调用。默认空。",
  ],
  permissions: [
    "SandboxPermissions | None",
    "文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。",
  ],
};
const createOptions = {
  ...shared,
  identity,
  runtimes,
  backend,
  observer: [
    "Observer | None",
    "同步接收生命周期事件，默认不注册。处理器异常不会中断任务。",
  ],
  logger: [
    "Logger | None",
    "接收序列化的事件文本，默认关闭。避免将敏感数据放入调用编号。",
  ],
  plugins: [
    "Sequence[Observer]",
    "附加观测器列表，默认空。按传入顺序在主观测器之后执行。",
  ],
};
const spawnOptions = {
  ...shared,
  sessionId,
  executionId,
  mounts: [
    "Sequence[Mount]",
    "追加本轮挂载。可在此指定 /workspace，省略时自动创建独立可写内存卷。",
  ],
  commands: [
    "Sequence[Command]",
    "追加本轮命令，不能与已有命令重名。关闭会话时失效。",
  ],
  services: [
    "Mapping[str, Callable] | None",
    "本轮可调用的宿主服务。同名项覆盖 Sandbox 上的默认服务。",
  ],
  deferCompute: [
    "bool",
    "默认延迟到首次脚本调用才分配计算资源。关闭延迟时，打开会话就会连接后端。",
  ],
};
const snapshot = {
  sandboxId: "本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。",
  instanceId:
    "后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。",
  mounts: "可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。",
  executions:
    "以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。",
  "executions.[key]": "单个调用最近一次记录的状态。键使用脚本的调用 ID。",
};
const closeBox = [
  "None",
  "释放后端保留的空闲资源。若仍有活动会话，先关闭这些会话再重试。",
];
const closeSession = [
  "None",
  "取消未完成任务并释放后端句柄。关闭后不能再提交脚本或访问工作区。",
];
const signal = "可选取消信号。请求取消后仍应等待原调用结束，再使用同一份文件。";
const timeout = [
  "float",
  "脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。",
];
const maxOutputBytes = [
  "int",
  "标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。",
];
const callId = [
  "str | None",
  "本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。",
];
const runOptions = {
  timeout,
  maxOutputBytes,
  callId,
  signal,
  env: "仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。",
};
const scriptParams = {
  code: ["str", "传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。"],
  opts: "本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。",
  env: runOptions.env,
  "**kwargs": [
    "int | float | str | None",
    "其余关键字与 run 一致。超时默认 30 秒，输出上限默认 1 MiB，调用 ID 默认自动生成。",
  ],
};
const script = (name, desc) => ({
  [name]: ["SandboxResult", desc],
  ...group(name, scriptParams),
});
const filePath = [
  "str",
  "含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。",
];
const fileLimit = [
  "int",
  "允许读取的最大字节数，默认 32 MiB。内容过大时读取失败，不返回截断数据。",
];
const exclusive = [
  "bool",
  "默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。",
];
const sandbox = {
  T: serviceType,
  ...ctor(
    "Sandbox",
    createOptions,
    "创建共享配置对象，不启动计算。通常使用 create。",
  ),
  identity: [
    "SandboxIdentity",
    "此对象持有的规范化身份。所有子会话共用同一个隔离键和版本。",
  ],
  env: [
    "Mapping[str, str]",
    "只读的默认环境。子会话可按键覆盖，宿主进程环境不会自动复制。",
  ],
  backend: [
    "SandboxBackend",
    "当前选择的计算后端。关闭 Sandbox 时会释放它保留的资源。",
  ],
  mounts: [
    "tuple[Mount, ...]",
    "每次打开会话时加入的共享卷。私有工作区需要在 spawn 时配置。",
  ],
  permissions: [
    "SandboxPermissions",
    "后续会话权限的上限。与每次 spawn 传入的限制取交集。",
  ],
  services: [
    "dict[str, Callable]",
    "共享的宿主服务表，在会话创建时与本次指定的服务合并。",
  ],
  commands: [
    "tuple[Command, ...]",
    "所有会话共用的命令定义。脚本只能调用已注册的回调。",
  ],
  logger: ["Logger | None", "当前事件日志接收器。未设置时不写日志。"],
  runtimes:
    "已启用入口的只读名称列表，决定会话可运行的语言和适配器注册的工具。",
  create: [
    "Sandbox",
    "从宿主配置创建 Sandbox。配置错误会在建立会话或申请实例之前被拒绝。",
  ],
  ...group("create", {
    ...createOptions,
    options:
      "共享配置。可设置身份、运行时、挂载、扩展与后端，省略时使用本地默认值。",
    "**kwargs": [
      "Any",
      "转交给构造器的选项包括 backend、mounts、commands、services、permissions、observer、logger 和 plugins。",
    ],
  }),
  spawn: [
    "AsyncContextManager[SandboxSession]",
    "打开独立的会话和执行队列。使用结束后应关闭，Python 退出 async with 时自动关闭。",
  ],
  ...group("spawn", {
    ...spawnOptions,
    U: "本次追加的服务表类型。返回值会同时保留共享服务与会话服务的类型。",
    opts: "本轮的存储编号、挂载、服务、权限与启动策略。省略时使用新的工作区。",
  }),
  list: [
    "list[dict]",
    "返回所有活动会话的元数据快照。每一项的字段与 inspect 一致。",
  ],
  get: [
    "dict | None",
    "按本次打开的句柄 ID 查找快照。找不到或已关闭时返回空值。",
  ],
  "get.sandboxId": ["str", "传入会话的 sandbox ID，逻辑会话编号不能替代它。"],
  ...group("list.return", snapshot),
  ...group("get.return", snapshot),
  close: closeBox,
  "[Symbol.asyncDispose]":
    "在 await using 作用域结束时自动调用 close，先释放子会话。",
};
const session = {
  T: serviceType,
  ...ctor(
    "SandboxSession",
    {
      owner: ["Sandbox", "创建此句柄的 Sandbox，提供共享配置和后端。"],
      scope: [
        "SessionScope",
        "当前调用的身份、编号、权限和环境。应由 spawn 建立。",
      ],
      backend: "当前会话委托计算的后端。直接构造时需自行管理它的生命周期。",
      mounts: ["Sequence[Mount]", "合并后的挂载定义，必须保证目标唯一。"],
      commands: ["dict[str, Callable]", "已校验且按名称索引的命令处理器。"],
      handlers: "按命令名查找处理函数的映射，处理来宾发起的已授权回调。",
      services: [
        "Mapping[str, Callable]",
        "合并后的宿主服务，提供给 call 方法。",
      ],
      emit: "向持有者报告生命周期事件的回调。",
      "emit.op": "事件名称，例如 execution.start。",
      "emit.fields": "可选事件元数据，例如调用 ID 和耗时。",
      "emit.return": "同步发送，不读取回调返回值。",
      runtimes: "宿主允许的语言标识。省略时仅启用 Bash、TypeScript。",
    },
    "会话的底层构造器。应用应使用 Sandbox.spawn 以正确登记和清理会话。",
  ),
  scope: [
    "SessionScope",
    "当前身份与权限快照。会话默认环境可从 scope.env 读取。",
  ],
  owner: ["Sandbox", "拥有此会话的 Sandbox，负责后端及会话生命周期。"],
  mounts: [
    "Mapping[str, Volume]",
    "逻辑根路径到卷实例的只读映射，包括默认的 /workspace。直接访问卷会跳过会话路径限制。",
  ],
  commands: [
    "dict[str, Callable]",
    "当前可由脚本调用的命令处理器，按命令名称索引。",
  ],
  services: [
    "Mapping[str, Callable]",
    "当前宿主服务及其处理函数。模型看不到此对象。",
  ],
  runtimes: "可执行的语言标识，顺序与工具注册顺序一致。",
  sandboxId: ["str", snapshot.sandboxId],
  instanceId: ["str | None", snapshot.instanceId],
  inspect: [
    "dict",
    "返回此刻的挂载名、实例 ID 和执行状态快照，不包含源码、环境变量或文件内容。",
  ],
  ...group("inspect.return", snapshot),
  start: "显式打开或复用当前执行句柄。通常由首次脚本调用自动完成。",
  "start.signal": signal,
  listDir: [
    "list[str]",
    "列举可见的直接子项。目录条目以斜线结尾，拒绝读取的路径不会列出。",
  ],
  "listDir.path": [
    "str",
    "逻辑目录路径。传 / 列出顶层挂载，传 /workspace 列出工作区内容。",
  ],
  download: ["bytes", "读取文件的原始字节。二进制文件使用此方法。"],
  "download.path": filePath,
  "download.maxBytes": fileLimit,
  readFile: ["str", "读取文件并按 UTF-8 解码。需要原始数据时使用 download。"],
  "readFile.path": filePath,
  upload: ["str", "写入字节，返回卷产生的新版本标识。覆盖前先检查文件版本。"],
  "upload.path": filePath,
  "upload.data": ["bytes", "要保存的二进制内容，最大 32 MiB。"],
  "upload.exclusive": exclusive,
  writeFile: ["str", "把文本编码为 UTF-8 并写入，返回文件的新版本标识。"],
  "writeFile.path": filePath,
  "writeFile.text": ["str", "要保存的完整文本。已有内容会被替换。"],
  "writeFile.opts":
    "透传给 upload 的写入选项。可传 { exclusive: true } 仅允许新建。",
  "writeFile.opts.exclusive": exclusive,
  "writeFile.**kwargs": [
    "bool",
    "传给 upload 的关键字选项。exclusive 默认为 False，设为 True 可防止意外覆盖。",
  ],
  mkdir: [
    "None",
    "在已挂载的卷内创建目录。父目录须已存在，且卷必须允许 mkdir。",
  ],
  "mkdir.path": filePath,
  remove: ["None", "删除单个文件或空目录，不做递归删除。"],
  "remove.path": filePath,
  "remove.directory": ["bool", "默认按文件删除。删除空目录时必须设为真。"],
  rename: ["None", "在同一个卷内移动或重命名，跨卷操作会被拒绝。"],
  "rename.path": filePath,
  "rename.target": ["str", "目标的逻辑绝对路径，必须与源路径属于同一挂载。"],
  "rename.to": "目标的逻辑绝对路径，必须与源路径属于同一挂载。",
  call: [
    "Any",
    "直接调用宿主注册的服务，可等待异步结果。不会为此启动计算实例。",
  ],
  "call.K": "从当前服务表中选出的键。它决定后续参数与返回值的类型。",
  "call.name": ["str", "服务注册名，必须在会话服务表中存在。"],
  "call.input": [
    "Any",
    "传给服务的业务参数。处理器的第一个参数由 SDK 注入会话作用域。",
  ],
  vfs: [
    "VirtualFileSystem",
    "与会话共享文件和权限的固定视图，不能再挂载新卷。会话关闭后停止服务。",
  ],
  snapshot: ["bytes", "等待前面的脚本完成，再把可见的工作区保存为 ZIP 字节。"],
  restore: ["None", "在脚本队列中验证并恢复 ZIP。默认要求可见工作区为空。"],
  "restore.data": "内存 ZIP 字节，只包含工作区根目录下的相对路径。",
  "restore.opts": "恢复选项，默认不允许替换现有工作区。",
  "restore.opts.replace":
    "允许用快照替换当前可见文件。快照中缺失的可见文件会被删除。",
  "restore.replace":
    "显式开启后替换可见工作区，删除快照中没有的可见文件。默认关闭。",
  runFile: [
    "SandboxResult",
    "按逻辑路径执行已挂载的文件。后缀选择运行时，未启用的语言会被拒绝。",
  ],
  ...group("runFile", {
    ...runOptions,
    path: filePath,
    opts: scriptParams.opts,
  }),
  archive: ["bytes", "将可见的工作区内容打包为内存 ZIP，不包括其他挂载。"],
  run: "按已启用的语言名称执行代码，返回输出、退出码和调用编号。超时通常返回 124，取消会中断等待。",
  ...group("run", {
    ...scriptParams,
    ...runOptions,
    kind: "内置入口 bash、python、ts 或 js。未启用的名称在入队前报错。",
  }),
  ...script(
    "bash",
    "在独立的 Bash 进程里执行，返回执行结果。环境修改只在本次进程树中生效。",
  ),
  ...script(
    "python",
    "在独立的 Python 3 解释器中执行。变量不会跨调用保留，工作区文件可以保留。",
  ),
  ...script(
    "ts",
    "以 Node.js ES 模块运行 TypeScript，执行前擦除类型，支持顶层 await。不会检查类型或读取 tsconfig。Python SDK 需显式启用 ts。",
  ),
  ...script(
    "js",
    "按 Node.js ES 模块执行，支持顶层 await。需要预先启用 js 并在执行端安装 Node。",
  ),
  cancel: [
    "bool",
    "请求取消指定任务。返回真表示找到待处理调用，仍应等待原任务完成清理。",
  ],
  "cancel.callId": ["str", "提交脚本时指定或由 SDK 生成的调用编号。"],
  "cancel.id": "待取消的调用编号，与运行选项的 callId 相同。",
  close: closeSession,
  "[Symbol.asyncDispose]": "离开 await using 作用域时关闭会话并等待资源释放。",
};

const policy = {
  denyRead:
    "禁止读取的逻辑路径及其子树，同时禁止写入。按路径段匹配，默认空列表。",
  denyWrite:
    "额外禁止修改的逻辑路径及其子树，仍可读取未被读规则拒绝的内容。默认空列表。",
  network:
    "默认 deny 禁止网络。allow 表示允许，allowlist 仅允许列出的域名。内置后端只接受 deny。",
  allowedDomains:
    "仅 allowlist 模式可填，且必须非空。权限合并时按完整域名求交，空交集回退为 deny。",
};
const profile = [
  "str | None",
  "权限模板名。省略时选择配置的默认模板，未知名称会报错。",
];
const requirements = [
  "str | Path | None",
  "单独的管理员策略文件路径。加载后作为各模板的权限上限。",
];
const configFile = {
  options: "可指定独立的管理员策略，省略时只采用配置文件本身的限制。",
  "options.requirements": requirements,
  requirements,
};
const cmd = {
  name: "脚本使用的可执行名称。小写字母开头，后续允许小写字母、数字、短横线和下划线，最长 64 字符，不能使用保留名。",
  handler:
    "宿主回调。接收作用域和参数列表，可同步或异步返回字符串或 CommandResult。仅返回字符串时作为成功的标准输出。",
  "handler.scope": "调用方的受信上下文，包含单次执行合并后的环境变量。",
  "handler.args":
    "脚本传入的参数，不含命令名。最多 256 项，单项长度上限 8192。宿主需要校验内容和访问权限。",
  "handler.return":
    "字符串会被转换为成功结果。需要报告错误时返回带退出码的 CommandResult。",
};
const result = {
  stdout: "标准输出文本。命令回调可直接返回字符串，脚本结果保留原始换行。",
  stderr: "标准错误文本。命令回调未提供时使用空字符串。非空也可能正常退出。",
  exitCode:
    "退出状态。0 表示成功，非零值要检查标准错误。命令回调省略时按 0 处理。",
  timedOut:
    "是否因超时结束，默认假。内置运行时以 124 表示超时，脚本应避免自行使用该退出码。",
  callId: "在该会话内唯一的调用 ID，可与 inspect 中的状态和执行事件对应。",
};
const common = {
  Sandbox: sandbox,
  SandboxSession: session,
  SandboxOptions: createOptions,
  SpawnOptions: spawnOptions,
  Shared: shared,
  RunOptions: runOptions,
  SandboxIdentity: {
    key: "非空白 Unicode 字符串，按原样参与散列。使用稳定值可复用存储命名空间，Python 省略时生成随机键。",
    version:
      "正整数，默认 1，最大 2⁵³ − 1。递增会换用新的存储前缀与空闲实例池，不会迁移旧数据。",
  },
  SandboxStorage: {
    ...ctor(
      "SandboxStorage",
      {
        identity: "宿主身份对象或稳定字符串。字符串按版本 1 处理。",
        sessionId: "用于派生会话存储键的非空编号。",
        executionId: "用于区分快照的非空执行编号。",
      },
      "根据身份与两级编号派生可移植的存储路径。不会创建实际目录。",
    ),
    identity: "规范化后的隔离键和版本。",
    sessionId: "用于派生会话路径的原始逻辑编号。",
    executionId: "用于派生快照路径的原始执行编号。",
    root: [
      "str",
      "隔离根键。sandboxes/ 后接身份键与版本组成的 JSON 数组的 SHA-256 摘要。",
    ],
    shared: ["str", "根键下的 shared 前缀，适合显式共享给同一身份的多个会话。"],
    session: [
      "str",
      "根键下的 sessions/ 与逻辑会话编号摘要。相同身份与逻辑编号会得到相同的前缀。",
    ],
    workspace: ["str", "会话键下的 workspace 前缀。需由应用将它映射到持久卷。"],
    snapshots: [
      "str",
      "会话键下的 snapshots/ 与执行编号摘要，可按轮次保存独立快照。",
    ],
  },
  SessionScope: {
    identity: "包含版本的已解析身份，决定存储与云实例的隔离范围。",
    sessionId: "逻辑会话分组编号。两个独立句柄可以共享此值。",
    executionId: "当前轮次编号，命令回调可据此关联任务与快照。",
    permissions:
      "管理员、Sandbox 和会话限制合并后的实际策略。授权还受卷能力限制。",
    sandboxId: "当前活动句柄的唯一编号，用于关联观测事件和查询状态。",
    env: "只读变量表。宿主服务读取会话默认值，命令回调会看到本次脚本的覆盖值。",
    storage: [
      "SandboxStorage",
      "按当前身份和编号派生的根键、共享键、会话、工作区和快照路径。",
    ],
  },
  BashRuntime: {
    kind: "固定为 bash，选择不加载 profile 和 rc 文件的 Bash 进程。",
  },
  PythonRuntime: { kind: "固定为 python，使用隔离模式启动 Python 3 解释器。" },
  NodeRuntime: {
    ...ctor(
      "NodeRuntime",
      {
        kind: "可选 ts 或 js。ts 支持可擦除的 TypeScript 类型，js 使用纯 JavaScript 解析。",
      },
      "选择 Node.js 的 ES 模块解析模式。",
    ),
    kind: "用 ts 启用原生类型擦除，用 js 执行普通 JavaScript。为兼容已有的显式配置，单独构造 NodeRuntime() 默认取 js。",
  },
  RuntimeKind: {
    bash: "非交互式 Bash 脚本，内联执行使用协议 1，文件执行使用协议 4。",
    python:
      "隔离模式下的 Python 3 脚本，内联执行使用协议 1，文件执行使用协议 4。",
    ts: "Node.js 原生 TypeScript 模块，内联执行使用协议 3，文件执行使用协议 4。Node SDK 默认启用。",
    js: "Node.js JavaScript，内联执行使用协议 2，文件执行使用协议 4，需要显式启用。",
    value: "可用于 run 的入口标识。它们来自内置运行时对象的 kind 字段。",
  },
  id: {
    value: "无需参数的 ID 生成函数。每次调用独立生成随机值。",
    return: "去掉连字符的随机 UUID，包含 32 个十六进制字符。",
  },
  valid: {
    s: "待校验的标识字符串。空白值和未配对的 UTF-16 代理项会被拒绝。",
    return: "返回原字符串，保留大小写、前后空格及原始 Unicode 表示。",
  },
  SandboxConfig: {
    ...ctor(
      "SandboxConfig",
      {
        data: [
          "dict",
          "解析后的根配置，接受 backend、runtimes、env、permissions 和 default_permissions。",
        ],
        requirements: [
          "dict | None",
          "已经解析的管理员权限字典。与各模板求交，省略时不额外收紧。",
        ],
      },
      "校验受信配置、解析模板继承并计算权限上限。",
    ),
    backend: ["dict", "保存后端原始配置表。创建 Sandbox 时据此选择后端。"],
    ...group("constructor.data", {
      backend:
        "后端配置表。type 选择后端，具体参数放在同名子表中。默认 local，按宿主平台选择。",
      env: "宿主提供的基础变量。create、spawn 和单次执行可以按名称覆盖。",
      runtimes:
        "配置中只能写入口名。默认值在 Python 包是 bash、python，在 Node 包是 bash、ts。",
      permissions:
        "按名称定义权限模板。extends 可指向父模板，不允许循环继承，最终权限受管理员策略限制。",
      defaultPermissions:
        "省略 profile 时选用的模板名。若未指定则采用默认策略并叠加管理员限制。",
      default_permissions:
        "省略 profile 时选用的模板名。若未指定则采用默认策略并叠加管理员限制。",
    }),
    permissions: ["SandboxPermissions", "返回应用管理员上限后的权限对象。"],
    "permissions.profile": profile,
    fromFiles: [
      "SandboxConfig",
      "按顺序合并受信 TOML 文件。只有首层可指定 backend 和 runtimes。",
    ],
    ...group("fromFiles", {
      ...configFile,
      paths: [
        "Iterable[str | Path]",
        "从基础层到覆盖层排列的文件路径，至少一项。后续表按键合并，数组整体替换。",
      ],
    }),
    fromFile: [
      "SandboxConfig",
      "从单个 TOML 文件创建配置，可同时指定独立的管理员上限。",
    ],
    ...group("fromFile", {
      ...configFile,
      path: ["str | Path", "配置文件路径。相对路径以进程当前目录为起点。"],
    }),
    create: ["Sandbox", "用选定的后端和权限模板创建 Sandbox。未启动计算实例。"],
    "create.T": serviceType,
    "create.options": "宿主可传入共享选项和 profile。后端与权限由配置决定。",
    ...group("create.options", createOptions),
    "create.options.profile": profile,
    "create.profile": profile,
    "create.env": env,
    "create.**kwargs": [
      "Any",
      "转发其他宿主配置，包括 identity、runtimes、mounts、commands、services、observer、logger 和 plugins。",
    ],
  },
  Policy: policy,
  SandboxPermissions: {
    ...policy,
    ...ctor(
      "SandboxPermissions",
      { options: "部分策略配置。缺省为禁止网络且无额外文件拒绝规则。" },
      "校验路径、网络模式和域名组合，生成只读策略。",
    ),
    intersect: [
      "SandboxPermissions",
      "合并拒绝路径，网络取更严格的模式。两份白名单没有交集时禁止网络。",
    ],
    "intersect.other": [
      "SandboxPermissions | None",
      "需要叠加的限制。传 None 保留当前策略。",
    ],
    "intersect.policy":
      "追加限制。省略时返回当前策略，显式传空对象会采用默认的 deny 网络模式。",
    denies: [
      "bool",
      "判断指定路径是否被策略拒绝。返回假时仍需核对挂载和卷能力。",
    ],
    "denies.path": ["str", "要检查的逻辑绝对路径。拒绝父目录也会拒绝其后代。"],
    "denies.write": [
      "bool",
      "默认按读操作检查。设为真时同时检查读拒绝和写拒绝规则。",
    ],
    ...group("parse.data", {
      filesystem: "文件系统限制表，省略时不添加拒绝路径。",
      "filesystem.denyRead": policy.denyRead,
      "filesystem.denyWrite": policy.denyWrite,
      network: "网络策略表，缺失时使用 deny。",
      "network.mode": policy.network,
      "network.allowedDomains": policy.allowedDomains,
    }),
    parse: [
      "SandboxPermissions",
      "从单个权限表解析策略。出现未知键时拒绝加载。",
    ],
    "parse.data": [
      "dict",
      "只含 filesystem 与 network 子表的权限配置，可以省略任一子表。",
    ],
  },
  Command: {
    ...cmd,
    ...ctor("Command", cmd, "将一个受信宿主回调注册为脚本可调用的命令。"),
  },
  CommandResult: result,
  SandboxResult: result,
  Services: {
    "handler.scope": "SDK 注入的会话作用域，含默认的会话环境。",
    "handler.input": "由调用者传给 call 的业务数据。宿主负责校验。",
    "handler.return":
      "可返回普通值或可等待的结果。call 会等待并保留具体服务的返回类型。",
    value:
      "以服务名为键的映射。函数接收当前会话作用域与业务输入，返回值可同步或异步。",
  },
  Observer: {
    record: "同步消费一次生命周期通知。慢操作宜交给外部队列。",
    "record.event": "只包含生命周期元数据的事件对象，字段随 op 变化。",
  },
  Logger: {
    info: "记录一次事件。日志写入失败不会中断调用。",
    "info.message":
      "已序列化的 JSON 事件，内容与 Observer.record 接收的元数据一致。",
  },
  Table: {
    value:
      "受信的 TOML 表或其子表。解析阶段会拒绝未知字段，后端配置还需通过对应构造器校验。",
  },
};

const mount = {
  target:
    "唯一的顶层绝对路径，例如 /input。目录名以小写字母开头，不能覆盖保留的系统目录。",
  source:
    "提供内容与操作能力的卷实例。复用同一个对象可能让多个会话看到同一批数据。",
};
const caps = {
  read: "读取已有文件的内容。默认开启。",
  listDir: "列举目录的直接子项。默认开启，关闭后也会影响同步快照的生成。",
  write: "覆盖已有文件，提交时需提供旧版本。默认关闭。",
  create: "新建文件。与覆盖已有文件的权限分开，默认关闭。",
  delete: "删除已有文件。移除目录需要单独的 rmdir 权限，默认关闭。",
  rename: "在同一个卷内更改路径。不能跨挂载移动，默认关闭。",
  mkdir: "在已有目录下创建子目录，默认关闭。",
  rmdir: "移除空目录，默认关闭。",
};
const capabilities = [
  "VolumeCapabilities",
  "卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。",
];
const relative = [
  "str",
  "卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。",
];
const version = [
  "str | None",
  "已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。",
];
const volume = {
  capabilities,
  listDir: [
    "list[str]",
    "返回直接子项名称。目录名以 / 结尾，子项名称不携带父目录路径。",
  ],
  "listDir.path": ["str", "卷内目录，空字符串表示卷根目录。"],
  read: ["bytes", "读取文件的完整字节内容。实现应在读取时限制大小。"],
  "read.path": relative,
  "read.options": "传入 maxBytes 控制可读的字节上限。",
  "read.maxBytes": fileLimit,
  stat: "查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。",
  "stat.path": relative,
  readRange:
    "读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。",
  "readRange.path": relative,
  "readRange.offset": "从 0 开始的字节偏移，按字节定位。",
  "readRange.length": "最多返回的字节数，接近文件末尾时结果可能更短。",
  commit: ["str", "校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。"],
  "commit.path": relative,
  "commit.content": ["bytes", "文件的完整新内容。这次写入会替换旧内容。"],
  "commit.opts": "必须显式给出 version，区分创建和覆盖。",
  "commit.version": version,
  unlink: ["None", "删除单个文件。只读卷拒绝该操作。"],
  "unlink.path": relative,
  mkdir: ["None", "新建子目录，内置可写卷要求父目录已经存在。"],
  "mkdir.path": relative,
  rmdir: ["None", "移除空目录，有剩余条目时失败。"],
  "rmdir.path": relative,
  rename: [
    "None",
    "在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。",
  ],
  "rename.source": ["str", "已有条目的卷内相对路径。"],
  "rename.target": ["str", "目标的卷内相对路径，不能与已有条目冲突。"],
};
const opts = "可通过 capabilities 指定允许的卷操作。省略时只允许读与列目录。";
const maximum =
  "32 MiB（33,554,432 字节）。用于内置文件读取、上传和同步快照等容量检查。";
const validate = {
  p: "要检查的相对 POSIX 路径。拒绝绝对路径、空路径段、点段、反斜线和控制字符。",
  return: "合法路径按原样返回。校验失败时抛出异常。",
};
const digest = {
  data: "参与散列的原始字节。处理文本时先选择一致的字符编码。",
  return: "SHA-256 小写十六进制摘要，共 64 个字符。相同内容得到相同版本。",
};
const workspacePath =
  "工作目录下的相对路径。拒绝绝对路径和解析后越过工作目录的路径。";
Object.assign(common, {
  Mount: {
    ...mount,
    ...ctor("Mount", mount, "把卷暴露到一个逻辑根路径。"),
    writable: [
      "bool",
      "当源卷至少开放一种修改操作时为真。仍需核对具体操作和路径权限。",
    ],
  },
  VirtualFileSystem: {
    ...session,
    ...ctor(
      "VirtualFileSystem",
      {
        mounts: shared.mounts,
        permissions:
          "路径限制，传入会话时只合并文件拒绝规则。网络由沙箱策略控制。",
      },
      "创建独立的宿主文件视图。独立使用时可用 mount 添加卷，工作区需自行挂载。",
    ),
    mount: "添加顶层挂载。与现有路径重名时失败，会话内的视图不可再添加挂载。",
    "mount.target": "单层逻辑绝对路径，例如 /input。",
    "mount.source": "应用授权的卷对象。多个视图可引用同一对象。",
    snapshot:
      "立即导出已挂载的 /workspace 中的可见文件和目录。需要等待脚本时使用会话的 snapshot。",
    restore:
      "立即验证并恢复 ZIP 到已挂载的 /workspace。需要排队时使用会话的 restore。",
  },
  OpenDALVolume: {
    ...volume,
    ...ctor(
      "OpenDALVolume",
      {
        scheme: "OpenDAL 服务名，例如 memory 或 s3。必须来自受信配置。",
        options:
          "传给宿主 Operator 的服务配置。键使用 snake_case，存储凭证不会随卷传给脚本。",
        opts,
        capabilities,
      },
      "通过可选的 OpenDAL 依赖打开一个存储服务。初始化时检查是否支持请求的能力。",
    ),
    stat: "查询文件字节长度和服务返回的 ETag。缺少 ETag 的文件无法条件覆盖。",
    readRange: "按偏移和可用长度向服务请求字节范围，超出文件尾返回空字节。",
    commit:
      "创建时要求目标不存在，覆盖时以 ETag 检查版本。不支持所需条件时拒绝写入。",
    mkdir: "请求服务创建目录或目录标记，需要显式授予 mkdir。",
  },
  Volume: volume,
  VolumeCapabilities: {
    ...caps,
    ...ctor(
      "VolumeCapabilities",
      {
        options:
          "按操作名称传入布尔值，只覆盖提供的项。未知名称和非布尔值会被拒绝。",
      },
      "在默认只读能力上逐项启用或关闭操作。",
    ),
    writable: [
      "bool",
      "六种修改权限中任意一种为真就返回真。不能据此推断某个具体操作已获准。",
    ],
    readOnly: ["VolumeCapabilities", "生成只允许读取与列目录的能力对象。"],
    readWrite: ["VolumeCapabilities", "生成八项操作全部开启的能力对象。"],
  },
  Capability: {
    ...caps,
    value: "一个卷操作的字面量名称。可用在 VolumeCapabilities 的构造选项中。",
  },
  FileStat: {
    isDir: "目录标志。普通文件为假，TypeScript 可省略。",
    size: "文件的字节数。未知时留空，0 表示空文件。",
    version:
      "当前内容版本。允许覆盖的文件需要稳定的非空版本，后续提交用它检测并发修改。",
  },
  Options: { capabilities },
  ReadOptions: {
    maxBytes: "本次读取允许返回的最大字节数。超过该值时应使调用失败。",
  },
  CommitOptions: { version },
  MemoryVolume: {
    ...volume,
    ...ctor(
      "MemoryVolume",
      {
        files:
          "卷内相对路径到文本或字节内容的映射。默认空，文本按 UTF-8 编码并自动建立父目录。",
        capabilities,
        opts,
      },
      "建立内存文件树。释放最后一个引用后数据不会持久保存。",
    ),
  },
  DirectoryVolume: {
    ...volume,
    root: [
      "Path",
      "解析后的宿主根目录。调用方需保证执行期间该目录内的条目不会被外部进程替换。",
    ],
    ...ctor(
      "DirectoryVolume",
      {
        root: "已存在的私有宿主目录。不能使用文件系统根目录，卷内路径不能经过符号链接。",
        opts,
        capabilities,
      },
      "将一个宿主目录映射成卷。默认只读。",
    ),
  },
  HttpVolume: {
    ...volume,
    ...ctor(
      "HttpVolume",
      {
        files:
          "卷内文件名到受信 HTTP(S) URL 的固定映射。目录从文件名推导，读取时由宿主下载。",
        headers: "宿主下载请求附带的头字段。只应发送给受信端点。",
        options: "外部下载选项，默认不额外添加请求头。",
        "options.headers":
          "由宿主发送的 HTTP 头。不要对多个不同信任域共用敏感头。",
      },
      "建立只读 URL 映射。内置下载器不跟随重定向。",
    ),
  },
  limit: { value: maximum },
  "volumes.LIMIT": { value: ["int", maximum] },
  check: validate,
  "volumes.check": { path: validate.p, return: validate.return },
  digest,
  "volumes.digest": digest,
  Workspace: {
    root: "受信宿主的工作目录。调用读写方法时会将相对路径解析到该目录内。",
    readText: "同步读取 UTF-8 文件并返回文本。",
    "readText.relativePath": workspacePath,
    writeText:
      "自动创建缺失的父目录，按 UTF-8 写入文本，返回解析后的文件路径。",
    "writeText.relativePath": workspacePath,
    "writeText.text": "写入文件的完整文本。已有文件内容会被替换。",
  },
  temporary_workspace: {
    return: "使用 with 获取临时工作区。退出上下文时连同其中的文件一起清理。",
  },
});

const volumeMode = [
  'Literal["sync", "fuse"]',
  "sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。",
];
const python = [
  "str",
  "macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。",
];
const image = [
  "str",
  "预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。",
];
const backendSpec = {
  name: ["str", "区分后端的名称，记录到每个生命周期事件的 backend 字段。"],
  volumeMode,
  supportsCommands: [
    "bool",
    "是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。",
  ],
  supportsNetwork: [
    "bool",
    "是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。",
  ],
  open: [
    "执行句柄",
    "为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。",
  ],
  "open.scope": [
    "SessionScope",
    "该句柄绑定的身份、会话、存储键、权限和默认环境。",
  ],
  "open.signal": "打开期间的取消信号。实现方应清理尚未交付的资源。",
  close: [
    "None",
    "释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。",
  ],
};
const local = {
  ...backendSpec,
  python,
  image,
  ...ctor(
    "Local",
    {
      volumeMode,
      python,
      opts: "本地后端的卷模式和 macOS 来宾的 Python 路径。基类默认使用 sync。",
    },
    "初始化平台后端共用的解释器和卷模式。",
  ),
};
const localOpt = { python, volumeMode };
const localFactory = {
  "**kwargs": [
    "str",
    "转交给当前平台的构造器。macOS 和 Linux 可传 volume_mode、python，Windows 需提供 image，可传 python。",
  ],
  options:
    "本机运行器设置。Windows 必须提供 image，macOS 和 Linux 分别默认使用 sync、fuse。",
  ...group("options", { image, ...localOpt }),
  return: [
    "SandboxBackend",
    "按当前平台选择 macOS、Linux 或 Windows 上的 Docker 后端。未支持的平台会报错。",
  ],
};
const host = [
  "str",
  "预先配置的 SSH 目标，例如 user@host。应用负责虚拟机的创建与回收。",
];
const sshOptions = {
  identityFile: [
    "str | Path | None",
    "SSH 私钥文件路径。省略时使用客户端默认的身份配置。",
  ],
  port: [
    "int | None",
    "SSH 端口，1 到 65535 之间的整数。省略时由 SSH 客户端决定。",
  ],
  ssh: ["str", "SSH 客户端可执行文件名或路径，默认 ssh。"],
  volumeMode,
};
const template = [
  "str",
  "非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。",
];
const cli = ["str", "AgentENV 可执行文件名或路径。默认从 PATH 查找 aenv。"];
const cloud = {
  template,
  apiKey: [
    "str",
    "控制面鉴权使用的非空密钥。由宿主保管，不放入脚本环境。TOML 配置改用 api_key_file 指定密钥文件的绝对路径。",
  ],
  volumeMode,
  idleSeconds: [
    "int",
    "关闭会话后允许复用空闲实例的秒数。取 0 到 600 的整数，默认 0 立即回收。复用按身份与版本隔离。",
  ],
  maxInstances: [
    "int",
    "本后端同时占用的实例数上限，取 1 到 128 的整数，默认 4。全部在用时新申请会失败。",
  ],
  provider: [
    "Callable[..., Awaitable[CloudVM]] | None",
    "自定义的异步实例工厂。默认使用云 SDK。工厂收到的配置含凭证，只能交给受信代码。",
  ],
  "provider.opts": "创建时的云配置，包括模板、鉴权、超时和网络限制。",
  "provider.return":
    "已就绪并实现 CloudVM 操作的实例，后续由后端管理生命周期。",
};
const cube = {
  ...cloud,
  endpoint: [
    "str",
    "必填的控制面 HTTP(S) 地址，用于申请和管理实例。不能包含用户名、密码、查询串或片段。",
  ],
  sandboxUrl: [
    "str",
    "必填的来宾服务地址，必须通过地址校验。Python 签名允许传 None，但初始化时会拒绝缺失值。",
  ],
  "**kwargs": [
    "Any",
    "转交给 E2BSandboxBackend。必须提供 api_key，实例上限、空闲复用和工厂沿用父类设置。",
  ],
};
const open = "异步工厂。收到上下文和取消信号后返回实现 Execution 的句柄。";
Object.assign(common, {
  Tree: {
    value:
      "键是卷内相对 POSIX 路径。值为 Base64 字符串时表示文件，null 表示目录，空字符串表示零字节文件。",
  },
  Frame: {
    protocol:
      "协议版本与 kind 必须配对。1 用于 Bash 和 Python，2 用于 JavaScript，3 用于 TypeScript，4 用于按路径运行文件。",
    kind: "文件模式由后缀选择 bash、python、js 或 ts。内联脚本使用协议 1 至 3。",
    env: "合并后的显式环境映射。省略时不额外注入变量。",
    code: "内联脚本的源码。协议 4 要求传空字符串。",
    entry: "仅协议 4 要求此字段。必须是本次挂载中可读的脚本逻辑绝对路径。",
    timeout: "本次执行的超时秒数。运行器应在超时后结束本次任务。",
    maxOutput: "标准输出和标准错误合计允许返回的字节上限。",
    commands: "脚本可使用的宿主命令名列表。具体处理函数留在宿主。",
    trees: "以不带开头斜线的挂载名为键，值为该卷过滤后的完整暂存树。",
    live: "按需访问的服务卷名列表，不带开头斜线。通过 Dispatch 请求宿主读取。",
    writable: "本次允许回写的暂存卷名列表。每项修改仍须通过权限与版本校验。",
    denyWrite: "禁止修改的逻辑路径及其子树。包括读拒绝和显式写拒绝两部分。",
  },
  Reply: {
    ...result,
    trees:
      "成功执行后按挂载名返回发生变化的完整文件树。缺项表示不更新该卷，空树可能删除其中的原有文件。",
  },
  Dispatch: {
    ...group("frame", {
      op: "选择宿主命令回调或在线卷操作，其他值会被拒绝。",
      name: "command 请求必须指定已注册的命令名称。",
      args: "command 请求的字符串参数数组，最多 256 项，每项最多 8192 个字符。",
      path: "volume 请求要访问的逻辑绝对路径，挂载必须支持实时访问。",
      method:
        "volume 请求的具体操作，例如 list、stat 或 read。每个操作单独校验权限。",
      offset: "分段读取或写入的起始字节偏移，从 0 开始。",
      length: "分段读取希望获得的最大字节数。",
      size: "truncate 操作指定的目标文件字节数。",
      to: "rename 操作的目标逻辑路径。必须在同一挂载内。",
      data: "write 操作要写入的 Base64 字节内容。",
    }),
    frame:
      "来自运行器的回调请求。op 为 command 时传 name、args，为 volume 时传 method、path 及读写参数。",
    return:
      "异步返回命令结果或卷操作结果。未知操作、未授权命令或不可用的卷会使调用失败。",
  },
  Execution: {
    instanceId: snapshot.instanceId,
    run: "执行一次脚本。必须在相关进程和回调完成清理后才结束，成功时返回 Reply。",
    "run.frame": "本次语言、代码、资源预算和文件快照。",
    "run.dispatch": "把需要宿主处理的命令和在线卷请求送回当前会话。",
    "run.signal": "超时或用户取消时触发。实现方应停止本次工作并回收子进程。",
    close: "释放此会话独占的句柄。云后端可能按配置把健康实例转为空闲状态。",
  },
  SandboxBackend: backendSpec,
  LocalOptions: localOpt,
  Local: local,
  "backends._Local": local,
  localBackend: localFactory,
  local_backend: localFactory,
  "backends.backend_from_config": {
    cfg: [
      "dict",
      "包含后端类型和该类型允许的构造参数的配置表。传入前应完成配置合并。",
    ],
    return: [
      "SandboxBackend",
      "校验后创建对应后端。未知类型和不匹配的参数会报错。",
    ],
  },
  MacOSSandboxBackend: {
    ...local,
    ...ctor(
      "MacOSSandboxBackend",
      { ...localOpt, opts: "默认以 sync 暂存文件。只读服务卷可以配置 fuse。" },
      "使用 macOS 的本地隔离环境。",
    ),
  },
  LinuxSandboxBackend: {
    ...local,
    ...ctor(
      "LinuxSandboxBackend",
      {
        volumeMode,
        "**kwargs": [
          "str",
          "转发基类的 python 参数。Linux 沙箱执行时由隔离环境解析 python3。",
        ],
        opts: "默认以 fuse 访问符合条件的服务卷。可改为 sync 或指定运行器解释器。",
      },
      "用 Bubblewrap 建立本地 Linux 隔离环境。",
    ),
  },
  DockerSandboxBackend: {
    ...backendSpec,
    python,
    image,
    ...ctor(
      "DockerSandboxBackend",
      {
        image,
        python,
        opts: "保留 python 选项以兼容已有配置。解释器由容器镜像提供。卷使用 sync，宿主命令回调不可用。",
      },
      "用本机已有镜像离线运行。",
    ),
  },
  MicroVMBackend: {
    ...backendSpec,
    host,
    ...ctor(
      "MicroVMBackend",
      {
        host,
        ...sshOptions,
        opts: "SSH 身份、端口、可执行文件和卷模式。省略时使用 SSH 默认配置与 sync。",
        ...group("opts", sshOptions),
      },
      "通过 SSH 连接已经运行的 Linux 虚拟机。",
    ),
  },
  AgentEnvBackend: {
    ...backendSpec,
    cli,
    template,
    ...ctor(
      "AgentEnvBackend",
      { template, cli },
      "通过 CLI 创建临时环境，使用同步卷传输，会话释放时删除环境。",
    ),
  },
  CustomBackend: {
    ...backendSpec,
    ...ctor(
      "CustomBackend",
      {
        ...backendSpec,
        opener: [
          "Callable[[SessionScope], Awaitable[执行句柄]]",
          "异步接收作用域，返回带 instance_id、run 和 close 的会话句柄。",
        ],
        open,
      },
      "将已有执行工厂适配成后端。默认允许命令回调并拒绝联网。",
    ),
  },
  CloudOptions: cloud,
  CubeOptions: cube,
  E2BSandboxBackend: {
    ...backendSpec,
    ...ctor(
      "E2BSandboxBackend",
      { ...cloud, options: "实例模板、凭证与池设置。卷模式默认为 sync。" },
      "为每个活动会话独占租用一台云实例。",
    ),
  },
  CubeSandboxBackend: {
    ...backendSpec,
    ...ctor(
      "CubeSandboxBackend",
      {
        ...cube,
        options: "在 CloudOptions 上补充控制面和来宾地址，卷模式默认为 fuse。",
      },
      "通过兼容 E2B 的控制面申请实例。",
    ),
  },
  CloudVM: {
    sandboxId: "云平台返回的实例编号，通常用作 Execution 的 instanceId。",
    setTimeout: "续设云实例的存活时间。完成后无需使用返回值。",
    "setTimeout.ms": "新的存活时间，单位为毫秒。与脚本超时的秒数区分。",
    kill: "销毁整台云实例，完成表示已向云平台执行回收。",
    commands: "云平台的远程命令接口。一次 run 对应一个运行器进程。",
    "commands.run":
      "异步在来宾中启动运行器，返回可写入、等待与终止的进程句柄。",
    "commands.run.cmd": "启动运行器的命令行。脚本代码随后通过标准输入传递。",
    "commands.run.opts":
      "交互式运行命令需要的后台执行、流处理、用户和超时选项。",
    ...group("commands.run.opts", {
      background: "固定为 true，启动后立即获得进程句柄。",
      stdin: "固定为 true，允许后续发送执行帧和回调结果。",
      retainOutput: "固定为 false，输出由回调消费。",
      user: "运行该命令的来宾用户，内置实现传 root。",
      timeoutMs: "命令超时毫秒数。内置实现给脚本预算再留 10 秒用于通信与清理。",
      onStdout:
        "接收输出片段并按换行符组装 JSON 消息。回调可能需要异步响应宿主请求。",
      "onStdout.s":
        "本次标准输出片段。一个片段可能有多条消息，也可能只有半条。",
      "onStdout.return": "处理完片段后完成，返回值不参与协议。",
    }),
    "commands.run.return": "本次远程命令的句柄。其生命周期短于云实例本身。",
    ...group("commands.run.return", {
      sendStdin: "把一段协议数据写入运行器的标准输入并等待写入完成。",
      "sendStdin.data": "按行编码的 JSON 数据，包含结尾的换行符。",
      wait: "等待远程命令结束。最终执行结果来自标准输出的协议帧。",
      kill: "请求停止这条命令，布尔值由云平台返回。回收整台实例需调用外层 kill。",
    }),
  },
});

const toolLimits = {
  timeout: "单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。",
  maxOutputBytes:
    "单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。",
};
const tools = {
  ...toolLimits,
  session:
    "已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。",
  options: "可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。",
};
const codeInput = "模型提供的非空白源码字符串，是唯一需要模型填写的参数。";
const toolFields = (json) =>
  Object.fromEntries(
    ["Bash", "Python", "Js", "Ts"].flatMap((kind) => {
      const name = "sandbox" + kind;
      return [
        [
          name,
          "仅启用对应语言时注册。执行" +
            (kind === "Ts"
              ? " TypeScript 模块"
              : kind === "Js"
                ? " Node.js ES 模块"
                : " " + kind + " 脚本") +
            "，返回 SandboxResult 的" +
            (json ? " JSON 文本。" : "字段字典。"),
        ],
        [name + ".code", codeInput],
        [name + ".ctx", "FastMCP 注入的请求上下文，用它取得该进程的私有会话。"],
      ];
    }),
  );
const langTools = {
  ...tools,
  "return.parameters.code": codeInput,
  ...toolFields(true),
  return:
    "按语言返回绑定到会话的 LangChain 工具。模型提交 code，调用结果为含执行状态的 JSON 文本。",
};
const piTools = {
  ...tools,
  "return.parameters.code": codeInput,
  return:
    "按语言返回 Pi 工具。输入只有 code，成功时 content 包含 JSON 文本，details 保存结构化执行结果。",
};
const piAttach = {
  ...tools,
  agent: "要扩展的 Pi Agent。保留已有工具，注册前会检查同名冲突。",
};
const ctx = "当前 DSH 注册作用域，要能访问工具服务。";
const ctxTools =
  "只需要 ToolsService 的 register 方法，每次注册会返回对应的卸载函数。";
Object.assign(common, {
  Runner: {
    value:
      "框架适配器需要的会话子集。未提供 runtimes 时默认注册 Bash 与 TypeScript。启用 python 或 js 时还须实现相应方法。",
    ...session,
  },
  ToolOptions: toolLimits,
  parameters: {
    value: "Pi 工具共用的输入校验模式。只接收 code，不允许模型指定预算或环境。",
    code: codeInput,
  },
  "langchain.sandbox_tools": langTools,
  "langchain.sandboxTools": langTools,
  "langchain.SandboxMiddleware": {
    ...ctor(
      "SandboxMiddleware",
      tools,
      "为当前会话创建一组工具，并在模型请求期间按需补充工作区指引。",
    ),
    tools: [
      "list[BaseTool]",
      "暴露给 Agent 的工具实例，顺序和名称取决于会话启用的语言。",
    ],
    awrapModelCall: [
      "ModelResponse",
      "本轮包含沙盒工具时保留原系统消息并追加工作区说明，返回下游模型调用结果。",
    ],
    "awrapModelCall.request":
      "本次模型请求，包含实际开放的工具及可选系统消息。",
    "awrapModelCall.handler": [
      "Callable[[ModelRequest], Awaitable[ModelResponse]]",
      "接收处理后的请求并异步调用后续中间件或模型。",
    ],
  },
  "langchain.sandboxMiddleware": {
    ...tools,
    return:
      "绑定工具的 LangChain 中间件。按请求追加工作区指引，原系统消息仍保留，会话由调用方关闭。",
  },
  "dsh.create_server": {
    ...toolLimits,
    ...toolFields(false),
    factory:
      "无参同步工厂。创建服务时调用一次以确定工具列表，进入 stdio 生命周期时才打开会话。",
    return:
      "带已注册工具的 FastMCP 服务。进程退出时关闭私有会话和对应的 Sandbox。",
  },
  "dsh.plugin_config": {
    serverName: "服务标识，限 1 到 32 个 ASCII 字母、数字、连字符或下划线。",
    python:
      "启动 stdio 子进程的 Python 可执行路径。解释器环境需已安装 DSH 适配所需依赖。",
    return: "可写入 DSH 插件列表的一条配置，返回时尚未启动进程。",
    "return.id": "插件实例 ID，由 mcp- 加服务标识组成。",
    "return.name": "固定为 @deepseek-ai/dsh-mcp-client，指定 MCP 客户端插件。",
    "return.config": "交给插件的服务启动配置。",
    ...group("return.config", {
      serverName: "MCP 服务标识，取自 server_name。",
      transport: "固定使用 stdio，独立进程通过标准输入输出通信。",
      command: "启动服务的 Python 解释器路径。",
      args: "固定为 -m 和 best_sandbox.dsh 两个参数。",
      failOnStartupError: "固定为 True，服务启动失败时报告插件初始化失败。",
    }),
  },
  "dsh.sandboxTools": {
    ...tools,
    "return.parameters.code": codeInput,
    return:
      "DSH 工具定义数组。每项只接收 code，执行时沿用框架的信号和调用 ID，返回 JSON 文本。",
  },
  "dsh.registerSandboxTools": {
    ...tools,
    ctx,
    "ctx.tools": ctxTools,
    return: "返回统一卸载函数。若其中一次注册失败，会撤销本次已经完成的注册。",
    "return.return": "按注册的逆序卸载本批工具，不关闭调用方的会话。",
  },
  "dsh.sandboxPlugin": {
    ...tools,
    return: "可传给 ctx.plugin 的插件对象。工具随 DSH 插件作用域卸载。",
    "return.name": "固定插件名 best-sandbox。",
    "return.inject": "声明对 tools 服务的依赖。",
    "return.apply": "插件挂载时注册当前会话的工具，清理由 DSH 管理。",
    "return.apply.ctx": ctx,
    "return.apply.ctx.tools": ctxTools,
  },
  "piagent.sandbox_tools": piTools,
  "piagent.sandboxTools": piTools,
  "piagent.attach_sandbox_tools": {
    ...piAttach,
    return: [
      "ContextManager[list[AgentTool]]",
      "用 with 取得本次注册的工具。退出时仅移除这批工具，保留其他注册。",
    ],
  },
  "piagent.attachSandboxTools": {
    ...piAttach,
    return: "返回本次注册对应的卸载函数。Agent 后续新增的其他工具会保留。",
    "return.return": "移除本次注册的对象，保持会话打开。",
  },
  MissingFile: {
    message:
      "异常携带的文件名或路径提示。用 instanceof MissingFile 区分缺失文件与权限等其他错误。",
    name: "继承自 Error 的异常名称，不应仅靠该字符串判断异常类别。",
    stack: "运行环境提供的调用栈，可用于宿主诊断。",
    cause: "可选的原始错误，由构造时传入的错误选项决定。",
  },
});
const events = {
  op: "事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。",
  backend: "发出事件的会话所用后端名称。",
  sandboxId: snapshot.sandboxId,
  instanceId: "instance.open 记录的后端实例号。具体后端可能不提供。",
  kind: "execution.start 中要运行的语言名称。",
  callId: "execution.start 和 execution.end 中用于关联同一次执行的编号。",
  status:
    "execution.end 中的最终状态，可取 succeeded、failed、cancelled 或 timed_out。",
  elapsedMs: "execution.end 中从提交到结束的耗时毫秒数，包含排队时间。",
};
Object.assign(common.Observer, group("record.event", events));
const tsNotes = {
  SandboxIdentity: {
    key: "必填的非空白 Unicode 字符串。拼写会原样参与散列，稳定键可复用存储命名空间。",
  },
  SandboxResult: {
    stderr: "本次执行的标准错误文本。无错误输出时为空字符串。",
    exitCode:
      "执行退出状态。0 表示成功，非零值应结合 stderr 和 timedOut 处理。",
  },
  Reply: {
    stderr: "返回的标准错误文本，没有内容时也应传入空字符串。",
    exitCode: "运行器报告的退出状态，0 代表成功。不能省略该字段。",
  },

  SandboxConfig: {
    backend:
      "按受信配置异步创建对应后端。云后端从 api_key_file 指定的文件读取凭证。",
  },
  SandboxBackend: {
    open: "打开当前会话的执行句柄。实际运行、取消和回收遵循 Execution 接口。",
  },
  Sandbox: {
    spawn:
      "异步打开独立的会话和执行队列。结束时调用会话的 close 或使用 await using。",
  },
  CubeOptions: {
    sandboxUrl:
      "来宾服务地址，必填。使用独立的来宾入口和访问令牌，不能带查询串或片段。",
  },
  HttpVolume: {
    "read.maxBytes":
      "读取此 URL 时允许返回的最大字节数。必须传入，超限时读取失败。",
  },
  ...Object.fromEntries(
    [
      "Local",
      "LinuxSandboxBackend",
      "MacOSSandboxBackend",
      "DockerSandboxBackend",
      "AgentEnvBackend",
      "MicroVMBackend",
      "E2BSandboxBackend",
      "CubeSandboxBackend",
      "CustomBackend",
    ].map((k) => [
      k,
      {
        open:
          k === "CustomBackend"
            ? open
            : "创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。",
      },
    ]),
  ),
};
function canonical(path) {
  return path
    .split(".")
    .map((name) =>
      name === "__init__"
        ? "constructor"
        : name === "listdir"
          ? "listDir"
          : name.replace(/_([a-z])/g, (_, ch) => ch.toUpperCase()),
    )
    .join(".");
}
export function explain(language, symbol, path, member) {
  const py = language === "python";
  const key = py ? canonical(path) : path;
  const lookup = (table) =>
    table?.[symbol] && Object.hasOwn(table[symbol], key)
      ? table[symbol][key]
      : undefined;
  const note = (!py ? lookup(tsNotes) : undefined) ?? lookup(common);
  const [fallback, description] = Array.isArray(note)
    ? note
    : [undefined, note];
  const type = member.type || (py ? fallback : undefined);
  if (!description || !type)
    throw Error(
      language +
        " " +
        symbol +
        "." +
        path +
        " missing " +
        (!description ? "explanation" : "type"),
    );
  return {
    ...member,
    type,
    description,
    inferred: member.inferred || (py && !member.type && member.role !== "构造"),
  };
}
