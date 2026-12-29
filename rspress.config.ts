import { defineConfig, type SidebarGroup } from "@rspress/core";
import { readFileSync } from "node:fs";
import { apiCatalog } from "./scripts/api_catalog.mjs";
import { referenceData, posts } from "./scripts/docs_data.mjs";

function chapter(
  text: string,
  pages: [string, string][],
  collapsed = true,
): SidebarGroup {
  return {
    text,
    collapsible: true,
    collapsed,
    items: pages.map(([text, link]) => ({ text, link })),
  };
}

function bindSidebar(
  routes: string[],
  groups: SidebarGroup[],
): Record<string, SidebarGroup[]> {
  return Object.fromEntries(routes.map((route) => [route, groups]));
}

const vfsPhilosophySidebar: SidebarGroup[] = [
  chapter(
    "设计理念",
    [["设计理念（万物皆卷，一树通达）", "/vfs/philosophy"]],
    false,
  ),
];

const vfsStartSidebar: SidebarGroup[] = [
  chapter(
    "快速开始",
    [
      ["快速开始", "/vfs/guide"],
      ["架构与路径", "/vfs/architecture"],
      ["接入 BestSandbox", "/vfs/sandbox"],
    ],
    false,
  ),
];

const vfsVolumesSidebar: SidebarGroup[] = [
  chapter(
    "卷与合并",
    [
      ["选择卷与数据源", "/vfs/volumes"],
      ["合并目录与写入目标", "/vfs/union"],
    ],
    false,
  ),
  chapter(
    "权限与 I/O",
    [
      ["权限与版本控制", "/vfs/permissions"],
      ["大文件、缓存与快照", "/vfs/io"],
    ],
    false,
  ),
];

const sandboxGuideSidebar: SidebarGroup[] = [
  chapter(
    "开始使用",
    [
      ["快速接入", "/guide"],
      ["按任务查找", "/advanced"],
      ["加载与合并配置", "/configuration"],
    ],
    false,
  ),
  chapter(
    "宿主扩展",
    [
      ["选择扩展点", "/extensions"],
      ["脚本命令", "/plugins/command"],
      ["宿主服务", "/plugins/service"],
      ["生命周期插件", "/plugins/plugin"],
      ["事件与状态", "/plugins/events"],
      ["日志插件", "/plugins/logger"],
      ["OpenTelemetry", "/plugins/opentelemetry"],
      ["RxPY 与 RxJS", "/plugins/reactive"],
    ],
    false,
  ),
  chapter(
    "架构与开发",
    [
      ["架构与执行流程", "/architecture"],
      ["参与开发", "/development"],
      ["依赖选型与安装", "/dependencies"],
      ["测试与实机验证", "/testing"],
      ["构建与发布", "/release"],
    ],
    false,
  ),
];

const sandboxPhilosophySidebar: SidebarGroup[] = [
  chapter(
    "设计理念",
    [["设计理念（应用与沙箱桥接层）", "/concepts/bridge"]],
    false,
  ),
];

const sandboxConceptsSidebar: SidebarGroup[] = [
  chapter(
    "概念总览",
    [
      ["核心概念与实现", "/concepts"],
    ],
    false,
  ),
  chapter(
    "沙箱与会话",
    [
      ["沙箱入口", "/concepts/sandbox"],
      ["会话生命周期", "/concepts/session"],
      ["隔离键", "/concepts/identity"],
      ["调用上下文", "/concepts/scope"],
    ],
    false,
  ),
  chapter("脚本执行", [
    ["运行时与执行环境", "/concepts/runtime"],
    ["执行脚本", "/concepts/execution"],
    ["交互进程", "/concepts/process"],
    ["环境变量", "/concepts/environment"],
    ["取消调用", "/concepts/cancellation"],
  ]),
  chapter("工作区与安全", [
    ["工作区", "/concepts/workspace"],
    ["文件操作", "/concepts/files"],
    ["快照与恢复", "/concepts/archive"],
    ["权限策略", "/concepts/permissions"],
    ["隔离边界", "/concepts/isolation"],
    ["后端执行协议", "/concepts/protocol"],
  ]),
];

