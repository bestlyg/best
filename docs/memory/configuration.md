# 配置文件与留存策略

先按[预设与模型依赖](./presets)选定运行方式。配置文件决定实例启动时加载哪些组件；每次调用的空间、版本条件和上下文预算另见[写入与查询参数](./parameters)。

## 共享离线配置

把下方配置保存为 `memory.toml`。它选用离线经历处理器，使用独立的内存卷保存派生正文。源消息和语义元数据仍由语义存储管理，进程结束后数据释放。

```toml
preset = "advanced"
files = "bodies"

[bindings.bodies]
plugin_id = "memory.files"

[connections.inline.policy]
persist_reference = true
persist_content = true
index_content = true
persist_derivations = true
```

Python 应用通过上下文管理器控制运行时生命周期。

```python
from best_memory import BestMemory

async with BestMemory(config_file="memory.toml", environ={}) as app:
    print(app.describe()["preset"])
```

Node 配置入口按需加载 `smol-toml` 和 `zod`。开发工作区已经安装这两个依赖。

```ts
import { openMemory } from "best-memory/config";

const session = await openMemory({ configFile: "memory.toml", environ: {} });
try {
  console.log(session.app.describe().preset);
} finally {
  await session.close();
}
```

### 覆盖顺序

使用配置入口时，程序参数优先于环境变量 `BEST_MEMORY_CONFIG` 中的 JSON 对象，环境变量优先于 TOML。没有传入文件路径时可使用 `BEST_MEMORY_CONFIG_FILE`。上面的空环境映射会阻止读取宿主环境。Node 的 `new BestMemory()` 直接使用代码配置，不会隐式读取部署文件。

具名表按名称合并，数组整体替换。更换插件会移除前一个插件的选项和依赖。更换来源提供方会移除原连接参数，保留已设置的留存策略。只有可信宿主应当控制这些输入。

### 来源连接

| TOML 字段 | 默认值 | 作用 |
| --- | --- | --- |
| `persist_reference` | `true` | 允许登记精确来源版本。关闭后不能持久观察该连接 |
| `persist_content` | `true` | 允许保留原文。关闭后要通过外部提供方回读，内联来源无法恢复原文 |
| `index_content` | `true` | 允许对内容建立检索索引。若禁止保留正文，也要明确配置索引与派生策略 |
| `persist_derivations` | `true` | 允许用来源形成持久记忆 |
| `recheck_access_on_use` | `false` | 使用时重新向来源提供方确认可见性与版本 |

如果外部授权经常变动，应使用能按主体回读当前版本的来源提供方。仅修改一个开关无法给内联来源添加外部权限系统。

## 可选 HTTP 服务

部署为独立服务时，仍由宿主加载上述配置。身份和可读写空间由服务端逐请求解析，不能写成一份所有客户端共用的授权。接下来可以[创建服务](./http)、[查请求路径](./http#endpoints)或[检查私有化部署条件](./deployment)。
