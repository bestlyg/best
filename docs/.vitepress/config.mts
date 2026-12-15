import { defineConfig, type DefaultTheme } from "vitepress";
import { apiCatalog } from "../../scripts/api_catalog.mjs";

const api = [
  { text: "TypeScript API", link: "/api/typescript" },
  { text: "Python API", link: "/api/python" },
];

const sidebar: DefaultTheme.SidebarItem[] = [
  {
    text: "上手",
    items: [
      { text: "快速接入", link: "/guide" },
      { text: "架构与执行流程", link: "/architecture" },
      { text: "Playground", link: "/playground" },
    ],
  },
  { text: "API 参考", collapsed: false, items: api },
  {
    text: "接入 Agent 框架",
    collapsed: false,
    items: [
      { text: "选择接入方式", link: "/harness" },
      { text: "LangChain", link: "/agents/langchain" },
      { text: "DeepSeek Harness", link: "/agents/dsh" },
      { text: "Pi Agent", link: "/agents/piagent" },
    ],
  },
  {
    text: "深入使用",
    collapsed: false,
    items: [
      { text: "按任务查找文档", link: "/advanced" },
      { text: "Sandbox · 应用入口", link: "/concepts/sandbox" },
      { text: "Identity · 隔离键", link: "/concepts/identity" },
      { text: "Session · 会话", link: "/concepts/session" },
      { text: "Scope · 调用上下文", link: "/concepts/scope" },
      { text: "执行脚本", link: "/concepts/execution" },
      { text: "Env · 环境变量", link: "/concepts/environment" },
      { text: "取消调用", link: "/concepts/cancellation" },
      { text: "Storage · 存储键", link: "/concepts/storage" },
      { text: "Workspace · 工作区", link: "/concepts/workspace" },
      { text: "文件操作", link: "/concepts/files" },
      { text: "工作区快照与恢复", link: "/concepts/archive" },
    ],
  },
  {
    text: "卷与挂载",
    collapsed: true,
    items: [
      { text: "VFS · 虚拟文件系统", link: "/volumes/vfs" },
      { text: "Volume · 文件卷", link: "/volumes/volume" },
      { text: "Capabilities · 卷能力", link: "/volumes/capabilities" },
      { text: "MemoryVolume · 内存", link: "/volumes/memory" },
      { text: "DirectoryVolume · 目录", link: "/volumes/directory" },
      { text: "HttpVolume · 远程文件", link: "/volumes/http" },
      { text: "OpenDALVolume · 对象存储", link: "/volumes/opendal" },
      { text: "自定义卷", link: "/volumes/custom" },
      { text: "Sync · 同步回写", link: "/volumes/sync" },
      { text: "WebDAV · 按需读取", link: "/volumes/webdav" },
      { text: "FUSE · 按需访问", link: "/volumes/fuse" },
    ],
  },
  {
    text: "配置与安全",
    collapsed: true,
    items: [
      { text: "SandboxConfig · 配置", link: "/configuration" },
      { text: "TOML 字段参考", link: "/toml" },
      { text: "Permissions · 权限", link: "/concepts/permissions" },
      { text: "隔离边界", link: "/concepts/isolation" },
    ],
  },
  {
    text: "宿主扩展",
    collapsed: true,
    items: [
      { text: "选择扩展点", link: "/extensions" },
      { text: "Command · 脚本命令", link: "/plugins/command" },
      { text: "Service · 宿主服务", link: "/plugins/service" },
      { text: "SandboxPlugin · 生命周期插件", link: "/plugins/plugin" },
      { text: "生命周期事件", link: "/plugins/events" },
      { text: "日志插件", link: "/plugins/logger" },
      { text: "接入 RxPY 和 RxJS", link: "/plugins/reactive" },
    ],
  },
  {
    text: "执行后端",
    collapsed: true,
    items: [
      { text: "Backend · 后端选型", link: "/backends" },
      { text: "macOS · Seatbelt", link: "/backend/macos" },
      { text: "Linux · Bubblewrap", link: "/backend/linux" },
      { text: "Windows · WSL2", link: "/backend/wsl" },
      { text: "Windows · ProjFS", link: "/backend/projfs" },
      { text: "Windows · WinFsp", link: "/backend/winfsp" },
      { text: "Docker", link: "/backend/docker" },
      { text: "Cube", link: "/backend/cube" },
      { text: "E2B", link: "/backend/e2b" },
      { text: "实例池与复用", link: "/backend/pool" },
      { text: "MicroVM · SSH", link: "/backend/microvm" },
      { text: "AgentENV", link: "/backend/agentenv" },
      { text: "自定义后端", link: "/backend/custom" },
      { text: "Runner · 运行协议", link: "/concepts/protocol" },
    ],
  },
  {
    text: "验证与交付",
    collapsed: true,
    items: [
      { text: "测试与实机验证", link: "/testing" },
      { text: "构建与发布", link: "/release" },
    ],
  },
];