const sandboxVolumesSidebar: SidebarGroup[] = [
  chapter(
    "虚拟文件系统",
    [
      ["路径与挂载表", "/volumes/vfs"],
      ["选择文件卷", "/volumes/volume"],
      ["卷能力", "/volumes/capabilities"],
      ["内存卷", "/volumes/memory"],
      ["目录卷", "/volumes/directory"],
      ["HTTP 文件卷", "/volumes/http"],
      ["OpenDAL 对象存储", "/volumes/opendal"],
      ["fsspec 文件卷", "/volumes/fsspec"],
      ["rclone 数据源", "/volumes/rclone"],
      ["清单卷", "/volumes/manifest"],
      ["生成卷", "/volumes/generated"],
      ["子目录卷", "/volumes/sub"],
      ["组合卷", "/volumes/composite"],
      ["写时复制卷", "/volumes/overlay"],
      ["ZIP 归档卷", "/volumes/archive"],
      ["Git 版本卷", "/volumes/git"],
      ["SQLite 文件卷", "/volumes/database"],
      ["历史版本卷", "/volumes/history"],
      ["自定义卷", "/volumes/custom"],
    ],
    false,
  ),
  chapter(
    "挂载模式",
    [
      ["选择挂载模式", "/volumes/modes"],
      ["哪些挂载支持写入", "/volumes/writes"],
      ["缓存与 I/O 限制", "/volumes/budgets"],
      ["Bind 原生目录挂载", "/volumes/bind"],
      ["Sync 同步回写", "/volumes/sync"],
      ["WebDAV 按需读取", "/volumes/webdav"],
      ["FUSE 按需访问", "/volumes/fuse"],
    ],
    false,
  ),
];

const sandboxAgentsSidebar: SidebarGroup[] = [
  chapter(
    "通用工具与参数",
    [
      ["绑定已有工具", "/harness"],
      ["让 Agent 调节沙盒参数", "/agents/sandbox-manager"],
    ],
    false,
  ),
  chapter(
    "框架集成",
    [
      ["LangChain", "/agents/langchain"],
      ["DeepSeek Harness", "/agents/dsh"],
      ["DSH 会话与执行环境", "/agents/dsh-native"],
      ["FreeHand", "/agents/freehand"],
      ["Pi Coding Agent 沙盒扩展", "/agents/pi"],
      ["Pi Agent Core 工具", "/agents/piagent"],
    ],
    false,
  ),
];

const sandboxBackendsSidebar: SidebarGroup[] = [
  chapter(
    "本地与容器后端",
    [
      ["选择执行后端", "/backends"],
      ["同步接入自有服务", "/backend/sync"],
      ["macOS 与 Seatbelt", "/backend/macos"],
      ["Linux 与 Bubblewrap", "/backend/linux"],
      ["Windows 与 WSL2", "/backend/wsl"],
      ["Windows 与 ProjFS", "/backend/projfs"],
      ["Windows 与 WinFsp", "/backend/winfsp"],
      ["Docker", "/backend/docker"],
    ],
    false,
  ),
  chapter(
    "远程与自定义后端",
    [
      ["E2B", "/backend/e2b"],
      ["Cube", "/backend/cube"],
      ["实例池与复用", "/backend/pool"],
      ["MicroVM 与 SSH", "/backend/microvm"],
      ["AgentENV", "/backend/agentenv"],
      ["自定义后端", "/backend/custom"],
    ],
    false,
  ),
];

function referenceSidebar(language: string): SidebarGroup[] {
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
      collapsible: true,
      collapsed: true,
      items: items.map(({ key, slug }) => ({
        text: toml ? key : key.split(".").at(-1),
        link: root + "/" + slug,
      })),
    })),
  ];
}

