---
title: backends · Python API
pageClass: api-reference api-detail
---

# backends {#backends}

[Python API](../python) · [根包模块](../python#根包模块)

定义后端、平台选择及配置工厂。

<!-- api:backends -->

模块 · `from best_sandbox import backends` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py)

> Native host transports. Guest programs receive no host credentials.

## 模块成员

- [SandboxBackend](./sandboxbackend)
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
- [CustomBackend](./custombackend)
- [backends.backend_from_config](./backends-backend-from-config)
- [backends._Local](./backends-local)

<!-- /api -->
