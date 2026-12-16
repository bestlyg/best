import { defineConfig, type DefaultTheme } from "vitepress";
import { apiCatalog } from "../../scripts/api_catalog.mjs";

const references = [
  { text: "Python API", link: "/api/python" },
  { text: "TypeScript API", link: "/api/typescript" },
  { text: "TOML 字段", link: "/toml" },
];

function chapter(
  text: string,
  pages: [string, string][],
  collapsed = true,
): DefaultTheme.SidebarItem {
  return {
    text,
    collapsed,
    items: pages.map(([text, link]) => ({ text, link })),
  };
}

const sidebar: DefaultTheme.SidebarItem[] = [
  chapter(
    "开始使用",
    [
      ["快速接入", "/guide"],
      ["核心概念与实现", "/concepts"],
      ["按任务查找", "/advanced"],
    ],
    false,
  ),
  chapter("沙箱与会话", [
    ["沙箱入口", "/concepts/sandbox"],
    ["会话生命周期", "/concepts/session"],
    ["隔离键", "/concepts/identity"],
    ["调用上下文", "/concepts/scope"],
  ]),
  chapter("脚本执行", [
    ["运行时与执行环境", "/concepts/runtime"],
    ["执行脚本", "/concepts/execution"],
    ["环境变量", "/concepts/environment"],
    ["取消调用", "/concepts/cancellation"],
  ]),
  chapter("工作区与文件", [
    ["工作区", "/concepts/workspace"],
    ["文件操作", "/concepts/files"],
    ["快照与恢复", "/concepts/archive"],
    ["存储键", "/concepts/storage"],
  ]),
  chapter("虚拟文件系统", [
    ["路径与挂载表", "/volumes/vfs"],
    ["选择文件卷", "/volumes/volume"],
    ["卷能力", "/volumes/capabilities"],
    ["内存卷", "/volumes/memory"],
    ["目录卷", "/volumes/directory"],
    ["HTTP 文件卷", "/volumes/http"],
    ["OpenDAL 对象存储", "/volumes/opendal"],
    ["自定义卷", "/volumes/custom"],
  ]),
  chapter("挂载模式", [
    ["选择挂载模式", "/volumes/modes"],
    ["缓存与 I/O 限制", "/volumes/budgets"],
    ["Sync 同步回写", "/volumes/sync"],
    ["WebDAV 按需读取", "/volumes/webdav"],
    ["FUSE 按需访问", "/volumes/fuse"],
  ]),
  chapter("配置与安全", [
    ["加载与合并配置", "/configuration"],
    ["权限策略", "/concepts/permissions"],
    ["隔离边界", "/concepts/isolation"],
  ]),
  chapter("Agent 接入", [
    ["绑定已有工具", "/harness"],
    ["LangChain", "/agents/langchain"],
    ["DeepSeek Harness", "/agents/dsh"],
    ["Pi Agent", "/agents/piagent"],
  ]),
  chapter("宿主扩展", [
    ["选择扩展点", "/extensions"],
    ["脚本命令", "/plugins/command"],
    ["宿主服务", "/plugins/service"],
    ["生命周期插件", "/plugins/plugin"],
    ["事件与状态", "/plugins/events"],
    ["日志插件", "/plugins/logger"],
    ["RxPY 与 RxJS", "/plugins/reactive"],
  ]),
  chapter("执行后端", [
    ["选择执行后端", "/backends"],
    ["macOS 与 Seatbelt", "/backend/macos"],
    ["Linux 与 Bubblewrap", "/backend/linux"],
    ["Windows 与 WSL2", "/backend/wsl"],
    ["Windows 与 ProjFS", "/backend/projfs"],
    ["Windows 与 WinFsp", "/backend/winfsp"],
    ["Docker", "/backend/docker"],
  ]),
  chapter("远程执行", [
    ["E2B", "/backend/e2b"],
    ["Cube", "/backend/cube"],
    ["实例池与复用", "/backend/pool"],
    ["MicroVM 与 SSH", "/backend/microvm"],
    ["AgentENV", "/backend/agentenv"],
  ]),
  chapter("架构与开发", [
    ["架构与执行流程", "/architecture"],
    ["参与开发", "/development"],
    ["Runner 运行协议", "/concepts/protocol"],
    ["自定义后端", "/backend/custom"],
    ["测试与实机验证", "/testing"],
    ["构建与发布", "/release"],
  ]),
  { text: "参考手册", collapsed: true, items: references },
];

function referenceSidebar(language: string): DefaultTheme.SidebarItem[] {
  const toml = language === "toml";
  const root = toml ? "/toml" : "/api/" + language;
  return [
    {
      text: toml
        ? "TOML 配置"
        : language === "python"
          ? "Python API"
          : "TypeScript API",
      items: [{ text: toml ? "字段索引" : "符号与成员索引", link: root }],
    },
    ...apiCatalog(language).map(({ title, items }) => ({
      text: title,
      collapsed: true,
      items: items.map(({ key, slug, summary }) => ({
        text: toml ? key : key.split(".").at(-1),
        docFooterText: toml ? summary : key,
        link: root + "/" + slug,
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
  head: [
    ["link", { rel: "icon", href: "/best-sandbox/mark.svg" }],
    [
      "link",
      {
        rel: "alternate",
        type: "text/plain",
        title: "BestSandbox for AI",
        href: "/best-sandbox/llms.txt",
      },
    ],
  ],
  themeConfig: {
    logo: "/mark.svg",
    nav: [
      {
        text: "指南",
        link: "/guide",
        activeMatch:
          "^/(guide|advanced|architecture|development|configuration|extensions|volumes/|plugins/|testing|release)",
      },
      { text: "核心概念", link: "/concepts", activeMatch: "^/concepts" },
      {
        text: "Agent 接入",
        link: "/harness",
        activeMatch: "^/(agents/|harness)",
      },
      { text: "执行后端", link: "/backends", activeMatch: "^/backend" },
      { text: "参考手册", activeMatch: "^/(api/|toml)", items: references },
      { text: "博客", link: "/blog", activeMatch: "^/blog" },
      { text: "Playground", link: "/playground" },
      { text: "AI 纯文本", link: "/best-sandbox/llms.txt", target: "_blank" },
    ],
    socialLinks: [
      { icon: "github", link: "https://github.com/bestlyg/best-sandbox" },
    ],
    sidebar: {
      "/blog": [],
      "/toml": referenceSidebar("toml"),
      "/api/python": referenceSidebar("python"),
      "/api/typescript": referenceSidebar("typescript"),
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
