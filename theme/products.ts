// Shared by the site navigation and the product directory.
export const products = [
  {
    name: "BestVFS",
    path: "/vfs",
    guide: "/vfs/guide",
    type: "虚拟文件系统",
    description:
      "将目录、HTTP、Git 和对象存储挂到一棵文件树。用统一的路径搜索、读取和写入文件。",
    activeMatch: "^/vfs(?:/|$)",
  },
  {
    name: "BestSandbox",
    path: "/sandbox",
    guide: "/guide",
    type: "沙箱桥接层",
    description:
      "把授权文件交给脚本，在本机、容器或云端运行代码。管理会话、资源限制和结果写回。",
    activeMatch:
      "^/(sandbox|guide|advanced|architecture|development|dependencies|configuration|extensions|volumes|plugins|testing|release|concepts|agents|harness|backend|backends|api|toml|playground|configurator)(?:/|$)",
  },
  {
    name: "BestMemory",
    path: "/memory",
    guide: "/memory/guide",
    type: "记忆引擎",
    description:
      "让 Agent 跨会话找回有依据的记忆。追溯原始消息，处理更正与撤回，按权限交付结果。",
    activeMatch: "^/memory(?:/|$)",
  },
  {
    name: "BestStore",
    path: "/store",
    guide: "/store/guide",
    type: "版本化存储",
    description:
      "给每个任务独立的文件分支。比较修改、处理冲突，把选中的结果合回主分支。",
    activeMatch: "^/store(?:/|$)",
  },
];
