---
pageType: home
hero:
  name: BestSandbox
  text: 给每个任务独立的工作区
  tagline: 用 Python 或 TypeScript 挂载文件、注册命令，在本地、容器或远程虚拟机中运行代码。
  image:
    src: /workspace.svg
    alt: 终端与文件卷组成的独立沙箱工作区
  actions:
    - theme: brand
      text: 快速接入
      link: /guide
    - theme: alt
      text: 核心概念
      link: /concepts
    - theme: alt
      text: Playground
      link: /playground
features:
  - title: 会话内连续执行
    span: 3
    details: Bash 写下的文件可以交给下一条 Python 或 TypeScript 脚本处理。默认工作区随会话释放，也可以挂载自己的持久卷。
    link: /concepts/session
  - title: 把 API 挂成目录
    span: 3
    details: 通过 Volume 实现按需读取和版本校验，分别控制列举、读取、修改和新建等权限。
    link: /volumes/custom
  - title: 选择执行位置
    span: 3
    details: 在 Seatbelt、Bubblewrap、Docker 与远端虚拟机之间选择。每个后端都列出环境要求和限制。
    link: /backends
  - title: 接入 Agent 框架
    span: 3
    details: 保留 LangChain、DeepSeek Harness 和 Pi Agent 里的工具名与参数，把现有 bash 命令交给沙箱执行。
    link: /harness
---
