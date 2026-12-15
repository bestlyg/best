---
outline: 2
pageClass: api-reference
---

# Python API 参考

`best-sandbox 0.3.0` · Python 3.11 及以上 · [TypeScript API](./typescript) · [符号索引](#符号索引) · [运行完整示例](../guide#生成一份报告)

用 `uv add /path/to/dist/best_sandbox-0.3.0-py3-none-any.whl` [安装本地 wheel](../release#使用本地发行包)，导入名为 `best_sandbox`。下面的程序在独立工作区读回一段文字，无需启动计算实例。

```python
import asyncio
from best_sandbox import Sandbox

async def main():
    box = Sandbox.create()
    try:
        async with box.spawn() as session:
            await session.write_file("/workspace/message", "hello")
            print(await session.read_file("/workspace/message"))
    finally:
        await box.close()

asyncio.run(main())
```

本页覆盖根包 `__all__`、公开子模块中自行定义的 API 和三个可选框架入口。代码块保留源码签名、装饰器、字段默认值和文档字符串，`...` 省略函数实现。未标注返回类型的方法在中文说明中补充行为。子类继承的成员见对应基类，`@dataclass` 按字段顺序生成构造参数。源码链接指向 GitHub 上的定义。

## 符号索引

- **入口与会话**　[Sandbox](#sandbox) · [SandboxSession](#sandboxsession) · [SandboxResult](#sandboxresult)
- **脚本运行时**　[BashRuntime](#bashruntime) · [PythonRuntime](#pythonruntime) · [NodeRuntime](#noderuntime)
- **身份与上下文**　[SandboxIdentity](#sandboxidentity) · [SandboxStorage](#sandboxstorage) · [SessionScope](#sessionscope)
- **配置与权限**　[SandboxConfig](#sandboxconfig) · [SandboxPermissions](#sandboxpermissions)
- **宿主接口**　[Command](#command) · [CommandResult](#commandresult) · [Observer](#observer) · [Logger](#logger)
- **卷与文件**　[Mount](#mount) · [Volume](#volume) · [VolumeCapabilities](#volumecapabilities) · [FileStat](#filestat) · [MemoryVolume](#memoryvolume) · [DirectoryVolume](#directoryvolume) · [HttpVolume](#httpvolume) · [LIMIT](#volumes-limit) · [check](#volumes-check) · [digest](#volumes-digest)
- **执行后端**　[SandboxBackend](#sandboxbackend) · [local_backend](#local-backend) · [MacOSSandboxBackend](#macossandboxbackend) · [LinuxSandboxBackend](#linuxsandboxbackend) · [DockerSandboxBackend](#dockersandboxbackend) · [MicroVMBackend](#microvmbackend) · [AgentEnvBackend](#agentenvbackend) · [E2BSandboxBackend](#e2bsandboxbackend) · [CubeSandboxBackend](#cubesandboxbackend) · [CustomBackend](#custombackend) · [backend_from_config](#backends-backend-from-config)
- **受信代码工作区**　[Workspace](#workspace) · [temporary_workspace](#temporary-workspace)
- **LangChain**　[langchain](#module-langchain) · [SandboxMiddleware](#langchain-sandboxmiddleware) · [sandbox_tools](#langchain-sandbox-tools)
- **DeepSeek Harness**　[dsh](#module-dsh) · [create_server](#dsh-create-server) · [plugin_config](#dsh-plugin-config)
- **Pi Agent**　[piagent](#module-piagent) · [sandbox_tools](#piagent-sandbox-tools) · [attach_sandbox_tools](#piagent-attach-sandbox-tools)
- **根包模块**　[runtimes](#module-runtimes) · [core](#core) · [config](#config) · [volumes](#volumes) · [backends](#backends) · [workspace](#module-workspace)
- **签名依赖**　[_Local](#backends-local)

## 入口与会话

### Sandbox {#sandbox}

`create` 和 `spawn` 都接受 [`env`](../concepts/environment) 字符串映射。配置文件中的默认值可被 Sandbox、会话和单次执行按名称依次覆盖。`box.env` 保存当前 Sandbox 的只读默认值。

一组共享配置和一个隔离键对应一个 [Sandbox](../concepts/sandbox)。先调用 `Sandbox.create` 注册能力，再用 `spawn` 打开会话。`list` 和 `get` 返回元数据快照，使用会话对象操作文件。先关闭所有会话，最后关闭 Sandbox，释放后端保留的实例。

`create` 接受下列构造器中的关键字。`spawn` 返回异步上下文管理器，使用 `async with`。`defer_compute=False` 会在进入上下文时打开后端。`get` 找不到活动会话时返回 `None`。

<!-- api:Sandbox -->

类 · `from best_sandbox import Sandbox` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L216)

实例属性包括 `backend`、`commands`、`env`、`identity`、`logger`、`mounts`、`permissions`、`services`。

```python
class Sandbox:
    """Own the backend and shared capabilities for one identity. Close after all sessions have ended."""
    @classmethod
    def create(
        cls,
        *,
        identity: SandboxIdentity | str | None = None,
        runtimes: Sequence[str | BashRuntime | PythonRuntime | NodeRuntime] = (
            "bash",
            "python",
        ),
        env: Mapping[str, str] | None = None,
        **kwargs,
    ):
        """Configure shared defaults without starting a worker or allocating a virtual machine."""
        ...

    def __init__(
        self,
        *,
        identity: SandboxIdentity | str | None = None,
        runtimes: Sequence[str | BashRuntime | PythonRuntime | NodeRuntime] = (
            "bash",
            "python",
        ),
        env: Mapping[str, str] | None = None,
        backend=None,
        mounts=(),
        commands=(),
        services=None,
        permissions=None,
        observer=None,
        logger=None,
        plugins=(),
    ): ...

    @property
    def runtimes(self) -> tuple[Literal["bash", "python", "js"], ...]:
        """Enabled SDK entry points in tool registration order."""
        ...

    def list(self):
        """Return metadata for the currently open sessions."""
        ...

    def get(self, sandbox_id):
        """Inspect one active session by its sandbox ID."""
        ...

    @asynccontextmanager
    async def spawn(
        self,
        session_id: str | None = None,
        *,
        execution_id: str | None = None,
        env: Mapping[str, str] | None = None,
        mounts=(),
        commands=(),
        services=None,
        permissions=None,
        defer_compute=True,
    ):
        """Open a fresh handle. Reusing session_id keeps the workspace key and opens a new default volume.

        Compute starts on the first command by default.
        """
        ...

    async def close(self):
        """Release retained backend resources after all session handles have been closed."""
        ...
```

<!-- /api -->

### SandboxSession {#sandboxsession}

[会话](../concepts/session)由 `box.spawn()` 创建。文件路径使用 `/workspace/file.txt` 形式的逻辑绝对路径。脚本里的等价写法为 `workspace/file.txt`。

| 方法 | 返回值和注意事项 |
|---|---|
| `bash`、`python`、`js`、`run` | `await` 后得到 [SandboxResult](#sandboxresult)。关键字 `timeout=30` 按秒计，`max_output_bytes=1048576` 按字节计，`call_id` 在同一会话内必须唯一，`env` 只影响本次执行 |
| `inspect`、`cancel` | 前者同步返回状态字典。后者异步返回布尔值，原任务可能抛出 `asyncio.CancelledError`。参见[取消示例](../concepts/cancellation) |
| `listdir`、`read_file`、`download` | 分别返回子项列表、UTF-8 字符串、字节串。超出 `max_bytes` 时拒绝读取 |
| `write_file`、`upload` | 写文本或字节，返回卷提交后的版本。`exclusive=True` 仅允许新建 |
| `mkdir`、`rename`、`remove` | 创建目录、同卷改名、移除文件。删除空目录时传 `directory=True` |
| `call`、`archive` | 前者返回宿主服务结果，后者返回工作区 ZIP 字节串 |
| `close` | 取消未完成工作并释放句柄。退出 `async with` 时自动调用 |

<!-- api:SandboxSession -->

类 · `from best_sandbox import SandboxSession` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L346)

实例属性包括 `commands`、`mounts`、`owner`、`scope`、`services`。

```python
class SandboxSession:
    """A private workspace and a serial queue of executions. Host file and service calls can run independently."""
    def __init__(self, owner, scope, mounts, commands, services): ...

    @property
    def runtimes(self) -> tuple[Literal["bash", "python", "js"], ...]:
        """The immutable runtime list selected by the sandbox owner."""
        ...

    @property
    def sandbox_id(self): ...

    @property
    def instance_id(self): ...

    def inspect(self):
        """Return execution states and mount names without exposing script text or file data."""
        ...

    async def listdir(self, path):
        """List the visible children of a logical directory, excluding denied paths."""
        ...

    async def download(self, path, *, max_bytes=LIMIT):
        """Read a logical file as bytes, rejecting content above the supplied byte limit."""
        ...

    async def read_file(self, path):
        """Decode a logical file as UTF-8."""
        ...

    async def upload(self, path, data, *, exclusive=False):
        """Conditionally replace a file or create it. Exclusive mode always requests a new file."""
        ...

    async def write_file(self, path, text, **kwargs):
        """Encode text as UTF-8 and apply the same version checks as a binary upload."""
        ...

    async def mkdir(self, path): ...

    async def remove(self, path, *, directory=False): ...

    async def rename(self, path, target):
        """Move an entry within a single volume after checking both paths."""
        ...

    async def call(self, name, input):
        """Invoke a trusted host service without booting compute or registering a shell command."""
        ...

    async def archive(self):
        """Build an in-memory ZIP of the visible workspace."""
        ...

    async def run(
        self,
        kind: Literal["bash", "python", "js"],
        code: str,
        *,
        timeout=30,
        max_output_bytes=1048576,
        call_id=None,
        env: Mapping[str, str] | None = None,
    ) -> SandboxResult:
        """Serialize commands per session. The execution timeout excludes time spent waiting in the queue."""
        ...

    async def bash(self, code, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run Bash with a timeout in seconds. Inspect the returned exit status even when the call resolves."""
        ...

    async def python(self, code, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run a fresh Python interpreter. Files persist across commands in this session, interpreter globals do not."""
        ...

    async def js(self, code: str, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run a fresh Node.js ES module. Enable js in Sandbox.create before use."""
        ...

    async def cancel(self, call_id):
        """Request cancellation by call ID. Return false when that call is no longer pending."""
        ...

    async def close(self):
        """Cancel queued and running work, then release the execution handle."""
        ...
```

<!-- /api -->

### SandboxResult {#sandboxresult}

继承 [CommandResult](#commandresult) 的 `stdout`、`stderr` 和 `exit_code`，再增加超时标志与调用编号。非零退出可以正常返回结果。超时检查 `timed_out` 与退出码 124。传输或提交失败可能抛出异常。

<!-- api:SandboxResult -->

类 · `from best_sandbox import SandboxResult` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L178)

```python
@dataclass(frozen=True)
class SandboxResult(CommandResult):
    """Execution output with the session-local call ID and a separate timeout flag."""
    timed_out: bool = False
    call_id: str = ''
```

<!-- /api -->

## 脚本运行时

`Sandbox.create` 的 `runtimes` 选项接受内置对象或字符串标识。列表至少包含一项，每种语言只能出现一次。`box.runtimes` 和 `session.runtimes` 以只读形式给出选定的名称。`run` 会在入队前拒绝未启用的运行时，框架工具按同一份列表注册。实际的解释器由执行端提供。

### BashRuntime {#bashruntime}

启用 `bash`，以非交互方式执行脚本。等价于在 `runtimes` 列表中写 `"bash"`。

<!-- api:BashRuntime -->

类 · `from best_sandbox import BashRuntime` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py#L9)

```python
@dataclass(frozen=True)
class BashRuntime:
    """Select non-interactive Bash without profile or rc files."""
    kind: Literal['bash'] = field(default='bash', init=False)
```

<!-- /api -->

### PythonRuntime {#pythonruntime}

启用 `python`。每次调用启动独立的 Python 3 解释器。默认与 Bash 一同启用。

<!-- api:PythonRuntime -->

类 · `from best_sandbox import PythonRuntime` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py#L16)

```python
@dataclass(frozen=True)
class PythonRuntime:
    """Select a fresh, isolated Python 3 interpreter."""
    kind: Literal['python'] = field(default='python', init=False)
```

<!-- /api -->

### NodeRuntime {#noderuntime}

启用 `js`。通过 `s.js(code)` 或 `s.run("js", code)` 执行 [Node.js ES 模块](../concepts/javascript)，支持顶层 `await`。执行环境需要提供 Node.js。

<!-- api:NodeRuntime -->

类 · `from best_sandbox import NodeRuntime` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py#L23)

```python
@dataclass(frozen=True)
class NodeRuntime:
    """Select JavaScript as a Node.js ES module with top-level await."""
    kind: Literal['js'] = field(default='js', init=False)
```

<!-- /api -->

## 身份与上下文

### SandboxIdentity {#sandboxidentity}

宿主用[隔离键](../concepts/identity)和版本划分存储与空闲实例的复用范围。创建 Sandbox 时可以传入非空白字符串或 `SandboxIdentity`，也可以省略以生成随机键。`version` 默认为 1，必须是正的安全整数。

<!-- api:SandboxIdentity -->

类 · `from best_sandbox import SandboxIdentity` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L44)

```python
@dataclass(frozen=True)
class SandboxIdentity:
    """Host-defined isolation key. Increment version to start a new storage and idle VM namespace."""
    key: str = field(default_factory=_id)
    version: int = 1
```

<!-- /api -->

### SandboxStorage {#sandboxstorage}

生成跨语言一致的 [SHA-256 存储键](../concepts/storage)。`root` 与 `shared` 取决于隔离键和版本，`session` 与 `workspace` 再按逻辑会话分组，`snapshots` 进一步区分每次执行。保存与恢复由应用实现。

<!-- api:SandboxStorage -->

类 · `from best_sandbox import SandboxStorage` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L63)

```python
@dataclass(frozen=True, init=False)
class SandboxStorage:
    """Derive portable storage keys. A session ID groups workspaces across runs without persisting files."""
    identity: SandboxIdentity
    session_id: str
    execution_id: str

    def __init__(
        self, identity: SandboxIdentity | str, session_id: str, execution_id: str
    ): ...

    @property
    def root(self): ...

    @property
    def shared(self): ...

    @property
    def session(self): ...

    @property
    def workspace(self): ...

    @property
    def snapshots(self): ...
```

<!-- /api -->

### SessionScope {#sessionscope}

[环境变量](../concepts/environment)通过只读的 `scope.env` 提供。命令回调读取当前调用的有效值，宿主服务读取会话默认值。脚本内的 `export` 不会回写宿主。

传给宿主回调和后端的[上下文](../concepts/scope)。`identity` 提供隔离键与版本，`storage` 提供存储键，`permissions` 提供本次有效策略。逻辑会话编号可跨运行复用，每次打开都会生成新的 `sandboxId`。

<!-- api:SessionScope -->

类 · `from best_sandbox import SessionScope` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L103)

```python
@dataclass(frozen=True)
class SessionScope:
    """Trusted context. Commands see the effective call environment, services see session defaults."""
    identity: SandboxIdentity
    session_id: str
    execution_id: str
    permissions: SandboxPermissions
    sandbox_id: str = field(default_factory=_id)
    env: Mapping[str, str] = field(default_factory=dict, repr=False, hash=False)

    @property
    def storage(self):
        """Derive stable keys for an external storage implementation."""
        ...
```

<!-- /api -->

## 配置与权限

### SandboxConfig {#sandboxconfig}

从字典或受信的 [TOML 文件](../configuration)创建配置。`from_files` 依次合并配置，只有第一层能指定后端。`permissions(profile)` 返回与管理员上限求交后的策略，`create` 使用它同步构造 Sandbox。

<!-- api:SandboxConfig -->

类 · `from best_sandbox import SandboxConfig` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/config.py#L105)

实例属性包括 `backend`。

```python
class SandboxConfig:
    """Load trusted TOML layers and intersect the selected permission profile with administrator limits."""
    def __init__(self, data, requirements=None): ...

    @classmethod
    def from_files(cls, paths, *, requirements=None): ...

    @classmethod
    def from_file(cls, path, *, requirements=None): ...

    def permissions(self, profile=None): ...

    def create(self, *, profile=None, env: Mapping[str, str] | None = None, **kwargs): ...
```

<!-- /api -->

### SandboxPermissions {#sandboxpermissions}

[权限策略](../concepts/permissions)按路径段匹配。`denies` 可检查读或写，拒绝读取也禁止写入。`intersect` 返回收紧后的策略。内置后端只接受最终网络策略为 `deny` 的任务。 `parse` 从包含 `filesystem` 和 `network` 的字典解析规则。

<!-- api:SandboxPermissions -->

类 · `from best_sandbox import SandboxPermissions` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/config.py#L37)

```python
@dataclass(frozen=True)
class SandboxPermissions:
    """Deny paths by path segment. A denied read also prevents changes at that path."""
    deny_read: tuple[str, ...] = ()
    deny_write: tuple[str, ...] = ()
    network: str = 'deny'
    allowed_domains: tuple[str, ...] = ()

    def intersect(self, other): ...

    def denies(self, path, write=False): ...

    @classmethod
    def parse(cls, data): ...
```

<!-- /api -->

## 宿主接口

### Command {#command}

在脚本中按名称调用[宿主命令](../plugins/command)。处理器接收当前 Scope 与字符串参数列表，可返回文本或 `CommandResult`，也可以异步完成。命令使用宿主权限，处理器应检查参数与访问权。

<!-- api:Command -->

类 · `from best_sandbox import Command` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L153)

```python
@dataclass(frozen=True)
class Command:
    """Expose a named host callback to scripts. Treat every argument as untrusted input."""
    name: str
    handler: Callable
```

<!-- /api -->

### CommandResult {#commandresult}

回调成功时可以只返回字符串。需指定退出状态时构造该数据类，`stdout` 和 `stderr` 默认为空字符串，`exit_code` 默认为 0。

<!-- api:CommandResult -->

类 · `from best_sandbox import CommandResult` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L169)

```python
@dataclass(frozen=True)
class CommandResult:
    """Output of a host command. A nonzero exit status indicates a command failure."""
    stdout: str = ''
    stderr: str = ''
    exit_code: int = 0
```

<!-- /api -->

### Observer {#observer}

用 `record` 同步接收[生命周期事件](../plugins/observer)。`execution.start` 在入队时产生，`execution.end` 带有 `status` 和包括排队时间的 `elapsedMs`。多个观察者可放入 `plugins`。

<!-- api:Observer -->

类 · `from best_sandbox import Observer` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L185)

```python
class Observer(Protocol):
    """Receive lifecycle metadata synchronously. Enqueue slow telemetry outside the execution path."""
    def record(self, event: dict) -> None: ...
```

<!-- /api -->

### Logger {#logger}

`info` 接收包含事件元数据的 JSON 文本。与 [Observer](../plugins/observer) 不同，日志器接收序列化后的字符串。建议交给有容量限制的队列处理慢速写入。

<!-- api:Logger -->

类 · `from best_sandbox import Logger` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L191)

```python
class Logger(Protocol):
    """Accept a JSON event string. Do not put secrets in application-supplied IDs."""
    def info(self, message: str) -> None: ...
```

<!-- /api -->

## 卷与文件

子类的继承方法见 [Volume](#volume)。签名中的 `LIMIT` 来自 [best_sandbox.volumes](#volumes-limit)。

### Mount {#mount}

把 [Volume](../volumes/volume) 绑定到唯一的逻辑顶层路径。`target` 例如 `/input`，`source` 是宿主卷。`writable` 只说明卷具备某种修改能力，会话策略仍会进一步限制访问。`/workspace` 只能在 `spawn` 时指定。

<!-- api:Mount -->

类 · `from best_sandbox import Mount` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L311)

```python
@dataclass(frozen=True)
class Mount:
    """Attach a volume at a single absolute top-level path. Bind the private workspace at spawn time."""
    target: str
    source: Volume

    @property
    def writable(self): ...
```

<!-- /api -->

### Volume {#volume}

[自定义卷](../volumes/custom)实现相对路径的列举与字节读取。根目录用空字符串表示，子目录名称带尾斜线。默认元数据和范围读取会先读完整文件。写操作默认拒绝，开放写入时同时实现版本校验与对应的能力标记。

| 操作 | 卷实现应遵守的约定 |
|---|---|
| `listdir`、`read` | 只列直接子项，文件内容按字节返回，超出读取上限时报错 |
| `stat`、`read_range` | 返回 [FileStat](#filestat)，或从字节偏移量 `offset` 开始读取最多 `length` 字节 |
| `commit` | `version` 为 `None` 时仅允许新建，更新时先核对旧版本。提交成功返回新版本字符串 |
| `unlink`、`rename` | 移除文件，或在同一卷内更改路径 |
| `mkdir`、`rmdir` | 创建目录或移除空目录 |

<!-- api:Volume -->

类 · `from best_sandbox import Volume` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L76)

```python
class Volume(ABC):
    """Host-side file provider. Paths are relative, the root is empty and directory entries end in a slash."""
    capabilities = VolumeCapabilities()

    @abstractmethod
    async def listdir(self, path: str) -> list[str]: ...

    @abstractmethod
    async def read(self, path: str, *, max_bytes: int = LIMIT) -> bytes: ...

    async def stat(self, path: str) -> FileStat: ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str:
        """Compare the supplied version before replacing data. A missing version requests creation only."""
        ...

    async def unlink(self, path: str): ...

    async def rename(self, source: str, target: str): ...

    async def mkdir(self, path: str): ...

    async def rmdir(self, path: str): ...
```

<!-- /api -->

### VolumeCapabilities {#volumecapabilities}

声明卷允许的[八种操作](../volumes/capabilities)。默认只允许读和列目录。创建、覆盖、删除、改名及目录操作分别授权，允许覆盖已有文件不会自动允许创建。 `read_write()` 返回全部开放的能力对象，`read_only()` 返回只读对象。

<!-- api:VolumeCapabilities -->

类 · `from best_sandbox import VolumeCapabilities` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L36)

```python
@dataclass(frozen=True)
class VolumeCapabilities:
    """Operations the volume permits before session restrictions. The default permits only reading and listing."""
    read: bool = True
    listdir: bool = True
    write: bool = False
    create: bool = False
    delete: bool = False
    rename: bool = False
    mkdir: bool = False
    rmdir: bool = False

    @classmethod
    def read_write(cls): ...

    @classmethod
    def read_only(cls): ...

    @property
    def writable(self): ...
```

<!-- /api -->

### FileStat {#filestat}

卷的元数据。目录标志区分目录和文件，`size` 以字节计，`version` 用于提交时检查内容是否已变化。未提供的值表示未知。

<!-- api:FileStat -->

类 · `from best_sandbox import FileStat` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L68)

```python
@dataclass(frozen=True)
class FileStat:
    """Optional byte size and version token used for range reads and conditional updates."""
    is_dir: bool = False
    size: int | None = None
    version: str | None = None
```

<!-- /api -->

### MemoryVolume {#memoryvolume}

以相对路径到内容的映射初始化[内存卷](../volumes/memory)，文本按 UTF-8 编码。默认只读。复用同一可写对象会共享后续修改。需要任务隔离时为每个会话创建新卷。

<!-- api:MemoryVolume -->

类 · `from best_sandbox import MemoryVolume` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L110)

实例属性包括 `capabilities`。

```python
class MemoryVolume(Volume):
    """An in-memory file tree with content-based versions. Share an instance only within one trust domain."""
    def __init__(
        self,
        files: Mapping[str, str | bytes] | None = None,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
    ): ...

    async def listdir(self, path): ...

    async def read(self, path, *, max_bytes=LIMIT): ...

    async def commit(self, path, content, *, version): ...

    async def unlink(self, path): ...

    async def rename(self, source, target): ...

    async def mkdir(self, path): ...

    async def rmdir(self, path): ...
```

<!-- /api -->

### DirectoryVolume {#directoryvolume}

把已存在的私有宿主目录映射成[目录卷](../volumes/directory)。拒绝文件系统根目录和不安全的子路径。脚本通过同步视图访问，宿主文件 API 直接访问目录。

<!-- api:DirectoryVolume -->

类 · `from best_sandbox import DirectoryVolume` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L184)

实例属性包括 `capabilities`、`root`。

```python
class DirectoryVolume(Volume):
    """Project a private host directory. Other processes must not replace its entries during execution."""
    def __init__(
        self,
        root: str | Path,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
    ): ...

    async def listdir(self, path): ...

    async def read(self, path, *, max_bytes=LIMIT): ...

    async def commit(self, path, content, *, version): ...

    async def unlink(self, path): ...

    async def mkdir(self, path): ...

    async def rmdir(self, path): ...

    async def rename(self, source, target): ...
```

<!-- /api -->

### HttpVolume {#httpvolume}

将固定 URL 映射为[只读远程文件](../volumes/http)。列目录从映射读取，下载由宿主发起，拒绝自动跳转。请求头会应用到该卷的所有地址，请只配置受信来源。

<!-- api:HttpVolume -->

类 · `from best_sandbox import HttpVolume` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L276)

```python
class HttpVolume(Volume):
    """Read explicitly mapped URLs on the host without following redirects. Only use trusted endpoints."""
    def __init__(
        self, files: Mapping[str, str], *, headers: Mapping[str, str] | None = None
    ): ...

    async def listdir(self, path): ...

    async def read(self, path, *, max_bytes=LIMIT): ...
```

<!-- /api -->

### volumes.LIMIT {#volumes-limit}

32 MiB，即 33,554,432 字节。默认读取、上传和单卷同步快照使用这一上限。单次脚本的默认输出上限另为 1 MiB。

<!-- api:volumes.LIMIT -->

常量 · `from best_sandbox.volumes import LIMIT` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L18)

```python
LIMIT = 32 * 1024 * 1024
```

<!-- /api -->

### volumes.check {#volumes-check}

检查非空的相对 POSIX 路径。拒绝空路径段、`.`、`..`、反斜线和控制字符。合法时原样返回，失败抛出 `ValueError`。

<!-- api:volumes.check -->

函数 · `from best_sandbox.volumes import check` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L21)

