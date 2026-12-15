# 卷、命令与插件

从“谁发起操作”开始选择。脚本希望读文件、应用希望请求接口、运维希望记录耗时，这三种场景需要的授权范围不同。

| 场景 | 扩展点 | 谁负责安全检查 |
|---|---|---|
| 让脚本读取一份数据 | [Volume](./volumes/volume) 和 [挂载表](./volumes/vfs#bindings) | 宿主选取数据，SDK 检查路径和能力 |
| 脚本需要请求一次受限计算 | [Command](./plugins/command) | Pydantic 或 Zod 校验输入与输出，处理器检查访问权 |
| 宿主需要查询或提交业务数据 | [Service](./plugins/service) | 服务处理器执行鉴权 |
| 需要统计失败率或计算耗时 | [生命周期插件](./plugins/plugin) | 插件选择需要的事件和字段 |
| 需要接入现有日志框架 | [日志插件](./plugins/logger) | 宿主负责脱敏与保存 |
| 多个订阅者需要过滤或聚合事件 | [RxPY 和 RxJS](./plugins/reactive) | 宿主管理订阅、缓冲与释放 |
| 应用已有计算资源 | [CustomBackend](./backend/custom) | 后端实现隔离、执行与释放 |

## 文件卷

固定的小文件适合[内存卷](./volumes/memory)。已有本地数据可以使用[目录卷](./volumes/directory)，有限的下载地址可以交给 [HttpVolume](./volumes/http)。

### 用接口提供虚拟文件

需要让脚本按目录浏览数据，或把编辑结果写回业务系统时，阅读[自定义卷](./volumes/custom)。先决定是否允许修改，再实现版本校验。

## Command 与 Service

脚本调用 `quote --quantity 2` 时，SDK 解析命名选项并交给输入模型校验。处理器收到订单对象，输出模型决定返回给脚本的报价。参见[命令定义和示例](./plugins/command)。若任务结束后需要写入业务数据库，让应用核对结果后再调用 `session.call`。两者都能取得[调用上下文](./concepts/scope)，只有命令会进入脚本的搜索路径。

## 生命周期插件

在 `Sandbox.create` 的 `plugins` 中组合多个插件。每个插件都可以订阅全部[生命周期事件](./plugins/events)或只处理某个阶段。例如用日志插件写入 JSON，同时在执行结束时统计错误率。钩子抛出异常不会阻止脚本执行，授权与配额检查应放在任务入口。

## 自定义 Backend

当业务需要接入现有的计算平台时，先实现[执行句柄](./backend/custom)，再根据[运行协议](./concepts/protocol)处理文件树和回调。若希望已有工具把命令交给沙箱执行，参见[框架接入](./harness)。