function tomlSidebar(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: "TOML 字段参考",
      items: [
        { text: "全部字段", link: "/toml" },
        { text: "加载与合并配置", link: "/configuration" },
      ],
    },
    ...apiCatalog("toml").map(({ title, items }) => ({
      text: title,
      items: items.map(({ key, slug, summary }) => ({
        text: key,
        docFooterText: summary,
        link: "/toml/" + slug,
      })),
    })),
  ];
}

function apiSidebar(language: string): DefaultTheme.SidebarItem[] {
  const label = language === "python" ? "Python" : "TypeScript";
  return [
    {
      text: label + " API",
      items: [
        { text: "全部符号", link: "/api/" + language },
        { text: "返回指南", link: "/guide" },
      ],
    },
    ...apiCatalog(language).map(({ title, items }, i) => ({
      text: title,
      collapsed: i !== 0,
      items: items.map(({ key, slug }) => ({
        text: key.split(".").at(-1),
        docFooterText: key,
        link: "/api/" + language + "/" + slug,
      })),
    })),
  ];
}

export default defineConfig({
  lang: "zh-CN",
  title: "BestSandbox",
  description: "为 Python 和 TypeScript 提供一致的沙箱会话、文件卷和执行后端。",
  base: "/best-sandbox/",
  lastUpdated: true,
  head: [["link", { rel: "icon", href: "/best-sandbox/mark.svg" }]],
  themeConfig: {
    logo: "/mark.svg",
    nav: [
      { text: "指南", link: "/guide" },
      {
        text: "深入使用",
        link: "/advanced",
        activeMatch:
          "^/(advanced|concepts/|volumes/|plugins/|extensions|configuration)",
      },
      {
        text: "框架接入",
        link: "/harness",
        activeMatch: "^/(agents/|harness)",
      },
      { text: "后端", link: "/backends", activeMatch: "^/backend" },
      { text: "TOML", link: "/toml", activeMatch: "^/toml" },
      { text: "API", activeMatch: "^/api/", items: api },
      { text: "Playground", link: "/playground" },
      { text: "v0.3.0", link: "/release" },
    ],
    socialLinks: [
      { icon: "github", link: "https://github.com/bestlyg/best-sandbox" },
    ],
    sidebar: {
      "/toml": tomlSidebar(),
      "/api/python": apiSidebar("python"),
      "/api/typescript": apiSidebar("typescript"),
      "/": sidebar,
    },
    search: {
      provider: "local",
      options: {
        translations: {
          button: { buttonText: "搜索文档", buttonAriaLabel: "搜索文档" },
          modal: {
            noResultsText: "未找到相关文档",
            resetButtonTitle: "清空搜索",
            displayDetails: "显示详细内容",
            backButtonTitle: "返回",
            footer: {
              selectText: "选择",
              navigateText: "切换",
              closeText: "关闭",
            },
          },
        },
      },
    },
    outline: { level: [2, 3], label: "本页内容" },
    sidebarMenuLabel: "文档目录",
    returnToTopLabel: "返回顶部",
    docFooter: { prev: "上一页", next: "下一页" },
    footer: {
      message: "BestSandbox · MIT License",
      copyright: "Copyright © bestlyg",
    },
  },
});