```python
def check(path: str) -> str: ...
```

<!-- /api -->

### volumes.digest {#volumes-digest}

计算字节串的 SHA-256，返回 64 位小写十六进制字符串。内存卷用它标识内容版本。

<!-- api:volumes.digest -->

函数 · `from best_sandbox.volumes import digest` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L31)

```python
def digest(data: bytes) -> str: ...
```

<!-- /api -->

## 执行后端

[选择后端](../backends)后，将实例传给 `Sandbox.create(backend=backend)`。macOS、Linux 和 Docker 共享的初始化与打开方法见 [_Local](#backends-local)。

### SandboxBackend {#sandboxbackend}

[执行后端](../backends)根据会话作用域打开句柄。`open` 返回可执行 `run` 与 `close` 的对象，后端本身的 `close` 释放空闲资源。命令回调、网络和卷模式必须与实际隔离能力一致。

<!-- api:SandboxBackend -->

类 · `from best_sandbox import SandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L78)

```python
class SandboxBackend:
    """Open a session-scoped execution handle and release any retained resources on close."""
    name = 'custom'
    volume_mode = 'sync'
    supports_network = False
    supports_commands = True

    async def open(self, scope): ...

    async def close(self): ...
```

<!-- /api -->

### local_backend {#local-backend}

按当前平台返回 macOS、Linux 或 Docker 后端。关键字参数透传给选中的构造器，Windows 需要提供 `image`。不支持的平台抛出 `RuntimeError`。

<!-- api:local_backend -->

函数 · `from best_sandbox import local_backend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L170)