const reference = referenceData();
const memoryCatalog = JSON.parse(readFileSync("theme/memory-catalog.json", "utf8")) as {
  groups: string[];
  rows: { group: string; id: string; slug: string; title: string }[];
};
const vfsApiCatalog = JSON.parse(readFileSync("theme/vfs-api-catalog.json", "utf8")) as {
  groups: { title: string; items: { name: string; slug: string }[] }[];
};
const memoryApiCatalog = JSON.parse(readFileSync("theme/memory-api-catalog.json", "utf8")) as {
  groups: { title: string; items: { name: string; slug: string }[] }[];
};

const storeCatalog = JSON.parse(readFileSync("theme/store-api-catalog.json", "utf8")) as typeof vfsApiCatalog;
const storeGuides: [string, string][] = [
  ["快速开始", "/store/guide"],
  ["分支、合并与回收", "/store/architecture"],
  ["接入 VFS、Sandbox 和 Memory", "/store/integration"],
  ["存储后端与增量复制", "/store/backends"],
];
const storeApiSidebar: SidebarGroup[] = [
  chapter("API 总览", [["双语言 API", "/store/api"]], false),
  ...storeCatalog.groups.map(({ title, items }) =>
    chapter(title, items.map((item) => [item.name, "/store/api/" + item.slug]), false),
  ),
];

const vfsApiSidebar: SidebarGroup[] = [
  chapter("API 总览", [["Python 与 TypeScript API", "/vfs/api"]], false),
  ...vfsApiCatalog.groups.map(({ title, items }, index) =>
    chapter(
      title,
      items.map((item) => [item.name, "/vfs/api/" + item.slug]),
      index > 1,
    ),
  ),
];

const memoryPhilosophySidebar: SidebarGroup[] = [
  chapter(
    "设计理念",
    [["设计理念（架构 × 插件 × SOTA）", "/memory/philosophy"]],
    false,
  ),
];

const memoryStartSidebar: SidebarGroup[] = [
  chapter(
    "快速开始",
    [
      ["快速开始", "/memory/guide"],
      ["接入方式选型", "/memory/integration"],
      ["SDK：写入、更正与撤回", "/memory/sdk"],
      ["HTTP 服务与端点", "/memory/http"],
    ],
    false,
  ),
  chapter(
    "组合其他包",
    [
      ["BestVFS 正文卷与只读视图", "/memory/vfs"],
      ["接入 BestSandbox", "/memory/sandbox"],
      ["接入 DeepSeek Harness (DSH)", "/memory/dsh"],
      ["Pi Coding Agent 记忆扩展", "/memory/pi"],
    ],
    false,
  ),
];

const memoryArchitectureSidebar: SidebarGroup[] = [
  chapter(
    "概念总览与代码架构",
    [
      ["核心概念总览：四套独立分层", "/memory/overview"],
      ["代码架构分层、API 与事件钩子", "/memory/architecture"],
      ["核心对象：空间、来源、记忆与证据", "/memory/concepts"],
    ],
    false,
  ),
  chapter(
    "记忆、注入、视图与权限（逐页详解）",
    [
      ["记忆语义分层（L0–L3）：来源到技能", "/memory/layers"],
      ["注入与拉取分层（Push vs Pull）", "/memory/injection"],
      ["只读文件视图层（MemoryView）", "/memory/views"],
      ["版本控制与权限模型", "/memory/access"],
    ],
    false,
  ),
];

const memoryPresetsSidebar: SidebarGroup[] = [
  chapter(
    "预设总览",
    [
      ["预设选型与模型依赖", "/memory/presets"],
    ],
    false,
  ),
  chapter(
    "官方预设详情",
    [
      ["qwen38-27b（主评估预设）", "/memory/presets/qwen38-27b"],
      ["default（原文检索）", "/memory/presets/default"],
      ["recommended（混合检索）", "/memory/presets/recommended"],
      ["advanced 离线（经历）", "/memory/presets/advanced-offline"],
      ["advanced 在线（画像）", "/memory/presets/advanced-online"],
    ],
    false,
  ),
];

