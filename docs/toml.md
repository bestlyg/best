---
title: TOML 字段参考
pageClass: api-reference api-index toml-index
---

# TOML 字段参考

[配置加载指南](./configuration#分层加载) · [Python SandboxConfig](./api/python/sandboxconfig) · [TypeScript SandboxConfig](./api/typescript/sandboxconfig)

两个 SDK 使用相同的 TOML 键名。搜索完整路径或字段名，例如 `backend.cube.idle_seconds`、`volume_mode`。星号代表自定义名称，如 `permissions.reports` 中的 `reports`。

<script setup>
import ApiLookup from './.vitepress/theme/ApiLookup.vue'
</script>

<ApiLookup language="toml" />

## 字段索引

点击字段查看类型、是否必填、默认值、取值限制和所在表的示例。主配置与管理员上限分别使用 [sandbox.schema.json](/sandbox.schema.json) 和 [requirements.schema.json](/requirements.schema.json)。

<!-- fields -->

### 应用与权限

- [sandbox.toml](./toml/sandbox) 主配置文件的顶层字段
  <span class="toml-links"><a href="./toml/sandbox.html#workspace-mode">workspace_mode</a> <a href="./toml/sandbox.html#workspace-commit">workspace_commit</a> <a href="./toml/sandbox.html#limits">limits</a> <a href="./toml/sandbox.html#limits-cpu-seconds">limits.cpu_seconds</a> <a href="./toml/sandbox.html#limits-memory-bytes">limits.memory_bytes</a> <a href="./toml/sandbox.html#limits-processes">limits.processes</a> <a href="./toml/sandbox.html#limits-file-bytes">limits.file_bytes</a> <a href="./toml/sandbox.html#limits-scratch-bytes">limits.scratch_bytes</a> <a href="./toml/sandbox.html#limits-workspace-bytes">limits.workspace_bytes</a> <a href="./toml/sandbox.html#limits-files">limits.files</a> <a href="./toml/sandbox.html#limits-timeout">limits.timeout</a> <a href="./toml/sandbox.html#limits-process-cache-bytes">limits.process_cache_bytes</a> <a href="./toml/sandbox.html#limits-execution-cache-bytes">limits.execution_cache_bytes</a> <a href="./toml/sandbox.html#limits-runner-cache-bytes">limits.runner_cache_bytes</a> <a href="./toml/sandbox.html#limits-cache-ttl-ms">limits.cache_ttl_ms</a> <a href="./toml/sandbox.html#limits-io-concurrency">limits.io_concurrency</a> <a href="./toml/sandbox.html#limits-io-inflight-bytes">limits.io_inflight_bytes</a> <a href="./toml/sandbox.html#limits-io-chunk-bytes">limits.io_chunk_bytes</a> <a href="./toml/sandbox.html#limits-volume-fallback-bytes">limits.volume_fallback_bytes</a> <a href="./toml/sandbox.html#limits-directory-page-entries">limits.directory_page_entries</a> <a href="./toml/sandbox.html#limits-volume-operations">limits.volume_operations</a> <a href="./toml/sandbox.html#limits-volume-entries">limits.volume_entries</a> <a href="./toml/sandbox.html#limits-transfer-seconds">limits.transfer_seconds</a> <a href="./toml/sandbox.html#limits-stderr-bytes">limits.stderr_bytes</a> <a href="./toml/sandbox.html#limits-output-bytes">limits.output_bytes</a> <a href="./toml/sandbox.html#runtimes">runtimes</a> <a href="./toml/sandbox.html#env">env</a> <a href="./toml/sandbox.html#backend">backend</a> <a href="./toml/sandbox.html#default-permissions">default_permissions</a> <a href="./toml/sandbox.html#permissions">permissions</a></span>
- [env](./toml/env) 脚本环境变量
  <span class="toml-links"><a href="./toml/env.html#env-name">env.&#42;</a></span>
- [permissions](./toml/permissions) 命名权限模板与继承
  <span class="toml-links"><a href="./toml/permissions.html#permissions-profile">permissions.&#42;</a> <a href="./toml/permissions.html#permissions-profile-extends">permissions.&#42;.extends</a> <a href="./toml/permissions.html#permissions-profile-network">permissions.&#42;.network</a> <a href="./toml/permissions.html#permissions-profile-filesystem">permissions.&#42;.filesystem</a></span>
- [permissions.*.network](./toml/network) 模板的网络权限
  <span class="toml-links"><a href="./toml/network.html#permissions-profile-network-mode">permissions.&#42;.network.mode</a> <a href="./toml/network.html#permissions-profile-network-allowed-domains">permissions.&#42;.network.allowed_domains</a></span>
- [permissions.*.filesystem](./toml/filesystem) 模板的文件权限
  <span class="toml-links"><a href="./toml/filesystem.html#permissions-profile-filesystem-deny-read">permissions.&#42;.filesystem.deny_read</a> <a href="./toml/filesystem.html#permissions-profile-filesystem-deny-write">permissions.&#42;.filesystem.deny_write</a></span>

### 执行后端

- [backend](./toml/backend) 后端选择与平台参数
  <span class="toml-links"><a href="./toml/backend.html#backend-type">backend.type</a> <a href="./toml/backend.html#backend-macos">backend.macos</a> <a href="./toml/backend.html#backend-linux">backend.linux</a> <a href="./toml/backend.html#backend-wsl">backend.wsl</a> <a href="./toml/backend.html#backend-projfs">backend.projfs</a> <a href="./toml/backend.html#backend-winfsp">backend.winfsp</a> <a href="./toml/backend.html#backend-docker">backend.docker</a> <a href="./toml/backend.html#backend-cube">backend.cube</a> <a href="./toml/backend.html#backend-e2b">backend.e2b</a> <a href="./toml/backend.html#backend-agentenv">backend.agentenv</a> <a href="./toml/backend.html#backend-microvm">backend.microvm</a></span>
- [backend.macos](./toml/macos) macOS 本机执行
  <span class="toml-links"><a href="./toml/macos.html#backend-macos-volume-mode">backend.macos.volume_mode</a> <a href="./toml/macos.html#backend-macos-runtime-paths">backend.macos.runtime_paths</a> <a href="./toml/macos.html#backend-macos-python">backend.macos.python</a></span>
- [backend.linux](./toml/linux) Linux 本机执行
  <span class="toml-links"><a href="./toml/linux.html#backend-linux-volume-mode">backend.linux.volume_mode</a></span>
- [backend.wsl](./toml/wsl) Windows 的 WSL2 执行
  <span class="toml-links"><a href="./toml/wsl.html#backend-wsl-distribution">backend.wsl.distribution</a> <a href="./toml/wsl.html#backend-wsl-volume-mode">backend.wsl.volume_mode</a></span>
- [backend.projfs](./toml/projfs) Windows 的 ProjFS 按需读取
  <span class="toml-links"><a href="./toml/projfs.html#backend-projfs-volume-mode">backend.projfs.volume_mode</a> <a href="./toml/projfs.html#backend-projfs-python">backend.projfs.python</a></span>
- [backend.winfsp](./toml/winfsp) Windows 的 WinFsp 实时读写
  <span class="toml-links"><a href="./toml/winfsp.html#backend-winfsp-volume-mode">backend.winfsp.volume_mode</a> <a href="./toml/winfsp.html#backend-winfsp-python">backend.winfsp.python</a></span>
- [backend.docker](./toml/docker) Docker 镜像执行
  <span class="toml-links"><a href="./toml/docker.html#backend-docker-image">backend.docker.image</a></span>
- [backend.microvm](./toml/microvm) MicroVM 与 SSH 连接
  <span class="toml-links"><a href="./toml/microvm.html#backend-microvm-host">backend.microvm.host</a> <a href="./toml/microvm.html#backend-microvm-ssh">backend.microvm.ssh</a> <a href="./toml/microvm.html#backend-microvm-port">backend.microvm.port</a> <a href="./toml/microvm.html#backend-microvm-identity-file">backend.microvm.identity_file</a> <a href="./toml/microvm.html#backend-microvm-volume-mode">backend.microvm.volume_mode</a></span>
- [backend.agentenv](./toml/agentenv) AgentENV 模板与客户端
  <span class="toml-links"><a href="./toml/agentenv.html#backend-agentenv-template">backend.agentenv.template</a> <a href="./toml/agentenv.html#backend-agentenv-cli">backend.agentenv.cli</a></span>
- [backend.e2b](./toml/e2b) E2B 模板与实例池
  <span class="toml-links"><a href="./toml/e2b.html#backend-e2b-template">backend.e2b.template</a> <a href="./toml/e2b.html#backend-e2b-api-key-file">backend.e2b.api_key_file</a> <a href="./toml/e2b.html#backend-e2b-volume-mode">backend.e2b.volume_mode</a> <a href="./toml/e2b.html#backend-e2b-idle-seconds">backend.e2b.idle_seconds</a> <a href="./toml/e2b.html#backend-e2b-max-instances">backend.e2b.max_instances</a></span>
- [backend.cube](./toml/cube) Cube 服务地址与实例池
  <span class="toml-links"><a href="./toml/cube.html#backend-cube-template">backend.cube.template</a> <a href="./toml/cube.html#backend-cube-api-key-file">backend.cube.api_key_file</a> <a href="./toml/cube.html#backend-cube-volume-mode">backend.cube.volume_mode</a> <a href="./toml/cube.html#backend-cube-idle-seconds">backend.cube.idle_seconds</a> <a href="./toml/cube.html#backend-cube-max-instances">backend.cube.max_instances</a> <a href="./toml/cube.html#backend-cube-endpoint">backend.cube.endpoint</a> <a href="./toml/cube.html#backend-cube-sandbox-url">backend.cube.sandbox_url</a></span>

### 管理员策略

- [requirements.toml](./toml/requirements) 管理员权限上限
  <span class="toml-links"><a href="./toml/requirements.html#network">network</a> <a href="./toml/requirements.html#network-mode">network.mode</a> <a href="./toml/requirements.html#network-allowed-domains">network.allowed_domains</a> <a href="./toml/requirements.html#filesystem">filesystem</a> <a href="./toml/requirements.html#filesystem-deny-read">filesystem.deny_read</a> <a href="./toml/requirements.html#filesystem-deny-write">filesystem.deny_write</a></span>

<!-- /fields -->