```python
def local_backend(**kwargs):
    """Select the platform backend. Windows requires a preloaded container image."""
    ...
```

<!-- /api -->

### MacOSSandboxBackend {#macossandboxbackend}

使用 [macOS Seatbelt](../backend/macos)，默认 `sync`。切换 `fuse` 后实时服务卷只支持读取。构造和打开方法继承自本地后端基类。

<!-- api:MacOSSandboxBackend -->

类 · `from best_sandbox import MacOSSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L142)

```python
class MacOSSandboxBackend(_Local):
    """Use the macOS Seatbelt profile with staged files or read-only FUSE service volumes."""
    name = 'macos'
```

<!-- /api -->

### LinuxSandboxBackend {#linuxsandboxbackend}

使用 [Bubblewrap](../backend/linux)。服务卷默认 `fuse`，没有挂载能力时可显式选择 `sync`。工作区和物理目录始终同步。

<!-- api:LinuxSandboxBackend -->

类 · `from best_sandbox import LinuxSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L148)

```python
class LinuxSandboxBackend(_Local):
    """Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged."""
    name = 'linux'

    def __init__(self, *, volume_mode="fuse", **kwargs): ...
```

<!-- /api -->

### DockerSandboxBackend {#dockersandboxbackend}

使用已预拉取的[本地镜像](../backend/docker)。每次执行创建临时容器，只支持同步卷。镜像要提供所选的解释器，不能注册脚本命令回调。

