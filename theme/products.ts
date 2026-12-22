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
];
