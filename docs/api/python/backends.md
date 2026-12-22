---
title: backends · Python API
pageClass: api-reference api-detail
---

# backends {#backends}

[Python API](../python) · [根包模块](../python#根包模块)

定义后端、平台选择及配置工厂。

<!-- api:backends -->

模块 · `from best_sandbox import backends` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py)

> Native host transports. Guest programs receive no host credentials.

## 模块成员

- [SandboxBackend](./sandboxbackend)
- [BackendExecution](./backendexecution)
- [backends.diagnose_backend](./diagnose-backend)
- [backends.ExecutionPipe](./executionpipe)
- [backends.execute_process](./execute-process)
- [backends.prepare_guest](./prepare-guest)
- [backends.stage_files](./stage-files)
- [backends.collect_files](./collect-files)
- [local_backend](./local-backend)
- [MacOSSandboxBackend](./macossandboxbackend)
- [LinuxSandboxBackend](./linuxsandboxbackend)
- [WSLBackend](./wslbackend)
- [ProjFSBackend](./projfsbackend)
- [WinFspBackend](./winfspbackend)
- [DockerSandboxBackend](./dockersandboxbackend)
- [MicroVMBackend](./microvmbackend)
- [AgentEnvBackend](./agentenvbackend)
- [E2BSandboxBackend](./e2bsandboxbackend)
- [CubeSandboxBackend](./cubesandboxbackend)
- [backends.backend_from_config](./backends-backend-from-config)

<!-- /api -->