<!-- api:DockerSandboxBackend -->

类 · `from best_sandbox import DockerSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L157)

实例属性包括 `image`。

```python
class DockerSandboxBackend(_Local):
    """Use a preloaded local container image with no network or host command callbacks."""
    name = 'docker'
    supports_commands = False

    def __init__(self, image, *, python=sys.executable): ...
```

<!-- /api -->

### MicroVMBackend {#microvmbackend}

通过 [OpenSSH](../backend/microvm) 连接已配置的 Linux 来宾机。默认同步，支持选择密钥文件、端口和 SSH 可执行文件。实例本身的创建与销毁归基础设施管理。

<!-- api:MicroVMBackend -->

类 · `from best_sandbox import MicroVMBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L181)

实例属性包括 `host`、`volume_mode`。

```python
class MicroVMBackend(SandboxBackend):
    """Connect to an already provisioned Linux guest over SSH. The caller owns the VM lifecycle."""
    name = 'microvm'

    def __init__(
        self, host, *, identity_file=None, port=None, ssh="ssh", volume_mode="sync"
    ): ...

    async def open(self, scope): ...
```

<!-- /api -->

### AgentEnvBackend {#agentenvbackend}

通过 [AgentENV CLI](../backend/agentenv) 按模板创建临时环境。宿主需先完成认证，只支持同步卷，不提供脚本命令回调。

