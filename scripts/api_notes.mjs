import { readFileSync } from "node:fs";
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
  "逻辑会话编号，省略时自动生成。相同编号可关联多次运行，每次打开均创建独立句柄，文件是否共享取决于挂载的卷。";
const executionId =
  "本轮执行编号，省略时自动生成。宿主可据此关联本轮的多次脚本调用。";
const runtimes =
  "按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。";
const backend = [
  "SandboxBackend | None",
  "计算提供方。默认按平台选择，首次需要执行脚本时才打开句柄。",
];
const shared = {
  vfs: [
    "VirtualFileSystem | None",
    "复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。",
  ],
  T: serviceType,
  env,
  mounts: [
    "VolumeMounts | None",
    "从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。",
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
const schema = JSON.parse(
  readFileSync(
    new URL("../docs/public/sandbox.schema.json", import.meta.url),
    "utf8",
  ),
);
const fieldNotes = (group) =>
  Object.fromEntries(
    Object.entries(group.properties).map(([key, field]) => [
      key.replace(/_([a-z])/g, (_, c) => c.toUpperCase()),
      field.description +
        (field.default === undefined ? "" : "默认 " + field.default + "。") +
        "取值 " +
        field.minimum +
        "–" +
        field.maximum +
        "。",
    ]),
  );
const limitFields = fieldNotes(schema.properties.sandbox.properties.limits);
const lifecycleFields = fieldNotes(
  schema.properties.sandbox.properties.lifecycle,
);
const createOptions = {
  lifecycle: [
    "SandboxLifecycle | None",
    "会话空闲期限、最长寿命和清理间隔。默认分别为 900、3600 和 60 秒。与已加载的 lifecycle 配置互斥。",
  ],
  limits: ["ResourceLimits | None", "宿主指定的资源上限，调用参数只能收紧。"],
  ...shared,
  workspaceMode: [
    "Literal['sync','incremental']",
    "所有同步卷的传输方式。默认 sync 内联，incremental 用摘要和分块传输。",
  ],
  workspaceCommit: [
    "Literal['success','completed','manual']",
    "暂存卷提交策略。默认 success，completed 接受完整的非零退出结果，manual 由宿主决定。",
  ],
  identity,
  runtimes,
  backend,
  plugins: [
    "Sequence[SandboxPlugin]",
    "按声明顺序接收所有会话的事件，默认空。每个插件先调用通用钩子，再调用相应的专用钩子。",
  ],
};
const spawnOptions = {
  ...shared,
  sessionId,
  executionId,
  mounts: [
    "VolumeMounts | None",
    "本轮追加的路径到卷的映射。省略时仅使用已有挂载，SDK 不添加卷。",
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
  "停止接受新会话，关闭所有活动会话，再释放后端保留的资源。重复调用等待同一次关闭。",
];
const closeSession = [
  "None",
  "取消排队及运行中的脚本，丢弃待提交结果，清理增量缓存、执行句柄和会话挂载引用。宿主提供的卷保留原有数据。",
];
const signal = "可选取消信号。请求取消后仍应等待原调用结束，再使用同一份文件。";
const timeout = [
  "float",
  "脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。",
];
const maxOutputBytes = [
  "int",
  "标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置执行模块超限时停止进程并返回退出码 1。",
];
const callId = [
  "str | None",
  "本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。",
];
const runOptions = {
  argv: [
    "Sequence[str]",
    "逐项传给脚本的参数。最多 256 项，每项不超过 8192 字节，合计最多 64 KiB。",
  ],
  cwd: [
    "str | None",
    "逻辑绝对路径。可传已授权的挂载目录，传 / 或省略时从视图根目录启动，无需创建工作卷。",
  ],
  stdin: ["str | None", "单独写入标准输入的 UTF-8 文本，最多 8 MiB。"],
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
  "允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。",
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
    "VolumeMounts",
    "每次打开会话时加入的共享卷。同一卷的修改对其他会话可见。",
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
  runtimes:
    "已启用入口的只读名称列表。只限制会话可运行的语言，不会向 Agent 添加工具。",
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
      "转交给构造器的选项包括 backend、commands、services 和 permissions。",
    ],
  }),
  spawn: [
    "AsyncContextManager[SandboxSession]",
    "打开独立的会话和执行队列。使用结束后应关闭，Python 退出 async with 时自动关闭。",
  ],
  ...group("spawn", {
    ...spawnOptions,
    U: "本次追加的服务表类型。返回值会同时保留共享服务与会话服务的类型。",
    opts: "本轮的会话和执行编号、挂载、服务、权限与启动策略。省略时不追加挂载。",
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
  "constructor.plugins":
    "由 Sandbox 传入的受信插件集合，按注册顺序准备本轮资源。",
  lastSync: [
    "WorkspaceSyncResult | None",
    "最近一次暂存变更的写回状态。尚未收到终态时为空，查询时请避免并行开始下一次执行。",
  ],
  invalidate: [
    "None",
    "发出一次失效通知，取消任务并关闭会话。直接云后端不再复用该实例。",
  ],
  "invalidate.reason": "身份、策略、实例生命周期或连接变化的原因代码。",
  startProcess: [
    "SandboxProcess",
    "在一个隔离视图内运行持续进程，退出后收集工作区。要求启用 Bash 和后端支持。",
  ],
  "startProcess.argv": [
    "Sequence[str]",
    "可执行文件与独立参数。不会把参数当成脚本解析。",
  ],
  "startProcess.cwd": ["str | None", "逻辑工作目录。"],
  "startProcess.timeout": ["float", "整个进程的执行秒数。"],
  "startProcess.maxOutputBytes": ["int", "累计输出字节上限。"],
  "startProcess.opts": "环境、工作目录、取消信号与执行限额。",
  setResource: [
    "None",
    "在执行队列中增删或替换本会话的动态只读卷，不能修改固定挂载。",
  ],
  "setResource.target": "唯一的顶层逻辑路径，例如 /skills。",
  "setResource.source":
    "由宿主授权的只读卷。传入 None 或 null 撤销已添加的资源。",
  commit: ["None", "提交手动模式下待处理的暂存卷差异。版本冲突时拒绝覆盖。"],
  discard: ["None", "放弃待处理的暂存卷差异，保留宿主当前的文件。"],
  T: serviceType,
  ...ctor(
    "SandboxSession",
    {
      limits: createOptions.limits,
      workspaceMode: createOptions.workspaceMode,
      workspaceCommit: createOptions.workspaceCommit,
      owner: ["Sandbox", "创建此句柄的 Sandbox，提供共享配置和后端。"],
      scope: [
        "SessionScope",
        "当前调用的身份、编号、权限和环境。应由 spawn 建立。",
      ],
      backend: "当前会话委托计算的后端。直接构造时需自行管理它的生命周期。",
      mounts: ["VolumeMounts", "合并后的路径到卷的映射，目标必须唯一。"],
      commands: ["dict[str, Command]", "已校验且按名称索引的命令定义。"],
      handlers: "按名称查找命令定义的映射，处理来宾发起的已授权回调。",
      services: [
        "Mapping[str, Callable]",
        "合并后的宿主服务，提供给 call 方法。",
      ],
      emit: "向持有者报告生命周期事件的回调。",
      "emit.event": "本次生命周期事件，根据 op 区分各类元数据。",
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
    "VolumeMounts",
    "逻辑根路径到卷实例的只读映射，仅包含显式挂载。直接访问卷会跳过会话路径限制。",
  ],
  commands: [
    "dict[str, Command]",
    "当前可由脚本调用的命令定义，按命令名称索引。",
  ],
  services: [
    "Mapping[str, Callable]",
    "当前宿主服务及其处理函数。模型看不到此对象。",
  ],
  runtimes: "可执行的语言标识，顺序由宿主配置决定。",
  sandboxId: ["str", snapshot.sandboxId],
  instanceId: ["str | None", snapshot.instanceId],
  inspect: [
    "dict",
    "返回此刻的挂载名、实例 ID 和执行状态快照，不包含源码、环境变量或文件内容。",
  ],
  ...group("inspect.return", snapshot),
  bindRuntime:
    "为现有工具绑定执行函数，固定会话、语言和资源上限。绑定时不启动计算或注册工具。",
  "bindRuntime.kind":
    "宿主从 runtimes 选择一个已启用的入口。禁用的入口在绑定时就会报错。",
  "bindRuntime.timeout": "每次执行的超时秒数，默认 30 秒，不计排队时间。",
  "bindRuntime.maxOutputBytes": "单次执行的合计输出上限，默认 65,536 字节。",
  start: "显式打开或复用当前执行句柄。通常由首次脚本调用自动完成。",
  "start.signal": signal,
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
  "snapshot.mount": "必填，要保存的源挂载点，例如 /project。",
  "restore.mount": "必填，接收文件的目标挂载点，例如 /project。",
  "restore.opts.mount": "必填，接收文件的目标挂载点，例如 /project。",
  snapshot: [
    "bytes",
    "等待前面的脚本完成，再把所选卷的可见内容保存为 ZIP 字节。",
  ],
  restore: [
    "None",
    "在脚本队列中验证并恢复 ZIP。默认要求目标卷的可见目录为空。",
  ],
  "restore.data": "内存 ZIP 字节，只包含所选卷内的相对路径。",
  "restore.opts": "指定目标挂载点和覆盖策略。",
  "restore.opts.replace":
    "允许用快照替换当前可见文件。快照中缺失的可见文件会被删除。",
  "restore.replace":
    "显式开启后替换目标卷的可见文件，删除快照中没有的可见文件。默认关闭。",
  runFile: [
    "SandboxResult",
    "按逻辑路径执行已挂载的文件。后缀选择运行时，未启用的语言会被拒绝。",
  ],
  ...group("runFile", {
    ...runOptions,
    path: filePath,
    opts: scriptParams.opts,
  }),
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
const commandName =
  "脚本使用的可执行名称。小写字母开头，后续允许小写字母、数字、短横线和下划线，最长 64 字符，不能使用保留名。";
const commandFields = {
  positionals:
    "按顺序接收位置参数的字段名。最后一项可用字符串数组收集剩余参数，其余项只能用非布尔标量，不可与同名选项重复。",
  fileInput:
    "表示输入文件的字符串选项名。执行端读取最多 2 MiB 的 UTF-8 文件，用内容填充该模型字段。",
  fileOutput:
    "使用 streams 模式时指定目标路径选项。来宾用 file 字段原子替换文件，最多 8 MiB。",
  resultMode:
    "value 输出校验后的字符串或 JSON。streams 分别返回标准输出、标准错误、退出码和可选文件正文。",
  input:
    "输入模型。顶层对象的字段决定命名选项、布尔开关和可重复的数组选项。解析后执行模型校验。",
  output:
    "输出模型。处理器完成后执行校验和转换。字符串原样输出，其他可序列化的值按单行 JSON 输出。",
  handler: "宿主处理器。接收本次调用的作用域和校验后的输入，可同步或异步返回。",
  "handler.scope":
    "宿主提供的上下文，包含调用身份和本次执行合并后的环境变量。处理器应据此检查访问权。",
  "handler.input": "输入模型校验和转换后的值。未通过输入校验时不会调用处理器。",
  "handler.return":
    "交给输出模型校验的业务结果。输出校验失败时标准输出为空，退出码为 1。",
};
const result = {
  stdout: "标准输出文本。命令成功时包含校验后的结果，脚本输出保留原始换行。",
  stderr:
    "标准错误文本。命令失败时 SDK 仅给出固定提示，避免泄露宿主异常或校验详情。",
  exitCode:
    "退出状态。0 表示成功。宿主命令输入错误为 2，处理器或输出错误为 1。脚本也可自行指定退出码。",
  timedOut:
    "是否因超时结束，默认假。内置运行时超时返回 124，脚本主动退出 124 时该标记仍为假。",
  outputLimited:
    "执行因输出超限而终止时为真，默认假。此时退出码非零，任何提交策略都不会发布此次暂存修改。",
  callId: "在该会话内唯一的调用 ID，可与 inspect 中的状态和执行事件对应。",
};
const common = {
  Sandbox: sandbox,
  SandboxSession: session,
  SandboxOptions: createOptions,
  SandboxSpawnOptions: spawnOptions,
  SharedSandboxOptions: shared,
  SandboxRunOptions: runOptions,
  SandboxIdentity: {
    key: "非空白 Unicode 字符串，按原始拼写区分隔离范围。Python 省略时生成随机键。",
    version: "正整数，默认 1，最大 2⁵³ − 1。不同版本不能复用彼此的空闲实例。",
  },
  SessionScope: {
    limits:
      "宿主设置的资源上限。streams 回调按输出预算检查两路文本，文件正文另计。",
    identity: "包含隔离键与版本的身份，用于宿主鉴权和云端实例复用。",
    sessionId: "逻辑会话分组编号。两个独立句柄可以共享此值。",
    executionId: "当前轮次编号，命令回调可据此关联任务与快照。",
    permissions:
      "管理员、Sandbox 和会话限制合并后的实际策略。授权还受卷能力限制。",
    sandboxId: "当前活动句柄的唯一编号，用于关联观测事件和查询状态。",
    env: "只读变量表。宿主服务读取会话默认值，命令回调会看到本次脚本的覆盖值。",
  },
  RuntimeKind: {
    bash: "非交互式 Bash 脚本。两个 SDK 默认启用。",
    python: "隔离模式下的 Python 3 脚本。Python SDK 默认启用。",
    ts: "Node.js 原生 TypeScript 模块。Node SDK 默认启用。",
    js: "Node.js JavaScript ES 模块，需显式启用。",
    value: "用于 runtimes 列表、run 和工具绑定的脚本语言标识。",
  },
  createSandboxId: {
    value: "无需参数的 ID 生成函数。每次调用独立生成随机值。",
    return: "去掉连字符的随机 UUID，包含 32 个十六进制字符。",
  },
  validateSandboxId: {
    identifier: "待校验的标识字符串。空白值和未配对的 UTF-16 代理项会被拒绝。",
    return: "返回原字符串，保留大小写、前后空格及原始 Unicode 表示。",
  },
  SandboxConfig: {
    ...ctor(
      "SandboxConfig",
      {
        data: [
          "dict",
          "解析后的根配置，接受 backend、mounts、runtimes、env、limits、lifecycle、workspace_mode、workspace_commit、permissions 和 default_permissions。",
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
      workspaceMode: createOptions.workspaceMode,
      workspaceCommit: createOptions.workspaceCommit,
      workspace_mode: createOptions.workspaceMode,
      workspace_commit: createOptions.workspaceCommit,
      limits: "资源限制表。使用下划线字段，按字段继承。",
      lifecycle:
        "使用下划线字段设置会话的空闲期限、最长寿命和检查间隔。按字段继承。",
      ...group("lifecycle", lifecycleFields),
      mounts:
        "按名称声明宿主目录。type 为 directory，path 为已存在的绝对路径，mode 默认 sync，writable 默认 false。整表替换，目标名不得与程序传入的卷重复。",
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
      "按顺序合并受信 TOML 文件。每份以 sandbox 为根。limits、lifecycle 和 env 逐项继承，其他字段整体替换。后端变更需显式声明或清空已有挂载。",
    ],
    ...group("fromFiles", {
      ...configFile,
      paths: [
        "Iterable[str | Path]",
        "从基础层到覆盖层排列的文件路径，至少一项。资源、生命周期和环境变量按键合并。列表、权限模板集合、挂载与后端整体替换。",
      ],
    }),
    fromFile: [
      "SandboxConfig",
      "从以 sandbox 为根的受信 TOML 文件创建配置，可同时指定独立的管理员权限上限。",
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
      "转发其他宿主配置，包括 identity、runtimes、mounts、commands、services 和 plugins。",
    ],
  },
  SandboxPolicy: policy,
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
    InputSchema:
      "Zod 输入模式类型。处理器参数取其解析后的类型 `z.output<InputSchema>`。",
    OutputSchema:
      "Zod 输出模式类型。处理器返回值须符合转换前的 `z.input<OutputSchema>`。",
    name: commandName,
    ...commandFields,
    ...ctor(
      "Command",
      {
        name: commandName,
        options: "必填的命令定义，同时提供两个 Zod 模式和一个宿主处理器。",
        ...group("options", commandFields),
      },
      "从输入模式生成命令行选项并保存处理器。用 create 或 spawn 注册实例。",
    ),
    invoke:
      "从宿主直接传入结构化数据，执行输入校验、调用处理器、校验输出，返回命令结果。",
    "invoke.scope": "用于本次调用的受信作用域，例如已打开会话的 scope。",
    "invoke.input":
      "输入模型接受的结构化数据。直接调用会跳过命令行解析，仍需通过模型校验。",
  },
  CommandResult: {
    ...result,
    file: "可选 UTF-8 文件正文，最多 8 MiB。执行端仅在成功时写入指定文件。",
  },
  SandboxProcess: {
    constructor: ["SandboxProcess", "由会话创建和回收进程。"],
    "constructor.session": ["SandboxSession", "所属会话。"],
    "constructor.args": ["tuple", "已经拆开的内部调用参数。"],
    stdin: "二进制可写流，结束输入后可等待进程退出。",
    stdout: "二进制可读流，必须持续消费以解除背压。",
    result: "等待执行结果和工作区回写。标准输出通过流单独读取。",
    kill: "请求取消执行。",
    "kill.return": "请求已发出，等待 result 确认结束。",
    read: "读取下一块二进制标准输出。空字节表示结束。",
    "read.length": "读取字节上限，最多 256 KiB。",
    write: "向进程标准输入写入二进制块。",
    "write.data": "单块最多 256 KiB。",
    end: "发送输入结束标记。",
    wait: "等待退出并取得结果。",
  },
  SandboxResult: {
    ...result,
    stderr:
      "本次执行的标准错误文本。超时或输出超限时，内置后端返回固定诊断文本。",
    exitCode: "脚本退出状态。0 表示成功。结合超时和输出超限标志判断失败原因。",
  },
  SandboxServices: {
    "handler.scope": "SDK 注入的会话作用域，含默认的会话环境。",
    "handler.input": "由调用者传给 call 的业务数据。宿主负责校验。",
    "handler.return":
      "可返回普通值或可等待的结果。call 会等待并保留具体服务的返回类型。",
    value:
      "以服务名为键的映射。函数接收当前会话作用域与业务输入，返回值可同步或异步。",
  },
  TomlTable: {
    value:
      "受信的 TOML 表或其子表。解析阶段会拒绝未知字段，后端配置还需通过对应构造器校验。",
  },
};

const caps = {
  read: "读取已有文件的内容。默认开启。",
  listDir: "列举目录的直接子项。默认开启，关闭后也会影响同步快照的生成。",
  write: "覆盖已有文件，提交时需提供读取时的版本。默认关闭。",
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
  view: "按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。",
  "view.budget": "由当前执行持有的 I/O 与缓存预算。",
  "view.root": "本次访问在卷中的根路径。",
  pinsMetadata: "当前视图是否对后续读取固定元数据版本。",
  metadataSize: "查询单个文件的字节数。无法确定时返回未定义。",
  "metadataSize.path": relative,
  lookup: "读取给定父目录下的单条元数据，找不到时返回未定义。",
  "lookup.parent": "卷内父目录，空串表示根目录。",
  "lookup.name": "单个文件或目录名称。",
  children: "遍历直接子项，不递归读取内容。",
  "children.path": relative,
  close: "释放当前读取视图占用的资源。",
  composable: ["bool","是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。"],
  listTree:
    "一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。",
  "listTree.path": relative,
  "listTree.maxEntries": "本批次所有目录累计允许的最大条目数。",
  "listTree.maxBytes": "本批次元数据预算，单位为字节。无需读取正文。",
  searchCandidates: [
    "AsyncIterator[str] | None",
    "可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。",
  ],
  "searchCandidates.path": relative,
  "searchCandidates.glob": "文件名筛选提示。不要漏掉可能匹配的路径。",
  "searchCandidates.pattern": "可选内容表达式，仅供可信索引预筛选。",
  "searchCandidates.limit": "候选路径数量上限。",
  capabilities,
  syncOnly: [
    "bool",
    "是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。",
  ],
  rangeMode: [
    'Literal["whole", "range", "adaptive"]',
    "实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。",
  ],
  executionView: [
    "Volume",
    "为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。",
  ],
  metadataSizes: [
    "list[int | None] | None",
    "按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。",
  ],
  "metadataSizes.paths": [
    "list[str]",
    "同一来源当前页的已授权相对文件路径，顺序与返回值一致。",
  ],
  listDir: [
    "list[VolumeEntry]",
    "返回直接子项，目录用 type 标识，名称不含父路径和斜线。",
  ],
  "listDir.path": ["str", "卷内目录，空字符串表示卷根目录。"],
  iterDir: [
    "AsyncIterator[VolumeEntry]",
    "按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。",
  ],
  "iterDir.path": ["str", "卷内目录，空字符串表示卷根目录。"],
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
  "64 MiB（67,108,864 字节）。用于默认的单文件读取和上传上限。内联同步与 ZIP 另有总量限制。";
const validate = {
  path: "要检查的相对 POSIX 路径。拒绝绝对路径、空路径段、点段、反斜线和控制字符。",
  return: "合法路径按原样返回。校验失败时抛出异常。",
};
const digest = {
  data: "参与散列的原始字节。处理文本时先选择一致的字符编码。",
  return: "SHA-256 小写十六进制摘要，共 64 个字符。相同内容得到相同版本。",
};
Object.assign(common, {
  VolumeMounts: {
    value:
      "键是 /input 这样的单层逻辑绝对路径，值是 Volume 实例。SDK 复制路径绑定，继续使用原卷对象。/workspace 与其他普通挂载点规则一致。/tmp 由执行模块管理，不可挂载。",
  },
  VirtualFileSystem: {
    unmount: "解除独立文件树的顶层挂载。已创建的会话保留原绑定。",
    "unmount.target": "已挂载的顶层绝对路径。",
    commit: "按指定版本提交字节并返回新版本。版本冲突时不覆盖现有文件。",
    "commit.path": filePath,
    "commit.data": "写入的完整二进制内容。",
    "commit.options": "预期版本。新建文件使用空版本。",
    "commit.options.version":"上次读取的文件版本，新建时传 null。",
    "commit.version":"上次读取的文件版本，新建时传 None。",
    "listDir.limit": "遍历条目硬上限。超限时报错，不返回截断列表。",
    stat: [
      "VolumeFileStat",
      "读取授权路径的元数据。优先使用卷提供的 stat，缺失字段保持未知。",
    ],
    "stat.path": filePath,
    readRange: ["bytes", "按偏移读取授权文件。无分块能力的卷可能需要整读。"],
    "readRange.path": filePath,
    "readRange.offset": "起始字节偏移。",
    "readRange.length": "最多返回的字节数。",
    find: [
      "list[str]",
      "返回符合 glob 的可见文件路径。内容提示交给卷索引，调用方可再核实正文。",
    ],
    "find.path": filePath,
    "find.glob": "提供给卷索引的路径模式。",
    "find.pattern": "提供给卷索引的内容模式。",
    "find.signal": "中止候选遍历。",
    "find.limit": "访问条目上限，默认 4096。",
    iterDir: ["AsyncIterable[VolumeEntry]", "按卷提供的顺序流式枚举目录。挂载变更或会话关闭后停止读取。"],
    "iterDir.path": filePath,
    searchCandidates: ["list[str]", "返回预算内的可见候选。需要最终匹配时使用 find 或自行过滤。"],
    "searchCandidates.path": filePath,
    "searchCandidates.glob": "提供给卷索引的文件名提示。",
    "searchCandidates.pattern": "提供给卷索引的内容提示。",
    "searchCandidates.signal": "中止候选遍历。",
    "searchCandidates.limit": "访问条目上限，默认 4096。",
    ...session,
    listDir: [
      "list[VolumeEntry]",
      "列举可见的直接子项，返回名称、类型和可用的元数据。拒绝读取的路径不会列出。",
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
    "upload.data": ["bytes", "要保存的二进制内容，最大 64 MiB。"],
    "upload.exclusive": exclusive,
    writeFile: ["str", "把文本编码为 UTF-8 并写入，返回文件的新版本标识。"],
    "writeFile.path": filePath,
    "writeFile.exclusive": exclusive,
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

    ...ctor(
      "VirtualFileSystem",
      {
        mounts: shared.mounts,
        permissions:
          "路径限制，传入会话时只合并文件拒绝规则。网络由沙箱策略控制。",
      },
      "创建独立的宿主文件视图。可用 mount 添加卷。快照操作需要指定一个已挂载的卷。",
    ),
    mount:
      "添加顶层挂载。系统路径和 /tmp 不可挂载。与现有路径重名时失败，会话内的视图不可再添加挂载。",
    "mount.target": "单层逻辑绝对路径，例如 /input。",
    "mount.source": "应用授权的卷对象。多个视图可引用同一对象。",
    "snapshot.mount": "必填，要保存的源挂载点，例如 /project。",
    "restore.mount": "必填，接收文件的目标挂载点，例如 /project。",
    "restore.options.mount": "必填，接收文件的目标挂载点，例如 /project。",
    "restore.options": "必填，指定目标卷和可选的替换策略。",
    "restore.options.replace": "显式允许覆盖目标卷的可见文件，默认关闭。",
    snapshot:
      "立即导出指定挂载点 中的可见文件和目录。需要等待脚本时使用会话的 snapshot。",
    restore: "立即验证并恢复 ZIP 到指定挂载点。需要排队时使用会话的 restore。",
  },
  FsspecVolume: {
    ...volume,
    ...ctor(
      "FsspecVolume",
      {
        filesystem:
          "宿主提供的受信 fsspec 文件系统对象，需要支持同步接口。凭据只留在宿主。",
        root: "已授权的非空 POSIX 目录前缀，不含协议。具体前缀格式由文件系统决定。",
      },
      "将已有文件系统映射为只读卷。仅用于可信来源，本机目录使用 DirectoryVolume。",
    ),
    readRange:
      "检查文件大小，再按起止偏移读取所需字节。服务端需要真正支持范围读取。",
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
  VolumeCapability: {
    ...caps,
    value: "一个卷操作的字面量名称。可用在 VolumeCapabilities 的构造选项中。",
  },
  VolumeEntry: {
    name: "单个子项名，不含斜线、父路径或末尾分隔符。目录内不可重名。",
    type: "file 表示普通文件，directory 表示子目录。",
    size: "仅文件可以提供字节长度。未知时省略，0 表示空文件。",
    version: "提供方给出的可选版本标识。仅宿主使用，不随目录页发送给脚本。",
  },
  VolumeFileStat: {
    isDir: "目录标志。普通文件为假，TypeScript 可省略。",
    size: "文件的字节数。未知时留空，0 表示空文件。",
    version:
      "当前内容版本。允许覆盖的文件需要稳定的非空版本，后续提交用它检测并发修改。",
  },
  VolumeOptions: { capabilities },
  VolumeReadOptions: {
    maxBytes: "本次读取允许返回的最大字节数。超过该值时应使调用失败。",
  },
  VolumeCommitOptions: { version },
  ManifestVolume: {
    ...volume,
    "read.opts": "用 maxBytes 限制单次读取字节数。",
    ...ctor(
      "ManifestVolume",
      {
        files:
          "键是公开的相对路径，值是来源卷和源文件相对路径的二元组。只列出明确选中的文件及其父目录。",
      },
      "只公开宿主选中的文件，可以跨卷重命名。映射固定，源内容仍可变化。每个别名都要单独授权。",
    ),
  },
  GeneratedVolume: {
    ...volume,
    "read.opts": "用 maxBytes 限制单次读取字节数。",
    ...ctor(
      "GeneratedVolume",
      {
        files:
          "每个相对路径对应一个无参数宿主函数，可同步或异步返回 UTF-8 文本或字节。",
        maxBytes:
          "同一实例所有生成文件的内容总上限，默认 8 MiB，最大 64 MiB。回调本身要限制计算和临时分配。",
      },
      "首次读取时调用宿主函数生成文件。结果占宿主内存。同步挂载会在脚本启动前读取全部可见文件。",
    ),
  },
  SubVolume: {
    ...volume,
    "read.opts": "用 maxBytes 限制单次读取字节数。",
    ...ctor(
      "SubVolume",
      {
        source: "可读且可列举的来源卷，不能嵌套 bind。",
        volume: "可读且可列举的来源卷，不能嵌套 bind。",
        prefix: "来源卷下非空目录的相对路径，例如 reports/2026。",
      },
      "将来源卷中的一个目录作为只读根。该目录下后续新增的文件也可见，需授权整棵子树。",
    ),
  },
  CompositeVolume: {
    ...volume,
    "read.opts": "用 maxBytes 限制单次读取字节数。",
    ...ctor(
      "CompositeVolume",
      {
        children:
          "单段目录名到来源卷的映射。各卷需要允许读取和列举，不接受 bind 目录。",
      },
      "把多个来源放到互不重叠的一级子目录。只读。每个目录绑定一个卷，不合并同名路径。",
    ),
  },
  OverlayVolume: {
    ...volume,
    "read.opts": "用 maxBytes 限制单次读取字节数。",
    ...ctor(
      "OverlayVolume",
      {
        lower: "内容稳定且可读可列举的底层卷。创建新副本时可再次引用它。",
        maxBytes:
          "覆盖内容和修改记录的合计预算。每个修改路径另计 192 字节和 UTF-8 路径长度。默认 8 MiB，最大 64 MiB。",
      },
      "保留私有文件修改和删除记录，原卷不变。限定已有目录。无改名、建删目录或自动合并，修改随实例释放。",
    ),
  },
  ArchiveVolume: {
    ...volume,
    "read.opts": "用 maxBytes 限制单次读取字节数。",
    ...ctor(
      "ArchiveVolume",
      {
        data: "完整 ZIP 字节，输入最多 64 MiB。首次访问时统一检查路径、条目类型、数量和解压大小。",
      },
      "直接查看内存中的 ZIP，保留空目录。首次访问只建立目录索引，读取文件时解压并校验该条目。只读，解压后累计最多 32 MiB。",
    ),
  },
  GitVolume: {
    ...volume,
    "read.opts": "用 maxBytes 限制单次读取字节数。",
    ...ctor(
      "GitVolume",
      {
        repository: "宿主可信的本地 Git 仓库路径。需要本机能运行 git。",
        commitId:
          "40 位或 64 位小写十六进制提交 ID。拒绝分支名、标签和短摘要。",
      },
      "读取本地仓库中固定提交的普通文件。依赖宿主 Git。只读，跳过链接和子模块，清单最多 4 MiB。",
    ),
  },
  DatabaseVolume: {
    ...volume,
    "read.opts": "用 maxBytes 限制单次读取字节数。",
    ...ctor(
      "DatabaseVolume",
      {
        database: "宿主专用 SQLite 文件的绝对路径。只读实例要求库和表已存在。",
        namespace: "非空命名空间。同一数据库内按它隔离路径，由宿主负责授权。",
        capabilities,
        options: opts,
      },
      "在 SQLite 中按命名空间持久保存文件和版本。默认只读。使用专用库，单文件原子更新，写入受 SQLite 锁约束。",
    ),
  },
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
    mode: [
      'Literal["sync", "bind"]',
      "目录投影模式。sync 准备同步副本，bind 将整个宿主目录交给本地 Linux 或 Docker。",
    ],
    root: [
      "Path",
      "解析后的宿主根目录。调用方需保证执行期间该目录内的条目不会被外部进程替换。",
    ],
    ...ctor(
      "DirectoryVolume",
      {
        root: "已存在的私有宿主目录。不能使用文件系统根目录，卷内路径不能经过符号链接。",
        opts: "capabilities 默认只读，mode 默认 sync。本地 Linux 和 Docker 可显式选择 bind。",
        mode: "sync 为默认值。bind 直接挂载整个目录，写入立即改变源文件，不能逐文件过滤。",
        "opts.mode":
          "sync 为默认值。bind 直接挂载整个目录，写入立即改变源文件，不能逐文件过滤。",
        "opts.capabilities": capabilities,
        capabilities,
      },
      "将一个宿主目录映射成卷。默认只读。",
    ),
  },
  HttpVolume: {
    ...volume,
    aclose: "在最后一次读取后立即释放连接池。再次访问会按需重新创建。",
    stat: [
      "VolumeFileStat",
      "优先读取 HEAD 的大小与强 ETag。HEAD 不可用时限量读取文件。",
    ],
    readRange: [
      "bytes",
      "按 256 KiB 对齐请求字节区间，校验 Content-Range、长度与版本。同一区间并发读取共享一次下载。",
    ],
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
  VOLUME_MAX_BYTES: { value: maximum },
  "volumes.VOLUME_MAX_BYTES": { value: ["int", maximum] },
  validateVolumePath: validate,
  "volumes.validate_volume_path": validate,
  sha256Digest: digest,
  "volumes.sha256_digest": digest,
});

const volumeMode = [
  'Literal["sync", "fuse"]',
  "sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。",
];
const stagedMode = [
  'Literal["sync"]',
  "只使用同步视图，在脚本成功退出后校验并应用差异。",
];
const projVolumeMode = [
  'Literal["projfs", "sync"]',
  "默认通过 Windows ProjFS 按需读取只读服务卷。可写卷与目录卷使用 sync。显式选择 sync 可跳过系统组件。",
];
const macVolumeMode = [
  'Literal["webdav", "sync", "fuse"]',
  "macOS 默认用 webdav 按需读取只读服务卷，可写卷与目录卷使用 sync。显式 fuse 需要 macFUSE 5，遇到可写服务卷会拒绝执行。其他平台不接受 webdav。",
];
const python = [
  "str",
  "macOS 使用的 Python 解释器。Linux、WSL2 和 Docker 在各自的执行环境中查找 python3。",
];
const image = [
  "str",
  "预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。",
];
const backendVolumeMode = [
  'Literal["sync", "fuse", "webdav", "projfs"]',
  "卷进入脚本的方式。sync 暂存文件，fuse 实时转发操作。webdav 和 projfs 分别在 macOS 和 Windows 按需读取只读服务卷。",
];
const volumeCheck = {
  volume: "供测试的独立卷。根目录仅有 sample.txt，内容是 sample 六个字节。",
  opts: "启用可选写测试。默认只读。",
  options: "启用可选写测试。默认只读。",
  writable:
    "创建 probe 并发修改后删除，要求支持新建、条件覆盖与删除。默认关闭。",
  "opts.writable": "开启并发版本写入和删除验证，默认关闭。",
  "options.writable": "开启并发版本写入和删除验证，默认关闭。",
  return: "读取、大小、区间及上限校验通过后完成。失败时抛出异常。",
};
const backendCheck = {
  backend:
    "专用测试后端，需要支持 Bash 和同步工作区。会实际执行两次脚本，随后关闭后端。",
  return: "验证成功写入、失败时保持原工作区及释放会话，失败时抛出异常。",
};
const diagnosticNotes = {
  backend:
    "待检查的后端实例。按内置实现及其默认卷模式检查，第三方实现交给宿主确认。",
  return:
    "本机预检报告。passed 是已检测项，missing 是未找到的依赖，manual 是仍需人工确认的条件。仅凭报告不能确认实机可用。",
  "return.passed": "本机可检测且已满足的条件。",
  "return.missing": "未找到的本机依赖或不匹配的平台。",
  "return.manual": "仍需实测的权限、服务与来宾环境。",
};
const backendSpec = {
  supportsProcess: ["bool", "支持双向字节流，单次调用期间保持挂载。"],
  sharedSyncInput: [
    "bool",
    "所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。",
  ],
  supportsIncremental: [
    "bool",
    "是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。",
  ],
  readOnlyFuse: [
    "bool",
    "仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。",
  ],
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
    "BackendExecution",
    "为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。",
  ],
  "open.scope": [
    "SessionScope",
    "该句柄绑定的身份、会话与执行编号、权限和默认环境。",
  ],
  "open.signal": "打开期间的取消信号。实现方应清理尚未交付的资源。",
  close: [
    "None",
    "释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。",
  ],
};
const runFrame = {
  frame: "本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。",
  dispatch: "把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。",
  signal: "收到取消信号后应终止当前调用并等待清理完成。",
};
const execution = {
  instanceId: ["str | None", snapshot.instanceId],
  run: ["dict", "运行一次脚本，返回完整的执行结果。取消时等待底层工作停止。"],
  ...group("run", runFrame),
  close: "释放此会话独占的资源。没有保留资源的实现可以沿用默认空操作。",
  create: "用异步函数创建会话句柄。重复关闭只触发一次释放，关闭后不可再运行。",
  "create.run": "每次运行接收执行帧和宿主回调，返回完整结果。",
  "create.instanceId": snapshot.instanceId,
  "create.close": "异步释放此会话的资源。无须回收时可省略。",
  "create.options": "会话实例标识、运行函数和可选的清理函数。",
  "create.options.instanceId": snapshot.instanceId,
  "create.options.run": "接收执行帧、回调和取消信号的异步执行函数。",
  "create.options.close": "异步释放此会话资源的函数。",
};
const backendMethods = {
  ...backendSpec,
  platform:
    "可选的宿主系统名，通过 sys.platform 或 process.platform 对照。省略时不限制宿主。与事件中的后端名称独立。",
  run: "无状态后端的单次执行入口，默认 open 将会话作用域传入。覆盖 open 的后端通过返回的句柄执行。",
  "run.scope": backendSpec["open.scope"],
  ...group("run", runFrame),
};
const factoryNotes = {
  name: "事件中的后端名称。必须是非空字符串，不用于选择驱动。",
  run: "按调用接收作用域、协议帧和回调。默认 open 将作用域绑定到本次会话。",
  open: "按会话返回独立的 BackendExecution 句柄。与 run 互斥。",
  close: "所有会话结束后释放共享资源。省略时无需额外清理。",
  supportsCommands: "是否处理命令回调。默认关闭。",
  sharedSyncInput:
    "将工作区的文件数量和字节限制应用到所有同步输入的合计。默认关闭。",
  supportsIncremental: "是否处理增量工作区的分块与清理。默认关闭。",
  supportsNetwork: "是否能实施网络策略。默认关闭。",
};
const pipeArgs = {
  argv: "由宿主选定的受信程序及独立参数。程序必须实现逐行 JSON 协议，脚本通过标准输入传递。",
  persistent: "是否允许在本会话内连续复用同一进程。默认每次调用新建进程。",
  stopOnEof:
    "关闭时先结束标准输入，让支持 EOF 的传输自行退出。超时仍会强制结束。",
};
const executeProcessNotes = {
  ...runFrame,
  ...pipeArgs,
  T: "在通用请求字段上可加入受信任的后端专用参数。",
  options: "单次进程的停止方式。",
  "options.stopOnEof": pipeArgs.stopOnEof,
  return: "协议终态中的执行结果。协议错误和异常退出会抛出错误，不会重放。",
};
const pipeNotes = {
  ...execution,
  ...ctor(
    "ExecutionPipe",
    {
      ...pipeArgs,
      options: "是否保留进程以及如何通知进程退出。",
      "options.persistent": pipeArgs.persistent,
      "options.stopOnEof": pipeArgs.stopOnEof,
    },
    "指定可信的协议程序。首次运行时启动，关闭后释放子进程。",
  ),
  "run.T": executeProcessNotes.T,
  run: "发送一个请求并处理回调，等待完整结果。同一管道拒绝并发调用。",
  close: "停止进程并等待退出。持久进程异常退出时报告回收失败。",
};
const prepareGuestNotes = {
  exchange:
    "在同一受信 Linux 账户下执行准备命令，将载荷写入标准输入并返回标准输出。不记录载荷。",
  signal: "由调用方提供的取消信号，SDK 另设准备时限。",
  return: "本地根据模块摘要构造的来宾启动命令，在同一账户下执行。",
};
const syncTree = {
  root: "应用控制的独立目录。暂存时必须为空，收集前停止所有写入。应用负责最终清理。",
  files: "单个同步卷的完整相对路径表，文件内容为 Base64，目录为 None 或 null。",
  limits:
    "文件数、单文件与总字节预算。每次同步最多 32 MiB，默认最多 4096 个条目。",
};
const stageNotes = {
  ...syncTree,
  return: "全部写入完成。校验失败时抛出异常，调用方应清理目录。",
};
const collectNotes = {
  ...syncTree,
  return: "返回同步卷的完整相对路径表，可用于结果的 trees 字段。",
};
const runtimePaths = [
  "Sequence[str]",
  "仅 macOS。最多 32 个受信依赖的绝对路径。只读授权文件或整个目录树，不会修改 PATH。",
];
const localOpt = { python, volumeMode: macVolumeMode, runtimePaths };
const distribution = [
  "str | None",
  "WSL2 发行版的注册名，省略时使用系统默认发行版。名称作为单独的参数传给 wsl.exe。",
];
const winPython = [
  "str | None",
  "系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。",
];
const localFactory = {
  "**kwargs": [
    "str",
    "各平台可传 volume_mode，macOS 还可传 python，Windows 可传 distribution。",
  ],
  options:
    "本机执行模块设置。Windows 使用 WSL2，macOS 默认 webdav，Linux 默认 fuse。",
  ...group("options", { distribution, ...localOpt }),
  return: [
    "SandboxBackend",
    "按当前平台选择 macOS、Linux 或 WSL2 后端。未支持的平台会报错。",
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
  failureRetentionSeconds: [
    "int",
    "直接云后端在最后一次命令明确失败后隔离保留实例的秒数，范围 0 到 600。默认关闭。",
  ],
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
Object.assign(common, {
  BackendFileTree: {
    value:
      "键是卷内相对 POSIX 路径。值为 Base64 字符串时表示文件，null 表示目录，空字符串表示零字节文件。",
  },
  WorkspaceHistory: {
    ...ctor(
      "WorkspaceHistory",
      {
        store:
          "独立的宿主存储卷，读取时要求可读，保存时还要求允许创建对象。请按授权范围隔离。",
      },
      "创建内容寻址的工作区快照存储。",
    ),
    capture: [
      "str",
      "排队保存指定卷的可见内容。相同内容复用已有分块，返回清单的 SHA-256。",
    ],
    open: "验证版本清单，返回只读文件卷。读取时只加载涉及的内容块，当前工作区保持原样。",
    "open.version": "由 capture 返回的完整清单摘要。",
    "capture.mount": "必填，要保存的源挂载点，例如 /project。",
    "restore.mount": "必填，接收文件的目标挂载点，例如 /project。",
    "restore.options.mount": "必填，接收文件的目标挂载点，例如 /project。",
    "capture.session": "要保存的已打开会话。",
    diff: "只读取两份清单，返回新增、删除与变化的相对路径列表。",
    "diff.before": "旧版本的清单摘要。",
    "diff.after": "新版本的清单摘要。",
    "diff.return.added": "新出现的路径。",
    "diff.return.removed": "删除的路径。",
    "diff.return.changed": "内容或类型发生变化的路径。",
    read: "逐块校验并读取指定版本的文件，无需启动计算实例。",
    "read.version": "版本清单摘要。",
    "read.path": relative,
    restore:
      "恢复可见文件，支持完整版本或指定单个文件。覆盖已有文件需要显式确认。",
    "restore.session": "接收内容的会话。",
    "restore.version": "要读取的版本清单摘要。",
    "restore.path": relative,
    "restore.options.path": relative,
    "restore.options": "指定目标挂载点，可限定文件和覆盖策略。",
    "restore.replace": "明确允许覆盖现有内容。默认假。",
    "restore.options.replace": "明确允许覆盖现有内容。默认假。",
  },
  SandboxLifecycle: {
    ...lifecycleFields,
    ...ctor(
      "SandboxLifecycle",
      lifecycleFields,
      "校验会话生命周期，使用单调时钟计时。",
    ),
  },
  SandboxManager: {
    ...ctor(
      "SandboxManager",
      {
        ceilings:
          "宿主明确委托的字段和上限，至少一项。未列出的字段不能通过此管理器更改。",
        defaults:
          "重置时使用的值。仅能指定已委托的字段，省略的字段以上限为初始值。",
        minimums: "每个已委托字段的下限。省略时为 1，不能大于初始值。",
      },
      "创建一个独立的参数管理器。不会注册工具或分配实例。",
    ),
    limits:
      "当前已委托的设置，使用 SDK 的字段名。宿主创建新实例时合并到受信配置中，其他限制应保留。",
    parameters:
      "返回工具输入的 JSON Schema，包含字段名、上下限和各动作允许的参数。",
    handle:
      "同步校验整个请求。只有有效的 update 或 reset 会修改当前参数，审批由宿主在调用前执行。",
    "handle.request":
      "工具传入的 JSON 对象，只接收 action 和按需传入的 limits。",
    "handle.request.action":
      "inspect 查看，preview 试算，update 合并，reset 恢复宿主初始值。",
    "handle.request.limits":
      "仅 preview 和 update 必填。使用非空的 TOML 字段名到整数的映射，越界或未知字段会拒绝整个请求。",
    "handle.return.action": "请求的动作名。",
    "handle.return.changed":
      "候选值与调用前是否有差异。preview 返回真也不会写入。",
    "handle.return.limits":
      "预览时为候选参数，其他动作返回处理后的当前参数。键为 TOML 字段名。",
    "handle.return.defaults": "调用 reset 时恢复的初始参数。",
    "handle.return.minimums": "各参数允许的最小整数，含边界。",
    "handle.return.ceilings": "各参数允许的最大整数，含边界。",
  },
  ResourceLimits: {
    ...limitFields,
    ...ctor("ResourceLimits", limitFields, "创建并检查不可变的资源限制。"),
  },
  BackendFrame: {
    duplex: "使用双向 pipe 回调交换原始标准输入与输出。",
    mounts: "每个挂载名对应一条记录，名称不带开头斜线。每次请求独立校验。",
    "mounts.[key]": "按 mode 选择同步文件、直挂目录或实时卷。",
    "mounts.[key].mode":
      "sync 使用暂存文件，bind 直挂受信本地目录，fuse、webdav 和 projfs 按需回调宿主。",
    "mounts.[key].writable":
      "是否允许写入。同步卷回写还需通过路径和版本校验，webdav 与 projfs 必须为 false。",
    "mounts.[key].files":
      "仅 sync 必填。相对路径映射到 Base64 文件内容或代表目录的 null。增量模式的所有同步卷使用大小和摘要。",
    "mounts.[key].source":
      "仅 bind 必填。受信宿主目录绝对路径，只允许本机 Linux 和 Docker，禁止远程转发。",
    limits: "当前沙箱的资源上限，由执行端实施。",
    argv: runOptions.argv,
    cwd: runOptions.cwd,
    stdin: runOptions.stdin,
    commandFiles: "按命令名记录输入、输出文件选项名。未启用的一侧为空字符串。",
    workspaceCache:
      "每次打开会话生成的独立缓存标识。指定时所有同步卷使用字节数和 SHA-256 摘要。",
    purgeCache: "仅清理该会话的增量缓存，不启动脚本。",
    collectOnFailure:
      "收到完整非零退出结果时仍收集文件。输出超限与传输异常除外。",
    protocol: "SDK 与内置后端使用的协议版本，固定为 10。",
    kind: "选择 bash、python、js 或 ts。按文件执行时必须与文件后缀匹配。",
    env: "合并后的显式环境映射。省略时不额外注入变量。",
    code: "内联脚本的源码。按文件执行时传空字符串。",
    entry:
      "按文件执行时指定脚本的逻辑绝对路径，必须在授权的挂载中可读。内联执行时省略。",
    timeout: "本次执行的超时秒数。执行模块应在超时后结束本次任务。",
    maxOutput:
      "标准输出字节上限。未设置 stderrBytes 时，标准错误也计入该上限。",
    commands: "脚本可使用的宿主命令名列表。具体处理函数留在宿主。",
    denyWrite: "禁止修改的逻辑路径及其子树。包括读拒绝和显式写拒绝两部分。",
  },
  BackendReply: {
    ...result,
    trees:
      "按挂载名返回允许提交的可写同步卷的完整文件树。缺项表示不更新该卷，空树可能删除其中的原有文件。",
  },
  BackendDispatch: {
    ...group("frame", {
      op: "选择命令、命令结果分块、实时卷、增量工作区或阶段通知。",
      name: "command 请求必须指定已注册的命令名称。",
      args: "执行模块传来的命令行参数，最多 256 项，每项最多 8192 个字符。SDK 解析并校验后才调用处理器。",
      path: "volume 请求使用卷内文件的逻辑绝对路径，workspace 请求使用含卷名的相对路径，如 output/report.txt。",
      method:
        "volume 操作包括 list、stat、read 等。workspace 使用 get 或 put 传输增量块。",
      offset: "目录请求中的条目偏移，或数据传输中的字节偏移。从 0 开始。",
      length: "分段读取希望获得的最大字节数。",
      size: "truncate 操作指定的目标文件字节数。",
      to: "rename 操作的目标逻辑路径。必须在同一挂载内。",
      data: "write 或 put 操作要写入的 Base64 字节内容。",
      file: "命令输入文件的 Base64 内容，解码后最多 2 MiB，必须是 UTF-8 文本。",
      details: "列目录时是否尝试补齐文件元数据。",
      stage:
        "增量工作区的阶段通知。execute 开始计算脚本时间，collect 开始计算回收时间。",
    }),
    frame:
      "来自执行模块的回调请求。按 op 选择字段，增量工作区启用后才支持 workspace 和 phase。",
    return:
      "异步返回命令结果、文件数据、卷操作结果或阶段确认。未知操作、未授权命令或不可用的卷会使调用失败。",
  },
  BackendExecution: {
    ...execution,
    ...ctor(
      "BackendExecution",
      { instanceId: snapshot.instanceId },
      "在句柄子类中设置可选的实例标识。",
    ),
  },
  "backend.ExecutionPipe": pipeNotes,
  "backends.ExecutionPipe": pipeNotes,
  "backend.executeProcess": executeProcessNotes,
  "backends.execute_process": executeProcessNotes,
  "backend.prepareGuest": prepareGuestNotes,
  "backends.prepare_guest": prepareGuestNotes,
  "backend.GuestExchange": {
    command: "SDK 构造的来宾准备命令，经受信传输交给 Linux shell。",
    payload: "写入命令标准输入的 ASCII 内容，探测命令传空字符串。",
    signal: "取消或准备超时时通知传输层停止来宾命令。",
    return: "命令返回的短状态文本。启动与传输错误应抛出异常。",
  },
  "backend.stageFiles": stageNotes,
  "backends.stage_files": stageNotes,
  "backend.collectFiles": collectNotes,
  "backends.collect_files": collectNotes,
  "backends.diagnose_backend": diagnosticNotes,
  "backend.diagnoseBackend": diagnosticNotes,
  "testing.checkVolumeContract": volumeCheck,
  "testing.check_volume_contract": volumeCheck,
  "testing.checkBackendContract": backendCheck,
  "testing.check_backend_contract": backendCheck,
  SandboxBackend: {
    ...backendMethods,
    volumeMode: backendVolumeMode,
    create:
      "创建后端。每次独立完成任务时传 run，按会话分配资源时传 open，二者只能选择一个。",
    "create.options": "后端名称、执行方式、能力声明和可选的共享清理函数。",
    ...group("create", factoryNotes),
    ...group("create.options", factoryNotes),
  },
  LocalBackendOptions: localOpt,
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
    ...backendMethods,
    runtimePaths,
    python,
    volumeMode: macVolumeMode,
    ...ctor(
      "MacOSSandboxBackend",
      {
        ...localOpt,
        ...group("opts", localOpt),
        opts: "默认以 webdav 按需读取只读服务卷，可显式选择 sync 或 fuse。",
      },
      "使用 macOS 的本地隔离环境。",
    ),
  },
  LinuxSandboxBackend: {
    ...backendMethods,
    ...ctor(
      "LinuxSandboxBackend",
      {
        volumeMode,
        opts: "默认以 fuse 访问符合条件的服务卷，也可选择 sync。",
        ...group("opts", { volumeMode }),
      },
      "用 Bubblewrap 建立本地 Linux 隔离环境。",
    ),
  },
  WSLBackend: {
    ...backendSpec,
    distribution,
    ...ctor(
      "WSLBackend",
      {
        distribution,
        volumeMode,
        opts: "WSL2 发行版和卷模式。默认选择系统默认发行版，服务卷使用 fuse。",
        ...group("opts", { distribution, volumeMode }),
      },
      "通过 wsl.exe 在 WSL2 内启动 Linux 执行模块，支持宿主命令和实时卷。",
    ),
  },
  ProjFSBackend: {
    ...backendSpec,
    volumeMode: projVolumeMode,
    python: winPython,
    ...ctor(
      "ProjFSBackend",
      {
        python: winPython,
        volumeMode: projVolumeMode,
        opts: "Windows 解释器和服务卷模式。省略时使用 projfs，sync 无需启用 ProjFS。",
        ...group("opts", { python: winPython, volumeMode: projVolumeMode }),
      },
      "在 Windows AppContainer 中启动进程，由系统 ProjFS 按需读取只读服务卷。拒绝注册宿主命令。",
    ),
  },
  WinFspBackend: {
    ...backendSpec,
    python: winPython,
    ...ctor(
      "WinFspBackend",
      {
        python: winPython,
        volumeMode,
        opts: "Windows 解释器和服务卷模式。默认 fuse，sync 不加载 WinFsp。",
        ...group("opts", { python: winPython, volumeMode }),
      },
      "使用 AppContainer 和 Job Object 启动 Windows 进程。默认使用 WinFsp 2.x，每个实时卷需要一个空闲盘符和目录符号链接权限。sync 不加载驱动。两种模式均不支持宿主命令。",
    ),
  },
  DockerSandboxBackend: {
    ...backendSpec,
    lifecycle: [
      'Literal["execution", "session"]',
      "execution 每次启动临时容器。session 仅在当前会话内复用干净的容器。",
    ],
    volumeMode: stagedMode,
    image,
    ...ctor(
      "DockerSandboxBackend",
      {
        image,
        lifecycle:
          "默认 execution。session 在同一会话的连续成功调用间复用容器，关闭时回收。",
        options: "容器生命周期设置。默认每次执行创建临时容器。",
        "options.lifecycle":
          "默认 execution。session 在同一会话的连续成功调用间复用容器，关闭时回收。",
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
    volumeMode: stagedMode,
    cli,
    template,
    ...ctor(
      "AgentEnvBackend",
      { template, cli },
      "通过 CLI 创建临时环境，使用同步卷传输，会话释放时删除环境。",
    ),
  },
  SyncBackend: {
    ...backendSpec,
    volumeMode: stagedMode,
    ...ctor(
      "SyncBackend",
      {
        execute: [
          "Callable[[SyncRequest], Awaitable[SyncResult]]",
          "受信的异步回调。每次调用负责把文件送入隔离环境、运行任务并清理，禁止在宿主直接执行脚本。",
        ],
        "execute.request": "经过权限过滤的字节快照与本次脚本参数。",
        "execute.signal": "收到取消信号后终止任务并回收资源。",
        "execute.return": "返回输出、退出状态及变更的路径。",
      },
      "适配已有的隔离执行服务。仅支持同步挂载。",
    ),
  },
  SyncRequest: {
    scope: "本次会话标识、最终环境变量、权限与资源上限。只交给受信适配器。",
    kind: "宿主允许的脚本语言。服务未实现时必须拒绝。",
    code: "内联源码。按文件运行时为空字符串。",
    entry: "按文件运行时的逻辑绝对路径，在 files 中查找脚本。",
    argv: "按原顺序传给脚本的参数，不做 shell 拼接。",
    cwd: "指定时用作脚本工作目录的逻辑绝对路径。",
    stdin: "传给脚本的标准输入文本。",
    timeout: "脚本执行时限，单位为秒。服务负责按时终止进程。",
    maxOutputBytes:
      "输出字节上限。默认两路共享，配置了独立错误流上限时仅限制标准输出。",
    files:
      "本次可见文件的绝对路径到原始字节映射。目录与挂载根为 None 或 null，零字节文件仍是字节数组。",
    writableMounts: "允许写入的挂载根。写入具体路径仍须满足权限和卷能力。",
  },
  SyncResult: {
    ...result,
    stdout: "服务返回的脚本标准输出，省略时为空字符串。",
    stderr: "服务返回的脚本标准错误，省略时为空字符串。",
    exitCode:
      "整数，范围 0 至 255。服务确认超时时使用 124，输出超限时使用非零值。",
    timedOut: "仅在服务确认任务已超时并终止后设为真，退出码须为 124。",
    files:
      "仅返回新建或更新的逻辑绝对路径。文件用原始字节，目录用 None 或 null。未返回的路径保持不变。",
    removed:
      "明确删除的逻辑绝对路径列表。删除目录须包含子项，不能与 files 重复。",
  },
  CloudBackendOptions: cloud,
  CubeBackendOptions: cube,
  E2BSandboxBackend: {
    openExisting:
      "仅取得本后端空闲池中匹配身份、版本和实例 ID 的句柄。未命中会报错，调用方负责关闭句柄。",
    "openExisting.scope": "受信宿主提供的会话上下文。",
    "openExisting.instanceId": "已知的云实例标识。",
    "openExisting.signal": "已取消的请求不会取出实例。",
    ...backendSpec,
    ...ctor(
      "E2BSandboxBackend",
      { ...cloud, options: "实例模板、凭证与池设置。卷模式默认为 sync。" },
      "为每个活动会话独占租用一台云实例。",
    ),
  },
  CubeSandboxBackend: {
    openExisting:
      "仅取得本后端空闲池中匹配身份、版本和实例 ID 的句柄。未命中会报错，调用方负责关闭句柄。",
    "openExisting.scope": "受信宿主提供的会话上下文。",
    "openExisting.instanceId": "已知的云实例标识。",
    "openExisting.signal": "已取消的请求不会取出实例。",
    ...backendSpec,
    ...ctor(
      "CubeSandboxBackend",
      {
        ...cube,
        options:
          "在 CloudBackendOptions 上补充控制面和来宾地址，卷模式默认为 fuse。",
      },
      "通过兼容 E2B 的控制面申请实例。",
    ),
  },
  CloudVM: {
    sandboxId:
      "云平台返回的实例编号，通常用作 BackendExecution 的 instanceId。",
    setTimeout: "续设云实例的存活时间。完成后无需使用返回值。",
    "setTimeout.ms": "新的存活时间，单位为毫秒。与脚本超时的秒数区分。",
    kill: "销毁整台云实例，完成表示已向云平台执行回收。",
    commands:
      "云平台的远程命令接口。用于检查环境、按需安装执行模块和执行脚本。",
    "commands.run":
      "异步在来宾中启动准备命令或执行模块，返回可写入、等待与终止的进程句柄。",
    "commands.run.cmd":
      "SDK 生成的准备或启动命令。脚本代码随后通过标准输入传递。",
    "commands.run.opts":
      "交互式运行命令需要的后台执行、流处理、用户和超时选项。",
    ...group("commands.run.opts", {
      background: "固定为 true，启动后立即获得进程句柄。",
      stdin: "固定为 true，允许发送安装数据、执行帧和回调结果。",
      retainOutput: "固定为 false，输出由回调消费。",
      user: "运行该命令的来宾用户，内置实现传 root。",
      timeoutMs:
        "命令超时毫秒数。准备命令使用 120 秒，执行请求包含脚本、传输和清理时间。",
      onStdout:
        "准备时接收短状态文本。执行时按行组装 JSON 消息，并按需响应宿主请求。",
      "onStdout.s":
        "本次标准输出片段。一个片段可能有多条消息，也可能只有半条。",
      "onStdout.return": "处理完片段后完成，返回值不参与协议。",
    }),
    "commands.run.return": "本次远程命令的句柄。其生命周期短于云实例本身。",
    ...group("commands.run.return", {
      sendStdin: "把安装数据或协议数据写入远程进程的标准输入并等待写入完成。",
      "sendStdin.data":
        "上传时为不超过 64 KiB 的 Base64 片段，脚本执行时为带换行符的 JSON 帧。",
      wait: "等待远程命令结束。最终执行结果来自标准输出的协议帧。",
      kill: "请求停止这条命令，布尔值由云平台返回。回收整台实例需调用外层 kill。",
    }),
  },
});

const executorCode =
  "应用从原工具参数中提取的非空脚本文本，例如 bash 的 command。";
const executorId =
  "宿主提供的调用编号，在同一个会话中必须唯一。省略时由 SDK 生成。";
Object.assign(common, {
  RuntimeExecutor: {
    code: executorCode,
    context: "宿主可选的调用上下文，只转发调用编号和取消信号。",
    "context.callId": executorId,
    "context.signal": signal,
    return:
      "沙箱的完整执行结果。工具自行决定如何处理退出码以及返回给模型的内容。",
    execute: "异步调用绑定的运行时，返回完整执行结果。工具自行处理非零退出码。",
    "execute.code": executorCode,
    "execute.callId": executorId,
    "execute.cancelEvent":
      "事件置位时取消排队或执行中的任务。预先置位时不会入队，调用方收到 CancelledError。",
  },
  VolumeFileNotFoundError: {
    message:
      "异常携带的文件名或路径提示。用 instanceof VolumeFileNotFoundError 区分缺失文件与权限等其他错误。",
    name: "继承自 Error 的异常名称，不应仅靠该字符串判断异常类别。",
    stack: "运行环境提供的调用栈，可用于宿主诊断。",
    cause: "可选的原始错误，由构造时传入的错误选项决定。",
  },
});
const events = {
  op: "事件名称，用于区分会话、实例、执行和工作区传输事件。",
  backend: "发出事件的会话所用后端名称。",
  sandboxId: snapshot.sandboxId,
  instanceId: "instance.open 记录的后端实例号。具体后端可能不提供。",
  kind: "execution.start 中要运行的语言名称。",
  callId: "execution.start 和 execution.end 中用于关联同一次执行的编号。",
  status:
    "execution.end 中的最终状态，可取 succeeded、failed、cancelled 或 timed_out。",
  elapsedMs: "从提交到结束的毫秒数，包含启动钩子和排队耗时，不含结束钩子。",
};
const hooks = {
  onSessionInvalidated: "会话失效时立即通知宿主断开旧连接。",
  onBeforeExecute: "执行队列内依次等待每个准备钩子。异常直接阻止本次运行。",
  onWorkspaceTransfer:
    "增量工作区收到执行终态后报告文件字节数，不包含协议封装。",
  onInstancePool: "在管理器进程报告分配、租用、续期、释放与回收。",
  onEvent: "接收全部事件。与专用钩子同时存在时先调用本钩子。",
  onSessionOpen: "会话已登记。此时可能还没有分配计算资源。",
  onSessionClose: "会话已从活动列表移除，包括预启动失败后的清理。",
  onInstanceOpen: "首次打开后端执行句柄时调用。复用同一句柄不会再次触发。",
  onExecutionStart: "一次脚本请求进入队列。此时脚本可能还未运行。",
  onExecutionEnd: "一次执行结束，包含成功、失败、超时和取消。",
};
const loggerPlugin = {
  logger: "应用提供的日志对象，需支持同步 info(message) 方法。",
  "logger.info": "写入一条 JSON 格式的事件日志。",
  "logger.info.message":
    "单条 JSON 文本。字段统一使用 sandboxId、callId 等驼峰名称。",
  return: "只实现通用事件钩子的日志插件。将它放入 plugins 后才开始记录。",
};
Object.assign(common, {
  SandboxPlugin: {
    "onBeforeExecute.scope": "含当前合并环境变量的只读会话上下文。",
    "onBeforeExecute.signal": "执行取消或超过时限时触发。",
    "onBeforeExecute.return": "本次执行临时使用的资源。",
    name: "可选的插件名称，供宿主识别。分发顺序只取决于配置顺序。",
    ...hooks,
    ...Object.fromEntries(
      Object.entries(hooks).map(([name, description]) => [
        name + ".event",
        "只读事件。" + description,
      ]),
    ),
  },
  SandboxEvent: {
    value: "生命周期事件的联合类型。按 op 区分，再访问该事件独有的字段。",
  },
  ExecutionResources: {
    env: "仅本次调用及其命令可见的变量。按插件顺序合并，后者优先。",
    commands: "仅本次调用有效的命令，名称不得重复。",
    mounts: "仅本次调用可见的只读挂载。与已有挂载冲突时拒绝执行。",
  },
  SessionInvalidatedEvent: {
    ...events,
    reason:
      "身份变更 identity_changed、配置变更 configuration_changed、权限撤销 permission_revoked、过期 instance_expired、回收 instance_reclaimed 或断连 connection_lost。",
  },
  WorkspaceSyncResult: {
    status: "暂存待提交、已提交、已丢弃、提交失败或执行策略跳过。",
    complete: "仅当已接受的暂存修改全部写回时为真。",
    written: "已创建或写入的逻辑路径，包含目录。",
    deleted: "已移除的逻辑路径，包含目录。",
    pending: "已经识别但尚未全部应用的变更路径。失败时可能仅有部分信息。",
    conflicts: "出现版本不一致或别名冲突的逻辑路径。",
    unknown: "底层结果无法通过当前状态核对的路径。再次提交会停止，还需由宿主复核。",
    sentBytes: "增量工作区实际发出的正文大小，其他模式为零。",
    receivedBytes: "增量工作区实际接收的正文大小，其他模式为零。",
  },
  SessionOpenEvent: events,
  SessionCloseEvent: events,
  InstanceOpenEvent: events,
  WorkspaceTransferEvent: {
    ...events,
    sentBytes: "从 SDK 向执行模块发送的文件正文总字节数。",
    receivedBytes: "从执行模块收回的变化文件正文总字节数。",
  },
  InstancePoolEvent: {
    ...events,
    action:
      "分配 allocate、租用 acquire、续期 renew、释放 release、退役 retire 或清理失败 cleanup_failed。",
    leases: "事件发生时该实例上持有的租约数量。",
  },
  InstanceManager: {
    ...ctor(
      "InstanceManager",
      {
        backend: "专用于管理器的双向执行后端。云后端应关闭自带空闲池。",
        socketPath: "受信进程共享的套接字路径，父目录限当前用户访问。",
        maxInstances: "同时保留的实例总数上限，默认 4。",
        maxLeases: "每个实例可并发的同身份租约数，默认 1。",
        idleSeconds:
          "释放最后一个租约后保留实例的秒数。默认 30，0 表示立即回收。",
        leaseSeconds: "连接心跳的有效秒数，默认 30，取值 3 到 600。",
        plugins: "仅在管理器进程接收池事件的插件，按声明顺序回调。",
      },
      "创建独立实例管理器，调用 start 开始接受连接。",
    ),
    status: "查询实例编号、租约数量与退役状态，不返回身份键。",
    start: "获取进程锁，核对上次异常退出留下的云实例并开始监听。",
    revoke: "断开指定身份的当前及更早版本，后续请求需要更高版本。",
    "revoke.identity": "要撤销的受信身份与授权版本。",
    close: "停止接收租约，取消正在进行的调用并回收实例。",
  },
  ManagedBackend: {
    "status.return.instanceId": "执行后端分配的实例编号。",
    "status.return.leases": "当前持有的租约数量。",
    "status.return.retired": "实例是否已停止接受新任务。",
    ...backendSpec,
    volumeMode: [
      'Literal["sync", "fuse", "webdav"]',
      "与管理器一致的服务卷模式。默认 sync，按需选择 fuse 或 webdav。",
    ],
    open: ["执行句柄", "为会话申请租约。收到中断后，该句柄不能再次提交脚本。"],
    ...ctor(
      "ManagedBackend",
      {
        socketPath: "管理器的私有 Unix 套接字路径。",
        volumeMode: "与管理器执行端一致的服务卷模式，默认 sync。",
      },
      "创建管理器客户端，首次申请计算实例时建立连接。",
    ),
    status: "查询实例编号、租用数量与退役状态，查询本身不申请实例。",
  },
  ExecutionStartEvent: events,
  ExecutionEndEvent: events,
  opentelemetry_plugin: {
    return:
      "复用宿主 OpenTelemetry 提供方，记录执行跨度、时长和工作区传输字节。",
  },
  openTelemetryPlugin: {
    return:
      "复用宿主 OpenTelemetry 提供方，记录执行跨度、时长和工作区传输字节。",
  },
  logger_plugin: loggerPlugin,
  loggerPlugin,
});
const tsNotes = {
  SandboxIdentity: {
    key: "必填的非空白 Unicode 字符串。按原始拼写区分隔离范围。",
  },
  BackendReply: {
    stdout: "脚本标准输出。省略时使用空字符串，按 UTF-8 字节计数。",
    stderr: "脚本标准错误。省略时使用空字符串，默认和标准输出共用限额。",
    exitCode: "执行模块报告的退出状态，0 代表成功。不能省略该字段。",
  },

  SandboxConfig: {
    backend:
      "按受信配置异步创建对应后端。云后端从 api_key_file 指定的文件读取凭证。",
  },
  SandboxBackend: {
    open: "打开当前会话的执行句柄。返回 BackendExecution 句柄，按会话处理执行、取消和回收。",
  },
  Sandbox: {
    spawn:
      "异步打开独立的会话和执行队列。结束时调用会话的 close 或使用 await using。",
  },
  CubeBackendOptions: {
    sandboxUrl:
      "来宾服务地址，必填。使用独立的来宾入口和访问令牌，不能带查询串或片段。",
  },
  HttpVolume: {
    "read.maxBytes":
      "读取此 URL 时允许返回的最大字节数。必须传入，超限时读取失败。",
  },
  ...Object.fromEntries(
    [
      "WSLBackend",
      "ProjFSBackend",
      "WinFspBackend",
      "LinuxSandboxBackend",
      "MacOSSandboxBackend",
      "DockerSandboxBackend",
      "AgentEnvBackend",
      "MicroVMBackend",
      "E2BSandboxBackend",
      "CubeSandboxBackend",
    ].map((k) => [
      k,
      {
        open: "创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。",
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
        : name === "__call__"
          ? "execute"
          : name === "listdir"
            ? "listDir"
            : name === "iterdir"
              ? "iterDir"
              : name.replace(/_([a-z])/g, (_, ch) => ch.toUpperCase()),
    )
    .join(".");
}
export function explain(language, symbol, path, member) {
  const py = language === "python";
  const key =
    py || path.startsWith("constructor.data.lifecycle.")
      ? canonical(path)
      : path;
  const lookup = (table) =>
    table?.[symbol] && Object.hasOwn(table[symbol], key)
      ? table[symbol][key]
      : undefined;
  const note = (!py ? lookup(tsNotes) : undefined) ?? lookup(common);
  const [fallback, description] = Array.isArray(note)
    ? note
    : [undefined, note];
  // Inherited Python mode attributes get their accepted values from each backend.
  const type =
    py && key === "volumeMode" && member.origin && member.inferred
      ? fallback
      : member.type || (py ? fallback : undefined);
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