const memoryPluginsSidebar: SidebarGroup[] = [
  chapter(
    "插件体系",
    [
      ["内置插件目录与预设对比", "/memory/plugins"],
      ["TypeScript 插件与双端覆盖", "/memory/typescript-registry"],
      ["插件化与抽象接口", "/memory/plugin-system"],
      ["形成、索引与召回算法", "/memory/retrieval"],
      ["自定义插件开发教程", "/memory/extensions"],
    ],
    false,
  ),
  ...memoryCatalog.groups.map((group) =>
    chapter(
      group,
      memoryCatalog.rows
        .filter((p) => p.group === group)
        .map((p) => [p.title, "/memory/plugins/" + p.slug]),
    ),
  ),
];

const memoryApiSidebar: SidebarGroup[] = [
  chapter(
    "总览与运维",
    [
      ["双语言 API 与调用参数", "/memory/api"],
      ["数据结构与返回值", "/memory/structures"],
      ["配置文件与留存策略", "/memory/configuration"],
      ["引擎源码、调用链与存储", "/memory/code"],
      ["部署、调度、观测与排错", "/memory/deployment"],
    ],
  ),
  ...memoryApiCatalog.groups.map(({ title, items }) =>
    chapter(
      title,
      items.map((item) => [item.name, "/memory/api/" + item.slug]),
    ),
  ),
];