<!-- api:AgentEnvBackend -->

类 · `from best_sandbox import AgentEnvBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L223)

实例属性包括 `cli`、`template`。

```python
class AgentEnvBackend(SandboxBackend):
    """Provision a temporary environment with the AgentENV CLI. Only staged volumes are supported."""
    name = 'agentenv'
    supports_commands = False

    def __init__(self, template, *, cli="aenv"): ...

    async def open(self, scope): ...
```

<!-- /api -->

### E2BSandboxBackend {#e2bsandboxbackend}

通过 [E2B](../backend/e2b) 申请受限实例。服务卷默认同步。默认容量为 4，空闲保留为 0 秒。打开[实例复用](../backend/pool)前请核对身份边界与资源费用。

<!-- api:E2BSandboxBackend -->

类 · `from best_sandbox import E2BSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L301)

实例属性包括 `volume_mode`。

```python
class E2BSandboxBackend(SandboxBackend):
    """Lease one cloud VM per session. Idle reuse is opt-in and keyed by the identity namespace."""
    name = 'e2b'

    def __init__(
        self,
        template,
        *,
        api_key,
        volume_mode="sync",
        max_instances=4,
        idle_seconds=0,
        provider=None,
    ): ...

    async def open(self, scope): ...

    async def close(self): ...
```

