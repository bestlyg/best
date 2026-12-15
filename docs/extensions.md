# 卷、命令与插件

从“谁发起操作”开始选择。脚本希望读文件、应用希望请求接口、运维希望记录耗时，这三种场景需要的授权范围不同。

| 场景 | 扩展点 | 谁负责安全检查 |
|---|---|---|
| 让脚本读取一份数据 | [Volume](./volumes/volume) 和 [Mount](./volumes/mount) | 宿主选取数据，SDK 检查路径和能力 |
| 脚本需要请求一次受限计算 | [Command](./plugins/command) | 命令处理器检查参数与身份 |
| 宿主需要查询或提交业务数据 | [Service](./plugins/service) | 服务处理器执行鉴权 |
| 需要统计失败率或计算耗时 | [Observer](./plugins/observer) | 事件接收器控制采集字段 |
| 需要接入现有日志框架 | [Logger](./plugins/logger) | 日志接收器处理脱敏与保存 |
| 多个系统都需要事件 | [Plugins](./plugins/plugin) | 应用配置接收器与生命周期 |
| 应用已有计算资源 | [CustomBackend](./backend/custom) | 后端实现隔离、执行与释放 |

## 文件卷

固定的小文件适合[内存卷](./volumes/memory)。已有本地数据可以使用[目录卷](./volumes/directory)，有限的下载地址可以交给 [HttpVolume](./volumes/http)。

### 用接口提供虚拟文件

需要让脚本按目录浏览数据，或把编辑结果写回业务系统时，阅读[自定义卷](./volumes/custom)。先决定是否允许修改，再实现版本校验。

## Command 与 Service

例如脚本只需要知道本次执行编号，可以公开一个 `job_label` 命令。若任务结束后需要写入业务数据库，让应用核对结果后再调用 `session.call`。两者都能取得[调用上下文](./concepts/scope)，只有命令会进入脚本的搜索路径。

## Observer 与 Logger

Observer 收到结构化对象，Logger 收到同一事件的 JSON 文本。对一条事件做多种处理时，可在 `plugins` 中组合多个接收器。观测回调的异常不会阻止执行，授权与配额检查应放在任务入口。

## 自定义 Backend

当业务需要接入现有的计算平台时，先实现[执行句柄](./backend/custom)，再根据[运行协议](./concepts/protocol)处理文件树和回调。若只是希望让某个框架发现沙箱工具，参见[框架接入](./harness)。
