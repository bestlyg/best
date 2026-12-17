export const sources = [
  {
    name: "HTTP",
    icon: "globe",
    volume: "HttpVolume",
    link: "/volumes/http",
    text: "把应用授权的 URL 映射成订单表，访问令牌留在宿主。",
  },
  {
    name: "S3",
    icon: "db",
    volume: "OpenDALVolume",
    link: "/volumes/opendal",
    text: "用 OpenDAL 将 S3 对象挂到同一路径，脚本无需配置存储客户端。",
  },
  {
    name: "Git",
    icon: "git",
    volume: "GitVolume",
    link: "/volumes/git",
    text: "从指定提交读取订单表，固定输入版本，便于复现实验。",
  },
] as const;
export const targets = [
  {
    name: "Cube",
    icon: "cube",
    mode: "FUSE",
    execution: "远程执行",
    link: "/backend/cube",
    text: "在 Linux 虚拟机内按需打开文件，执行模块将读取请求转发给宿主。",
  },
  {
    name: "Docker",
    icon: "box",
    mode: "Sync",
    execution: "容器执行",
    link: "/backend/docker",
    text: "先同步授权文件，再由宿主启动容器。脚本完成后按提交策略回写。",
  },
  {
    name: "自有服务",
    icon: "server",
    mode: "SyncBackend",
    execution: "自有服务",
    link: "/backend/sync",
    text: "向已有隔离服务交付文件字节，取回它返回的变更。服务自行隔离和回收任务。",
  },
] as const;
