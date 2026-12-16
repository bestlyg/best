<script setup>
import DecisionDiagram from "../.vitepress/theme/DecisionDiagram.vue"
</script>

# Runner 协议

Python 和 TypeScript 的内置后端复用同一份 Rust 程序 `best-sandbox-runner`。一次脚本调用启动一次 Runner，进程退出后由宿主保存会话状态。自定义后端实现的是执行句柄，可以在句柄内把请求转换为其他传输格式。

内置运行时接收以换行分隔的 JSON。TypeScript 的 `RunnerFrame` 和 `RunnerReply` 描述执行请求和结果。下面列出同步执行的最小示意请求，内置后端还会补充受信的 `backend` 等运行参数。

[WSL2](../backend/wsl) 使用 Linux 请求帧，SDK 通过 `wsl.exe` 调用发行版中的 `/usr/local/bin/best-sandbox-runner --wsl2`。宿主事件仍标记为 `wsl`。原生 [ProjFS](../backend/projfs) 和 [WinFsp](../backend/winfsp) 分别使用 `backend = "projfs"` 和 `backend = "winfsp"`，只接受卷回调。Windows 后端在取消时都会先关闭标准输入，让 Runner 中断任务并释放资源。

## 构建和自检

本机 wheel 和 Node 包按平台提供可执行文件。使用源码时，在仓库根目录用 Rust 1.83 以上工具链构建。运行 `--version` 无需启动沙箱。

```sh
cargo build --release --locked --manifest-path runtime/Cargo.toml
runtime/target/release/best-sandbox-runner --version
```

## 远程 Runner 自动部署 {#guest-setup}

[Cube](../backend/cube)、[E2B](../backend/e2b)、[MicroVM](../backend/microvm) 和 [AgentENV](../backend/agentenv) 使用相同的准备流程。**可以使用没有预装 Runner 的 Linux 环境。** Cube、E2B 和 AgentENV 仍需指定现有模板，MicroVM 连接已有 SSH 主机。SDK 仅在当前实例内准备程序，原模板和系统安装保持不变。

默认情况下，构造后端和调用 `Sandbox.create` 只保存配置。首次执行脚本时，`backend.open` 申请或复用实例，之后执行下列步骤。需要在任务开始时发现问题，可在 `spawn` 指定 `defer_compute=False` 或 `deferCompute: false`。

<DecisionDiagram
  title="远端需要上传 Runner 吗？"
  :steps="[
    ['Linux、Bash、bwrap 可用？', '否', '中止，检查系统依赖', '是'],
    ['预装版本匹配？', '是', '使用预装程序', '否'],
    ['SDK 有目标架构的程序？', '否', '中止，补齐宿主包', '是'],
    ['缓存摘要和版本匹配？', '是', '复用缓存文件', '否'],
    ['上传后校验通过？', '否', '中止，清理临时文件', '是'],
  ]"
  end="安装并使用新程序"
/>

预装、缓存和上传三条路径都能为本次句柄提供可执行文件。准备失败时，SDK 不会发送业务脚本。

1. **检查环境**　通过受信通道运行固定的准备脚本，检查 Linux、Bash 和 Bubblewrap。若非交互 `PATH` 中的 `best-sandbox-runner --version` 与宿主 SDK 版本一致，直接使用。
2. **查找缓存**　缺少程序或版本不同时，根据来宾的 `uname -m` 选择 Linux x64 或 ARM64 二进制。SDK 计算 SHA-256，在远端账户的 `$HOME/.best-sandbox-runners/` 检查同摘要文件。文件内容和版本均匹配时跳过上传。
3. **传输与校验**　SDK 从宿主包传输程序，来宾无需联网。来宾写入私有临时文件，核对 SHA-256 后授予执行权限，运行 `--version`，最后在同一目录原子改名。校验失败会中止准备，受损缓存可在下次打开时重建。
4. **执行脚本**　准备成功后才把执行请求交给 Runner。后续脚本各自启动进程，复用同一个程序文件。复用 VM 可保留缓存，销毁 VM 后缓存随之消失。长期使用的 SSH 主机由部署方清理已停用版本的缓存。