<!-- /api -->

### CubeSandboxBackend {#cubesandboxbackend}

使用 [Cube](../backend/cube) 的控制面和私有来宾入口。`api_key`、`max_instances` 和 `idle_seconds` 等参数通过 `**kwargs` 传给 [E2BSandboxBackend](#e2bsandboxbackend)。服务卷默认 `fuse`。虽然 `sandbox_url` 的默认值写作 `None`，构造时会同时校验两个地址，因此必须显式提供有效的 `endpoint` 和 `sandbox_url`。

<!-- api:CubeSandboxBackend -->

类 · `from best_sandbox import CubeSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L478)

```python
class CubeSandboxBackend(E2BSandboxBackend):
    """Use an E2B-compatible control plane and a separately authenticated guest endpoint."""
    name = 'cube'

    def __init__(
        self, template, *, endpoint, sandbox_url=None, volume_mode="fuse", **kwargs
    ): ...
```

<!-- /api -->

### CustomBackend {#custombackend}

将受信任的异步工厂包装为[自定义后端](../backend/custom)。工厂负责分配资源，句柄负责执行、取消和释放。默认允许命令回调并拒绝脚本联网。

<!-- api:CustomBackend -->

类 · `from best_sandbox import CustomBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L93)

实例属性包括 `name`、`supports_commands`、`supports_network`。

