# Volume 文件卷

卷为一组文件提供统一的读写接口。应用可以把内存数据、本地目录或 HTTP 响应交给同一段分析脚本。脚本只知道文件名，宿主持有数据来源和访问凭据。

卷决定数据来源。脚本运行前是否复制全部文件、什么时候提交写入，见[选择挂载模式](./modes)。

## 如何选择

| 数据从哪里来 | 使用哪种卷 | 数据能保留多久 |
|---|---|---|
| 本次请求生成的小文件 | [MemoryVolume](./memory) | 由内存对象的生命周期决定 |
| 宿主已有的受信目录 | [DirectoryVolume](./directory) | 跟随宿主文件存储 |
| 固定、已审核的下载地址 | [HttpVolume](./http) | 每次读取取决于源站 |
| S3 等 OpenDAL 服务 | [OpenDALVolume](./opendal) | 跟随对应的存储服务 |
| 数据库或业务接口 | [自定义卷](./custom) | 由应用控制 |

## 从原始数据到脚本视图

[VFS](./vfs) 根据[挂载表](./vfs#bindings)把多个卷组成一个文件视图。传入 `{"/input": source}` 后，宿主查询 `/input/plan.txt` 时，会话先核对[权限](../concepts/permissions)和[卷能力](./capabilities)，再让 `source` 读取 `plan.txt`。宿主直接调用卷的底层方法时不经过会话策略，因此面向用户的读写入口应走 Session。

脚本运行时，[Sync](./sync) 在启动前读取可见文件，macOS 默认的 [WebDAV](./webdav)、原生 Windows 的 [ProjFS](../backend/projfs) 和 Linux 默认的 [FUSE](./fuse) 在实际访问时请求文件内容。脚本中同样可以写 `cat input/plan.txt`。物理目录默认同步，工作区可选[增量传输](../concepts/workspace#传输与提交)。

## 实现接口前先确定语义

一个只读卷至少实现 `listdir` / `listDir` 和 `read`。目录条目以 `/` 结尾，文件返回字节。`stat` 可以提供文件大小和版本。要支持修改已有文件，还要提供有版本检查的 `commit`。

如果脚本只需要一份汇总数据，先在宿主生成小文件并挂载内存卷。只有需要动态列举、分段读取或写回源系统时，才需要实现新的提供方。
