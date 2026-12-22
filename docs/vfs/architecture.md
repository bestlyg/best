# 架构与路径

BestVFS 在应用进程里把路径解析成对卷的调用。Python 和 TypeScript 各自运行，不需要另一个语言环境。应用负责挑选数据源和确定使用者有权访问的范围。

## 一次读取如何找到文件

假设应用把 `GitVolume` 与 `MemoryVolume` 合并到 `/project`。读取 `/project/docs/guide.md` 时，路径在各层的含义不同。

```text
应用读取 /project/docs/guide.md
    │
    ▼
VirtualFileSystem  检查绝对路径和权限，匹配 /project
    │
    ▼
UnionVolume        解析 docs/guide.md，检查同名冲突
    ├── GitVolume       docs/guide.md   ← 读取这个文件
    └── MemoryVolume    docs/notes.md
```

1. 文件系统在原始绝对路径上检查拒绝规则，不允许通过 `..`、反斜杠或空路径段绕过目录范围。
2. 挂载表把顶层名称 `/project` 解析为一个卷。卷接收相对路径 `docs/guide.md`。卷内根目录使用空字符串。
3. 视图查找来源。严格合并时，如果两个来源同时存在这个文件，将报告冲突。合并目录时无需读取全部文件正文。
4. 来源卷按调用的字节上限返回数据。文本接口按 UTF-8 解码，二进制内容用 `download` 或[分块读取](./io)。

## 挂载表和对象生命周期

挂载表是顶层绝对路径到 `Volume` 实例的映射。默认没有挂载。可以使用 `/docs`、`/assets` 等名称，但不能把 `/docs/team` 作为另一个挂载点。要表现多级目录，用 [CompositeVolume 或 SubVolume](./volumes) 构造子树。

| 操作 | 结果 |
| --- | --- |
| 创建文件系统 | 复制挂载表，保留卷引用。更改调用方的映射不会改变已有文件树 |
| 挂载同名路径 | 拒绝重复注册。先卸载已有路径才能换卷 |
| 多棵树共享同一实例 | 读写指向同一份底层数据，彼此的路径过滤规则可以不同 |
| 卸载卷 | 解除当前树的路径绑定。应用仍负责关闭网络客户端等外部资源 |
| 结束应用 | 内存卷内容随实例释放。需要持久化时使用目录、数据库或显式快照 |

## 需要系统路径时

应用可以直接在 Python 或 Node 中调用 [文件 API](./api)。这些逻辑路径不会自动出现在宿主系统的文件管理器中。若希望命令行脚本也能按路径打开文件，可把已有文件树[交给 BestSandbox](./sandbox)，再选择执行后端和挂载模式。

源码模块与调用时序见[开发者架构说明](https://github.com/bestlyg/best/blob/main/packages/vfs/docs/architecture.md)。
