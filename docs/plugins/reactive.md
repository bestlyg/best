# 接入 RxPY 和 RxJS

需要让多个订阅者独立处理同一批事件，或者在时间窗口内聚合指标时，可以把[生命周期事件](./events)转发给应用自己的 `Subject`。只按状态计数时，直接使用[执行结束钩子](./plugin#组合日志和指标)即可。

## 优势与限制

- **优势**　Python 的 RxPY 和 TypeScript 的 RxJS 都能从同一事件源派生多条订阅。例如一条统计每分钟失败数，另一条只关注超时。
- **限制**　这是应用层接法。两端都要另装对应依赖，管理订阅和队列。同步订阅者过慢会拖延沙箱调用。
- **如何选择**　已有响应式管线或需要多路时间窗口聚合时再引入。只有一个计数器时，直接注册[专用钩子](./plugin)即可。

## 在应用中安装

两个 SDK 均无响应式库依赖。下面的命令在自己的应用目录执行。仓库里的独立示例已经声明了对应依赖。

::: code-group
```sh [Python]
uv add reactivex
```
```sh [TypeScript]
pnpm add rxjs
```
:::

## 仅订阅执行失败

先订阅，再把 `Subject` 连接到通用钩子，以便收到第一条 `session.open`。示例提交两次请求，`true` 成功，`exit 7` 失败。过滤后只剩调用 ID 为 `bad` 的结束事件，因此输出 `reactive 1 failed`。若还要统计超时，可把 `timed_out` 加入过滤条件。

::: code-group

<<< ../../examples/reactive-py/main.py{python} [Python]

<<< ../../examples/reactive-ts/main.ts{ts} [TypeScript]

:::

进入 `examples/reactive-py` 执行 `uv run --locked python main.py`，或进入 `examples/reactive-ts` 执行 `pnpm start`。首次安装见[验证与发布](../testing)。

## 订阅的生命周期

- 订阅属于宿主应用。共享一个 `Subject` 时，在最后一个会话关闭后再发送完成通知。随后释放订阅，避免保留应用对象。
- 本例的 `Subject` 只分发订阅后到达的事件。执行失败是带有 `status` 的普通事件，可以继续接收后续调用。不要把单次脚本失败转成流的终止错误。
- 默认分发是同步的。耗时订阅者会拖慢沙箱调用。需要异步上报时，由宿主设置队列容量、丢弃策略和关闭时的等待上限。单独引入 `Subject` 不会自动限制积压。