const memoryBenchmarksSidebar: SidebarGroup[] = [
  chapter(
    "基准成绩",
    [
      ["基准成绩与评估环境", "/memory/benchmarks"],
      ["双端验证范围", "/memory/parity"],
    ],
    false,
  ),
];
// Rspress indexes heading anchors. API and TOML member anchors live in table cells.
// Only skip known member IDs here. Browser tests check the full path and hash.
const fieldIds = new Set(
  Object.values(reference).flatMap((entries) =>
    entries.flatMap((entry) => entry.members.map(([, id]) => id)),
  ),
);
export default defineConfig({
  root: "docs",
  outDir: "dist/site",
  lang: "zh",
  base: "/best/",
  siteOrigin: "https://bestlyg.github.io",
  title: "Best",
  logo: "/mark.svg",
  logoText: "Best",
  icon: "/mark.svg",
  description:
    "Best 开发工具集。用 BestVFS 组织文件，用 BestSandbox 接入执行环境，用 BestMemory 管理记忆，用 BestStore 保存文件版本。",
  route: { exclude: ["**/test-site.mjs"] },
  markdown: {
    link: {
      checkDeadLinks: {
        excludes: [
          "/sandbox.schema.json",
          "/requirements.schema.json",
          "/dsh-global.toml",
          "/dsh-settings.schema.json",
          "/memory-dsh-global.toml",
          "/memory-dsh-settings.schema.json",
          "/llms.txt",
          "/store/llms.txt",
          "/vfs/llms.txt",
          "/memory/llms.txt",
          "/sandbox/llms.txt",
        ],
      },
      checkAnchors: { excludes: (url) => fieldIds.has(url.split("#")[1]) },
    },
  },
  head: [
    [
      "link",
      {
        rel: "alternate",
        type: "text/plain",
        title: "Best for AI",
        href: "/best/llms.txt",
      },
    ],
  ],
  llms: {
    llmsTxt: () => readFileSync("docs/public/llms.txt", "utf8"),
  },
  builderConfig: {
    source: {
      define: {
        __REFERENCE_DATA__: JSON.stringify(reference),
        __BLOG_POSTS__: JSON.stringify(posts()),
      },
    },
    tools: {
      rspack: { resolve: { extensionAlias: { ".mjs": [".mjs", ".mts"] } } },
    },
  },
  themeConfig: {
    lastUpdated: true,
    llmsUI: {
      placement: "outline",
      viewOptions: ["markdownLink", "viewMarkdown"],
    },
    nav: [
      { text: "BestVFS", link: "/vfs", activeMatch: "^/vfs(?:/|$)" },
      { text: "BestSandbox", link: "/sandbox", activeMatch: "^/sandbox(?:/|$)" },
      { text: "BestMemory", link: "/memory", activeMatch: "^/memory(?:/|$)" },
      { text: "BestStore", link: "/store", activeMatch: "^/store(?:/|$)" },
      { text: "博客", link: "/blog", activeMatch: "^/blog" },
      { text: "AI 纯文本", link: "/llms.txt" },
    ],
    socialLinks: [
      {
        icon: "github",
        mode: "link",
        content: "https://github.com/bestlyg/best",
      },
    ],
    sidebar: {
      "/blog": [],
      "/playground": [],
      "/configurator": [],
      "/sandbox": [],
      "/store": [],
      ...bindSidebar(storeGuides.map(([, path]) => path), [chapter("使用 BestStore", storeGuides, false)]),
      ...bindSidebar(["/store/api"], storeApiSidebar),
      "/vfs": [],
      ...bindSidebar(["/vfs/philosophy"], vfsPhilosophySidebar),
      ...bindSidebar(
        ["/vfs/guide", "/vfs/architecture", "/vfs/sandbox"],
        vfsStartSidebar,
      ),
      ...bindSidebar(
        ["/vfs/volumes", "/vfs/union", "/vfs/permissions", "/vfs/io"],
        vfsVolumesSidebar,
      ),
      ...bindSidebar(["/vfs/api"], vfsApiSidebar),
      "/memory": [],
      ...bindSidebar(["/memory/philosophy"], memoryPhilosophySidebar),
      ...bindSidebar(
        [
          "/memory/guide",
          "/memory/integration",
          "/memory/sdk",
          "/memory/http",
          "/memory/vfs",
          "/memory/sandbox",
          "/memory/dsh",
          "/memory/pi",
        ],
        memoryStartSidebar,
      ),
      ...bindSidebar(
        [
          "/memory/overview",
          "/memory/architecture",
          "/memory/concepts",
          "/memory/layers",
          "/memory/injection",
          "/memory/access",
          "/memory/views",
        ],
        memoryArchitectureSidebar,
      ),
      ...bindSidebar(["/memory/presets"], memoryPresetsSidebar),
      ...bindSidebar(
        [
          "/memory/plugins",
          "/memory/typescript-registry",
          "/memory/plugin-system",
          "/memory/retrieval",
          "/memory/extensions",
        ],
        memoryPluginsSidebar,
      ),
      ...bindSidebar(
        [
          "/memory/api",
          "/memory/structures",
          "/memory/configuration",
          "/memory/code",
          "/memory/deployment",
        ],
        memoryApiSidebar,
      ),
      ...bindSidebar(
        ["/memory/benchmarks", "/memory/parity"],
        memoryBenchmarksSidebar,
      ),
      "/toml": referenceSidebar("toml"),
      "/api/python": referenceSidebar("python"),
      "/api/typescript": referenceSidebar("typescript"),
      ...bindSidebar(
        [
          "/guide",
          "/advanced",
          "/configuration",
          "/extensions",
          "/plugins",
          "/architecture",
          "/development",
          "/dependencies",
          "/testing",
          "/release",
        ],
        sandboxGuideSidebar,
      ),
      ...bindSidebar(["/concepts/bridge"], sandboxPhilosophySidebar),
      ...bindSidebar(["/concepts"], sandboxConceptsSidebar),
      ...bindSidebar(["/volumes"], sandboxVolumesSidebar),
      ...bindSidebar(["/harness", "/agents"], sandboxAgentsSidebar),
      ...bindSidebar(["/backends", "/backend"], sandboxBackendsSidebar),
      "/": [],
    },
    footer: { message: "Best · MIT License · Copyright © bestlyg" },
  },
});