| 接入方式 | 传输途径 | 准备失败时 |
|---|---|---|
| Cube、E2B | 使用来宾命令通道分块传递 Base64，每块最多 64 KiB。Cube 先验证私有入口和流量令牌 | 请求销毁实例并释放本地容量，不放回空闲池 |
| MicroVM | 通过已校验主机密钥的 SSH 会话写入标准输入 | 关闭传输，不销毁外部 VM |
| AgentENV | 使用 `aenv upload` 上传临时文件，再用 `aenv exec` 安装 | 请求删除本次分配的环境 |

### 部署前提和排错

- 准备脚本需要 `/bin/sh`。自动上传还需要可写且允许执行的用户主目录、GNU Coreutils（包括 `stat`、`sha256sum`、`head`、`base64`、`mv`）及匹配的 Linux 动态库。缓存目录必须属于执行账户，权限为 `0700`。只读环境可提前把匹配版本安装到可信 `PATH`。
- SDK 不安装操作系统软件包。模板要提供 `/bin/bash`、`bwrap` 和所需解释器，并允许所需的命名空间。实际挂载 [FUSE](../volumes/fuse) 时还需要设备、libfuse 2 和卸载工具。只使用同步卷时无需 FUSE。环境检查成功后，仍应运行目标语言和真实挂载的[后端探针](../testing#在指定后端运行)。
- `Missing linux-… Runner` 表示宿主包缺少目标程序。从源码运行时先[构建来宾程序](../release#guest-binaries)。`home` 表示需要核对缓存目录，`checksum` 表示上传内容不匹配，`executable` 表示程序无法执行或版本不符。排查架构、动态库、挂载权限以及 SDK 与 Runner 的版本。
- 准备有独立的 120 秒时限，脚本执行预算从准备完成后开始计算。中断后请核对资源回收状态。SDK 不会自动重放业务脚本。

### 预装到自管模板

希望减少新实例首次执行的传输量时，可在目标 Linux 上安装同版本 Runner，也可从匹配架构和系统库的构建机复制二进制。下面的命令在 Linux 源码目录中执行。

```sh
cargo install --path runtime --locked
command -v best-sandbox-runner
best-sandbox-runner --version
command -v bwrap
```

确保实际执行远程命令的非交互进程也能在 `PATH` 中找到程序。`cargo install` 默认安装在 `$HOME/.cargo/bin`。按需安装 Bash、Python 或 Node.js，使用实时卷时另需 libfuse 2。用[实机探针](../testing#在指定后端运行)确认执行和文件回写。

## 版本与语言

所有请求都使用 `protocol: 7`。`kind` 选择解释器，`entry` 决定从文件还是标准输入读取脚本。Runner 会在创建执行目录之前检查版本与运行时。

| `kind` | 内联脚本的执行方式 |
|---|---|
| `bash` | Bash 跳过启动配置，使用 `--noprofile --norc -s` |
| `python` | Python 3 隔离模式，使用 `-I -B -` |
| `js` | Node.js ES 模块，使用 `--input-type=module` |
| `ts` | Node.js 擦除类型，使用 `--experimental-strip-types --input-type=module-typescript` |

运行内联脚本时，省略 `entry` 并用 `code` 传入源码。[按文件执行](./execution#按文件执行)时，`entry` 必须指向可读的挂载文件，`kind` 与后缀匹配，`code` 为空字符串。解释器由执行端解析，请勿从模型参数中读取命令行或解释器路径。

提供 `stdin` 时，内联脚本改为通过解释器的命令参数传入，标准输入留给脚本。文件入口使用真实文件路径。可用 `argv` 传递字面参数数组，用 `cwd` 指定挂载内的工作目录。

## 请求帧

```json
{
  "protocol": 7,
  "kind": "bash",
  "code": "cat \"$INPUT_FILE\" > workspace/result",
  "env": { "INPUT_FILE": "input/value" },
  "trees": { "input": { "value": "NDI=" }, "workspace": {} },
  "writable": ["workspace"],
  "denyWrite": [],
  "commands": [],
  "live": [],
  "timeout": 30,
  "maxOutput": 65536
}
```

运行同一段已保存的 Bash 脚本时，保留 `kind: "bash"`，设置 `code: ""` 和 `entry: "/workspace/main.sh"`。`trees.workspace` 中需要有 `main.sh` 的 Base64 文件正文。实时卷入口由已授权的 `live` 回调提供。Runner 拒绝越界路径、未知挂载、同步视图中不存在的文件和不匹配的后缀。路径作为单个参数传入，不能拼接成 shell 命令。

`env` 是可选的字符串映射，携带本次调用合并后的[环境变量](./environment)。缺省时没有额外变量。自定义后端应把它交给当前执行的子进程，不能写入宿主全局环境或复用实例的持久配置。命令回调只传名称和参数，宿主从本次调用的上下文读取变量。

`trees` 的第一层键为不带斜线的挂载名。卷内文件名使用相对路径，内容使用 Base64，目录使用 `null`。`live` 指出通过回调访问的卷。`timeout` 单位为秒，`maxOutput` 单位为字节。SDK 保留调用身份和源文件版本，运行时只接收本次任务所需的数据。

## 执行结果

```json
{
  "result": {
    "stdout": "",
    "stderr": "",
    "exitCode": 0,
    "trees": { "workspace": { "result": "NDI=" } }
  }
}
```

进程传输使用外层 `result`，自定义句柄的 `run` 方法直接返回内层对象。返回的卷必须包含完整的新视图，缺少的文件可能被视为删除。省略整个卷表示保持原样。协议不保证多文件事务。

## 目录分页和文件分块

协议 7 的实时卷列举请求使用条目偏移 `offset`，从 0 开始。下例中第一页返回一个子目录和一个空文件，下一次从第 2 项继续。

```json
{"op":"volume","method":"list","path":"/assets/","offset":0}
{"value":{"entries":[{"name":"reports","type":"directory"},{"name":"empty","type":"file","size":0}],"next":2}}
{"op":"volume","method":"list","path":"/assets/","offset":2}
{"value":{"entries":[{"name":"data.csv","type":"file"}],"next":null}}
```

`next` 等于当前偏移加本页项数，末页用 `null`。空页不能携带继续游标。名称不含斜线，缺失的 `size` 表示未知。请求指定 `details: true` 时，宿主尝试补齐文件元数据，不会为了列目录主动调用默认的整文件读取。版本标记只在宿主使用。

`limits` 在协议中使用 camelCase。Runner 根据 `directoryPageEntries` 和 `volumeEntries` 校验页长及位置，通过 `runnerCacheBytes` 和 `cacheTtlMs` 控制只读 FUSE 索引。实时卷的 `read` 使用字节偏移及长度，返回 Base64。分块上限取 `ioChunkBytes` 和 `ioInflightBytes` 的较小值。SDK 另行检查总调用次数、在途占用和共享预算，详见[缓存与 I/O 限制](../volumes/budgets)。

## macOS 只读卷

macOS 传输在使用 [WebDAV](../volumes/webdav) 且存在实时卷时附加 `webdav: true`。此时 `live` 只包含只读服务卷，和 `writable` 不相交。Runner 用 `list`（附带 `details: true`）获取可见的文件名和可选的大小，再通过 `stat` 和分块 `read` 获取选中文件。临时 WebDAV URL 和 Cookie 由 Runner 管理。macOS 未设置此标志的实时卷沿用 FUSE 协议。

## Windows 只读卷

Windows 的 `projfs` 请求不带 WebDAV 标志。每个 `live` 根必须是只读服务卷，`trees` 对应项为空。Runner 通过 `list` 逐级核对 Windows 文件名，目录枚举时请求 `details: true`，打开文件后通过 `stat` 和分块 `read` 按需提供内容。若 `live` 为空则不加载 ProjFS。

## 增量传输

设置 `workspaceCache` 后，`trees.workspace` 以十进制字节数、连字符和小写 SHA-256 十六进制摘要标识普通文件。目录仍用 null。Runner 在受限进程外校验缓存，向 SDK 发送 `op: "workspace"`、`method: "get"`、相对路径 `path`、`offset` 和 `length` 获取缺失内容。回复的 value 为 Base64。写回时使用 `method: "put"` 和 `data`，逐块等待 true。空文件不需要分块。单块最多 1 MiB。

执行结束后的树必须完整。宿主在收到终态后核对每个变化文件的大小与摘要，再决定是否发布。会话关闭时用 `purgeCache` 请求删除专属缓存。缓存键只在受信的 Runner 通道中传递，禁止复用其他会话的标识。

## 宿主回调

脚本运行期间，回调帧使用 `op: "command"` 或 `op: "volume"`。命令携带名称和参数列表，卷请求携带方法与逻辑路径。宿主校验后回复 `value`，失败时回复 `error`。共享运行时用锁把请求和响应配对。每条通道只能同时处理一次回调，回调中应避免递归等待同一 Session 的下一条命令。

例如脚本执行 `job_label --suffix summary`。Runner 将命令名和参数写入一行请求，宿主用 `dispatch` 找到已注册的 [Command](../plugins/command)。`args` 仅用于内部传输。SDK 先解析已声明的位置参数和命名选项，再用 Pydantic 或 Zod 校验。处理器收到包含 `suffix` 的对象。输出校验成功后宿主通过标准输入回复一行。

```jsonl
{"op":"command","name":"job_label","args":["--suffix","summary"]}
{"value":{"stdout":"report-1-summary\n","stderr":"","exitCode":0}}
```

自定义句柄内直接调用 `dispatch` 时使用请求对象，返回值由传输层包装。把调试日志发往独立日志通道，以免日志被解析成回调或最终结果。

## 区分脚本错误和传输失败

| 情况 | 处理方式 |
|---|---|
| 脚本退出且 `exitCode` 非零 | 返回执行结果和标准错误，默认跳过暂存卷回写，其他策略见[工作区](./workspace) |
| 收到未知协议版本或损坏的帧 | 终止本次通信并报告后端错误，避免把部分结果作为成功返回 |
| 超时或上层取消 | 停止底层工作，等待资源回收，记录已确认完成的副作用 |
| 同步回写遇到文件冲突 | 重新读取卷并核对差异。已提交的文件可能保留 |

第一次实现可先运行[自定义后端的回显示例](../backend/custom)，再加入文件传输与命令回调。同步写回和实时访问的差异见 [Sync](../volumes/sync) 与 [FUSE](../volumes/fuse)。

## 代理传输 {#relay}

[独立管理器](../backend/pool#manager)每个租约使用一条有序双向字节流。管理器通道和 Runner 的换行 JSON 分别处理。管理器使用 4 字节大端长度和 UTF-8 JSON，长度为零表示心跳，单条消息上限 64 MiB。SDK 分段发送，单段最多 256 KiB。读取方依据长度组装数据，不能假设一次读取正好收到整条消息。

受信代理可以通过有界的二进制消息转发字节流。每个租约的读写方向独立推进，写入端等待流量控制，任一方向断开时关闭另一方向。授权过期时取消调用并关闭连接，避免重试未知终态。不同租约可并行，单个会话的脚本仍然串行。使用自定义接入协议时，优先实现公开的 [Backend 接口](../backend/custom)。

仓库的 `integration/test_relay.py` 用回环 WebSocket 和一次性测试凭据验证分块、并发、回调和中断。该测试假设两端都是受信进程。生产接入由服务端鉴权、选择租约身份并构造授权范围，未经验证的客户端不得直接提交协议帧。

## 增量模式的阶段通知

Runner 在启动脚本前发送 `{"op":"phase","stage":"execute"}`，在脚本退出后发送 `{"op":"phase","stage":"collect"}`。SDK 重设计时器并回复 `{"value":true}`。脚本阶段由 Runner 执行超时控制，宿主另留 10 秒用于终止进程和接收阶段通知。文件准备、回收各自使用[传输时限](./execution#文件传输与执行时限)。自定义后端负责落实收到的脚本时限并区分完整终态与断连。

命令的文件内容与标准输出、标准错误及退出码分别传递。三项正文的 UTF-8 长度合计超过 256 KiB 时，宿主先返回 `exitCode` 和长度数组 `bytes`，顺序为标准输出、标准错误和可选文件。没有文件时数组只有两项，空文件的第三项为 0。Runner 用 `commandChunk` 从偏移 0 开始顺序请求拼接后的字节，每块最多 256 KiB，收齐后按长度分别解码。文件写入成功后才向脚本报告成功摘要。Linux 上的命令客户端通过本轮私有命名管道访问 Runner，macOS 上使用受 Seatbelt 限制的本轮套接字。