```python
class CustomBackend(SandboxBackend):
    """Wrap a trusted execution factory. The provider must enforce the capabilities it advertises."""
    def __init__(
        self, opener, *, name="custom", supports_commands=True, supports_network=False
    ): ...

    async def open(self, scope): ...
```

<!-- /api -->

### backends.backend_from_config {#backends-backend-from-config}

按 `cfg["type"]` 选择并返回后端，缺省为 `local`。读取云端凭据时要求 `api_key_file` 为绝对路径。通常通过 [SandboxConfig](#sandboxconfig) 调用。

<!-- api:backends.backend_from_config -->

函数 · `from best_sandbox.backends import backend_from_config` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L507)

```python
def backend_from_config(cfg): ...
```

<!-- /api -->

## 受信代码工作区

这两个入口用于宿主上的普通文件操作，不提供脚本进程隔离。运行模型生成的代码请使用 [SandboxSession](#sandboxsession)。

### Workspace {#workspace}

相对于 `root` 读写 UTF-8 文本。拒绝绝对路径和解析后离开根目录的路径。写入时补建父目录，并返回目标 `Path`。

<!-- api:Workspace -->

类 · `from best_sandbox import Workspace` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/workspace.py#L13)

```python
@dataclass(frozen=True, slots=True)
class Workspace:
    """Read and write UTF-8 text relative to a workspace directory."""
    root: Path

    def read_text(self, relative_path: str | Path) -> str:
        """Read a UTF-8 text file in the workspace."""
        ...

    def write_text(self, relative_path: str | Path, text: str) -> Path:
        """Write a UTF-8 text file, creating its parent directories."""
        ...
```

<!-- /api -->

### temporary_workspace {#temporary-workspace}

在 `with temporary_workspace() as workspace:` 中使用。上下文退出后自动删除整个目录，需保留的文件请提前复制出去。

<!-- api:temporary_workspace -->

函数 · `from best_sandbox import temporary_workspace` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/workspace.py#L39)

```python
@contextmanager
def temporary_workspace() -> Iterator[Workspace]:
    """Yield a workspace whose directory is removed when the context exits."""
    ...
```

<!-- /api -->

## LangChain

### langchain {#module-langchain}

<!-- api:langchain -->

模块 · `from best_sandbox import langchain` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/langchain.py)

> LangChain tools scoped to one caller-owned session.

<!-- /api -->

安装 `uv add 'best-sandbox[langchain]'`。参见[中间件与工具示例](../agents/langchain)。

### langchain.SandboxMiddleware {#langchain-sandboxmiddleware}

把已打开的会话传给中间件，再加入 `create_agent` 的 `middleware`。用 `ainvoke` 运行。中间件为当前请求补充工作区说明，调用者负责关闭会话。

<!-- api:langchain.SandboxMiddleware -->

类 · `from best_sandbox.langchain import SandboxMiddleware` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/langchain.py#L46)

实例属性包括 `tools`。

```python
class SandboxMiddleware(AgentMiddleware):
    """Provide session-bound tools and workspace guidance to a LangChain agent.

    Create one middleware per agent session. The caller owns session lifetime,
    including cleanup when graph execution is interrupted or raises.
    """
    def __init__(
        self,
        session: SandboxSession,
        *,
        timeout: float = 30,
        max_output_bytes: int = 65536,
    ): ...

    async def awrap_model_call(self, request: ModelRequest, handler):
        """Keep existing instructions and append guidance only for this model request."""
        ...
```

<!-- /api -->

### langchain.sandbox_tools {#langchain-sandbox-tools}

按会话启用的运行时返回异步工具，启用 JavaScript 时包含 `sandbox_js`。按 `{"code": "..."}` 传参，返回包含 `exit_code` 的 JSON 字符串。内部的工具函数由工厂返回，不能从模块直接导入。

<!-- api:langchain.sandbox_tools -->

函数 · `from best_sandbox.langchain import sandbox_tools` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/langchain.py#L13)

```python
def sandbox_tools(
    session: SandboxSession, *, timeout: float = 30, max_output_bytes: int = 65536
) -> list[BaseTool]:
    """Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run."""

    @tool
    async def sandbox_bash(code: str) -> str:
        """Run Bash in the sandbox. Write files under workspace/ and check exit_code."""
        ...

    @tool
    async def sandbox_python(code: str) -> str:
        """Run Python in the sandbox. Use relative paths under workspace/ and check exit_code."""
        ...

    @tool
    async def sandbox_js(code: str) -> str:
        """Run a Node.js ES module in the sandbox. Use workspace/ for files and check exit_code."""
        ...
    ...
```

<!-- /api -->

## DeepSeek Harness

### dsh {#module-dsh}

<!-- api:dsh -->

模块 · `from best_sandbox import dsh` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/dsh.py)

> One DeepSeek Harness MCP stdio process owns one private session.

<!-- /api -->

