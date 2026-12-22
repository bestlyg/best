# 后端探针 · TypeScript

默认读取本目录的 `sandbox.toml`，验证挂载、执行、回写和新会话隔离。macOS 默认通过系统 WebDAV 读取输入卷，无需 macFUSE。Linux 和 WSL2 使用同步模式。

使用 pnpm、Node.js 22.19 以上版本。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

要先检查后端条件，运行 `pnpm start --diagnose`。也可追加受信的 TOML 文件路径。该模式只打印 `passed`、`missing` 和 `manual`，有缺失项时退出码为 1。它会读取配置所需的本地文件，不创建会话、不访问远端。以下输出对应正常执行模式。

预期输出

```text
macos ok
```

Linux 上预期为 `linux ok`。Windows 默认使用 WSL2，预期为 `wsl ok`。要检查按需读取，请从本目录运行下表中的命令。

| 命令 | 运行条件 | 预期输出 |
|---|---|---|
| `pnpm start ../../contracts/wsl.toml` | 默认 WSL2 发行版已配置 Bubblewrap 和 Linux FUSE，Node 能加载 Linux 版 koffi | `wsl ok` |
| `pnpm start ../../contracts/projfs.toml` | 启用 Client-ProjFS，临时目录位于本地 NTFS | `projfs ok` |
| `pnpm start ../../contracts/winfsp.toml` | WinFsp 2.x、本地 NTFS、目录符号链接权限和一个空闲盘符 | `winfsp ok` |

两个原生后端都需要 AppContainer 能读取 Git for Windows 的 Bash 和 Node.js，宿主 SDK 需要 Windows 版 koffi。探针将结果写入工作区。要验证实时卷写入和脚本失败后的行为，参见[Windows 实机验证](../../docs/testing.mdx#windows-validation)。

可运行 `pnpm start /path/to/backend.toml` 切换后端。仅在已配置空闲保留的云端模板上追加 `--reuse` 检查实例复用。访问远端可能产生费用。

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/testing.mdx) · [所有示例](../README.md)
