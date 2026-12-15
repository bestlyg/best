# Runner 协议 {#runner-协议版本-1}

Python 和 TypeScript 的内置后端复用同一份 Rust 程序 `best-sandbox-runner`。一次脚本调用启动一次 Runner，进程退出后由宿主保存会话状态。自定义后端实现的是执行句柄，可以在句柄内把请求转换为其他传输格式。

内置运行时接收以换行分隔的 JSON。TypeScript 的 `Frame` 和 `Reply` 描述执行请求和结果。下面列出同步执行的最小示意请求，内置后端还会补充受信的 `backend` 等运行参数。

[WSL2](../backend/wsl) 使用 Linux 请求帧，SDK 通过 `wsl.exe` 调用发行版中的 `/usr/local/bin/best-sandbox-runner --wsl2`。宿主事件仍标记为 `wsl`。原生 [ProjFS](../backend/projfs) 和 [WinFsp](../backend/winfsp) 分别使用 `backend = "projfs"` 和 `backend = "winfsp"`，只接受卷回调。Windows 后端在取消时都会先关闭标准输入，让 Runner 中断任务并释放资源。

## 构建和自检

本机 wheel 和 Node 包按平台提供可执行文件。使用源码时，在仓库根目录用 Rust 1.83 以上工具链构建。运行 `--version` 无需启动沙箱。

```sh
cargo build --release --locked --manifest-path runtime/Cargo.toml
runtime/target/release/best-sandbox-runner --version
```

使用 MicroVM、AgentENV、E2B 或 Cube 时，先在目标 Linux 上安装与 SDK 同版本的 Runner，也可从匹配目标架构及系统库版本的构建机复制二进制。下面的命令在 Linux 源码目录中执行。

```sh
cargo install --path runtime --locked
command -v best-sandbox-runner
best-sandbox-runner --version
command -v bwrap
```

确保实际执行远程命令的非交互进程也能在 `PATH` 中找到程序。`cargo install` 默认安装在 `$HOME/.cargo/bin`。按需安装 Bash、Python 或 Node.js，使用实时卷时另需 libfuse 2。用[实机探针](../testing#在指定后端运行)确认执行和文件回写。远端不再接收宿主上传的 Python Runner 脚本。

## 版本与语言

| `protocol` | `kind` | 执行方式 |
|---|---|---|
| 1 | `bash` | `/bin/bash --noprofile --norc -s` |
| 1 | `python` | Python 3 隔离模式，使用 `-I -B -` |
| 2 | `js` | `node --no-global-search-paths --input-type=module -` |
| 3 | `ts` | `node --no-global-search-paths --experimental-strip-types --input-type=module-typescript -` |
| 4 | `bash`、`python`、`js`、`ts` | [按文件执行](./execution#按文件执行)，由 `entry` 指定已挂载的文件 |

协议 1 至 3 使用标准输入传入源码。协议 4 将 `code` 置为空字符串，新增 `entry` 字段，解释器的标准输入为空。自定义后端应校验版本和语言组合，拒绝所有未知组合。解释器由执行端解析，请勿从模型参数中读取命令行或解释器路径。

## 请求帧

```json
{
  "protocol": 1,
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

运行同一段已保存的 Bash 脚本时，将上面的 `protocol` 改为 `4`，保留 `kind: "bash"`，设置 `code: ""` 和 `entry: "/workspace/main.sh"`。`trees.workspace` 中需要有 `main.sh` 的 Base64 文件正文。实时卷入口由已授权的 `live` 回调提供。Runner 拒绝越界路径、未知挂载、同步视图中不存在的文件和不匹配的后缀。路径作为单个参数传入，不能拼接成 shell 命令。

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

## macOS 只读卷

macOS 传输在使用 [WebDAV](../volumes/webdav) 且存在实时卷时附加 `webdav: true`。此时 `live` 只包含只读服务卷，和 `writable` 不相交。Runner 用 `list`（附带 `details: true`）获取可见的文件名和可选的大小，再通过 `stat` 和分块 `read` 获取选中文件。临时 WebDAV URL 和 Cookie 由 Runner 管理。macOS 未设置此标志的实时卷沿用 FUSE 协议。

## Windows 只读卷

Windows 的 `projfs` 请求不带 WebDAV 标志。每个 `live` 根必须是只读服务卷，`trees` 对应项为空。Runner 通过 `list` 逐级核对 Windows 文件名，目录枚举时请求 `details: true`，打开文件后通过 `stat` 和分块 `read` 按需提供内容。若 `live` 为空则不加载 ProjFS。

## 宿主回调

脚本运行期间，回调帧使用 `op: "command"` 或 `op: "volume"`。命令携带名称和参数列表，卷请求携带方法与逻辑路径。宿主校验后回复 `value`，失败时回复 `error`。共享运行时用锁把请求和响应配对。每条通道只能同时处理一次回调，回调中应避免递归等待同一 Session 的下一条命令。

例如脚本执行 `job_label summary`，Runner 在标准输出发送一行，宿主用 `dispatch` 把请求交给已注册的处理器，再通过标准输入回复一行。这里展示一次成功调用，要求 `commands` 已包含 `job_label`。

```jsonl
{"op":"command","name":"job_label","args":["summary"]}
{"value":{"stdout":"report-1\n","stderr":"","exitCode":0}}
```

自定义句柄内直接调用 `dispatch` 时使用请求对象，返回值由传输层包装。把调试日志发往独立日志通道，以免日志被解析成回调或最终结果。

## 区分脚本错误和传输失败

| 情况 | 处理方式 |
|---|---|
| 脚本退出且 `exitCode` 非零 | 返回执行结果和标准错误，跳过同步卷回写 |
| 收到未知协议版本或损坏的帧 | 终止本次通信并报告后端错误，避免把部分结果作为成功返回 |
| 超时或上层取消 | 停止底层工作，等待资源回收，记录已确认完成的副作用 |
| 同步回写遇到文件冲突 | 重新读取卷并核对差异。已提交的文件可能保留 |

第一次实现可先运行[自定义后端的回显示例](../backend/custom)，再加入文件传输与命令回调。同步写回和实时访问的差异见 [Sync](../volumes/sync) 与 [FUSE](../volumes/fuse)。