安装 `uv add 'best-sandbox[dsh]'`。执行 `uv run python -m best_sandbox.dsh` 启动 stdio 服务。参见 [DSH 接入](../agents/dsh)。

### dsh.create_server {#dsh-create-server}

创建 FastMCP 对象。调用 `.run(transport="stdio")` 开始服务。`factory` 在创建服务器时构造 Sandbox 并确定工具列表，服务启动后再打开会话，一次服务进程中的工具共享一个会话。工具的 `ctx` 由 MCP 注入。

<!-- api:dsh.create_server -->

函数 · `from best_sandbox.dsh import create_server` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/dsh.py#L14)

```python
def create_server(
    factory: Callable[[], Sandbox] = Sandbox.create,
    *,
    timeout: float = 30,
    max_output_bytes: int = 65536,
) -> FastMCP:
    """Build the sandbox once to register enabled tools. Open its session during the stdio lifespan."""

    async def sandbox_bash(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run Bash in the sandbox. Write files under workspace/ and check exit_code."""
        ...

    async def sandbox_python(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run Python in the sandbox. Use relative paths under workspace/ and check exit_code."""
        ...

    async def sandbox_js(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run a Node.js ES module in the sandbox. Use workspace/ for files and check exit_code."""
        ...
    ...
```

<!-- /api -->

### dsh.plugin_config {#dsh-plugin-config}

生成 DSH 插件配置字典。默认使用当前 Python 解释器，服务名限 1 至 32 个 ASCII 字母、数字、下划线或短横线。命令行可使用 `--plugin-config` 输出相同配置。

<!-- api:dsh.plugin_config -->

函数 · `from best_sandbox.dsh import plugin_config` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/dsh.py#L65)

```python
def plugin_config(*, server_name: str = "best", python: str = sys.executable) -> dict:
    """Return a DSH plugin entry for an isolated Python stdio server."""
    ...
```

<!-- /api -->

## Pi Agent

### piagent {#module-piagent}

<!-- api:piagent -->

模块 · `from best_sandbox import piagent` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/piagent.py)

> Pi Agent Core tools scoped to one caller-owned session.

<!-- /api -->

安装 `uv add 'best-sandbox[piagent]'`。参见 [Pi 工具注册](../agents/piagent)。

### piagent.sandbox_tools {#piagent-sandbox-tools}

为每个启用的运行时返回一个 `AgentTool` 对象，传入 Pi 的调用 ID，支持取消事件。成功时从 `details` 读取结果，非零退出抛出包含执行结果的异常。

<!-- api:piagent.sandbox_tools -->

函数 · `from best_sandbox.piagent import sandbox_tools` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/piagent.py#L20)

```python
def sandbox_tools(
    session: SandboxSession, *, timeout: float = 30, max_output_bytes: int = 65536
) -> list[AgentTool]:
    """Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run."""
    ...
```

<!-- /api -->

### piagent.attach_sandbox_tools {#piagent-attach-sandbox-tools}

使用 `with` 临时把会话工具挂到已有 Agent，进入时检查重名，退出时只移除本次新增的对象。会话生命周期由宿主管理。

<!-- api:piagent.attach_sandbox_tools -->

函数 · `from best_sandbox.piagent import attach_sandbox_tools` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/piagent.py#L75)

```python
@contextmanager
def attach_sandbox_tools(
    agent: Agent,
    session: SandboxSession,
    *,
    timeout: float = 30,
    max_output_bytes: int = 65536,
):
    """Temporarily extend a Pi agent, preserving unrelated tools on entry and exit."""
    ...
```

<!-- /api -->

## 根包模块

以下六个模块对象也在 `best_sandbox.__all__` 中。模块内重复引用的对象在上方只列一次。

### runtimes {#module-runtimes}

定义 `BashRuntime`、`PythonRuntime` 和 `NodeRuntime` 三种内置入口。

<!-- api:runtimes -->

模块 · `from best_sandbox import runtimes` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py)

> Built-in execution entry points selected by the host, in tool registration order.

<!-- /api -->

### core {#core}

定义会话、身份、存储、命令、执行结果和观测接口。

<!-- api:core -->

模块 · `from best_sandbox import core` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py)

> Public lifecycle, policy enforcement and versioned volume transactions.

<!-- /api -->

### config {#config}

定义配置加载与权限策略。

<!-- api:config -->

模块 · `from best_sandbox import config` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/config.py)

<!-- /api -->

### volumes {#volumes}

定义卷、挂载、容量常量及路径和摘要函数。

<!-- api:volumes -->

模块 · `from best_sandbox import volumes` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py)

> Only the trusted host receives these callbacks. All paths are relative.

<!-- /api -->

### backends {#backends}

定义后端、平台选择及配置工厂。

<!-- api:backends -->

模块 · `from best_sandbox import backends` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py)

> Native host transports. Guest programs receive no host credentials.

<!-- /api -->

### workspace {#module-workspace}

提供受信宿主的临时目录工具。

<!-- api:workspace -->

模块 · `from best_sandbox import workspace` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/workspace.py)

> Create auto-cleaned workspaces for trusted local Python code.

<!-- /api -->

## 签名依赖

### backends._Local {#backends-local}

仅为解释本地后端继承关系展示。使用公开的 [local_backend](#local-backend) 或具体后端类。`python` 默认为当前解释器。

<!-- api:backends._Local -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L118)

实例属性包括 `python`、`volume_mode`。

```python
class _Local(SandboxBackend):
    def __init__(self, *, volume_mode="sync", python=sys.executable): ...

    async def open(self, scope): ...
```

<!-- /api -->
