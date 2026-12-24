import { defineConfig, type SidebarGroup } from "@rspress/core";
import { readFileSync } from "node:fs";
import { products } from "./theme/products";
import { memoryGuide } from "./theme/memorySections";
import { apiCatalog } from "./scripts/api_catalog.mjs";
import { referenceData, posts } from "./scripts/docs_data.mjs";

const references = [
  { text: "Python API", link: "/api/python" },
  { text: "TypeScript API", link: "/api/typescript" },
  { text: "TOML 字段", link: "/toml" },
];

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

const vfsSidebar: SidebarGroup[] = [
  chapter(
    "BestVFS",
    [
      ["产品概览", "/vfs"],
      ["快速开始", "/vfs/guide"],
      ["架构与路径", "/vfs/architecture"],
    ],
    false,
  ),
  chapter(
    "文件与数据源",
    [
      ["选择卷与数据源", "/vfs/volumes"],
      ["合并目录与写入目标", "/vfs/union"],
      ["权限与版本控制", "/vfs/permissions"],
      ["大文件、缓存与快照", "/vfs/io"],
    ],
    false,
  ),
  chapter(
    "开发参考",
    [
      ["Python 与 TypeScript API", "/vfs/api"],
      ["接入 BestSandbox", "/vfs/sandbox"],
    ],
    false,
  ),
];

const sandboxSidebar: SidebarGroup[] = [
  chapter(
    "BestSandbox",
    [
      ["产品概览", "/sandbox"],
      ["快速接入", "/guide"],
      ["Playground", "/playground"],
      ["设计理念", "/concepts/bridge"],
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
    ["交互进程", "/concepts/process"],
    ["环境变量", "/concepts/environment"],
    ["取消调用", "/concepts/cancellation"],
  ]),
  chapter("工作区与文件", [
    ["工作区", "/concepts/workspace"],
    ["文件操作", "/concepts/files"],
    ["快照与恢复", "/concepts/archive"],
  ]),
  chapter("虚拟文件系统", [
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
  ]),
  chapter("挂载模式", [
    ["选择挂载模式", "/volumes/modes"],
    ["哪些挂载支持写入", "/volumes/writes"],
    ["缓存与 I/O 限制", "/volumes/budgets"],
    ["Bind 原生目录挂载", "/volumes/bind"],
    ["Sync 同步回写", "/volumes/sync"],
    ["WebDAV 按需读取", "/volumes/webdav"],
    ["FUSE 按需访问", "/volumes/fuse"],
  ]),
  chapter("配置与安全", [
    ["沙盒配置器", "/configurator"],
    ["加载与合并配置", "/configuration"],
    ["权限策略", "/concepts/permissions"],
    ["隔离边界", "/concepts/isolation"],
  ]),
  chapter("Agent 接入", [
    ["绑定已有工具", "/harness"],
    ["让 Agent 调节沙盒参数", "/agents/sandbox-manager"],
    ["LangChain", "/agents/langchain"],
    ["DeepSeek Harness", "/agents/dsh"],
    ["DSH 会话与执行环境", "/agents/dsh-native"],
    ["FreeHand", "/agents/freehand"],
    ["Pi Agent", "/agents/piagent"],
  ]),
  chapter("宿主扩展", [
    ["选择扩展点", "/extensions"],
    ["脚本命令", "/plugins/command"],
    ["宿主服务", "/plugins/service"],
    ["生命周期插件", "/plugins/plugin"],
    ["事件与状态", "/plugins/events"],
    ["日志插件", "/plugins/logger"],
    ["OpenTelemetry", "/plugins/opentelemetry"],
    ["RxPY 与 RxJS", "/plugins/reactive"],
  ]),
  chapter("执行后端", [
    ["选择执行后端", "/backends"],
    ["同步接入自有服务", "/backend/sync"],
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
    ["依赖选型与安装", "/dependencies"],
    ["后端执行协议", "/concepts/protocol"],
    ["自定义后端", "/backend/custom"],
    ["测试与实机验证", "/testing"],
    ["构建与发布", "/release"],
  ]),
  { text: "参考手册", collapsible: true, collapsed: true, items: references },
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
  rows: { group: string; id: string; slug: string }[];
};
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
    "Best 开发工具集。用 BestVFS 组织文件，用 BestSandbox 接入执行环境，用 BestMemory 管理记忆。",
  route: { exclude: ["**/test-site.mjs"] },
  markdown: {
    link: {
      checkDeadLinks: {
        excludes: [
          "/sandbox.schema.json",
          "/requirements.schema.json",
          "/dsh-global.toml",
          "/dsh-settings.schema.json",
          "/llms.txt",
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
      ...products.map(({ name, path, activeMatch }) => ({
        text: name,
        link: path,
        activeMatch,
      })),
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
      "/vfs": vfsSidebar,
      "/memory/plugins/": [
        chapter("BestMemory", [
          ["插件全景与预设对比", "/memory/plugins"],
          ["记忆分层与证据链", "/memory/layers"],
          ["架构与数据流", "/memory/architecture"],
        ], false),
        ...memoryCatalog.groups.map((group) => chapter(group,
          memoryCatalog.rows.filter((p) => p.group === group).map((p) => [p.id, "/memory/plugins/" + p.slug]),
        )),
      ],
      "/memory": [
        chapter(
          "BestMemory",
          [
            ["产品概览", "/memory"],
            ["快速开始", "/memory/guide"],
            ["按任务选择接入方式", "/memory/integration"],
          ],
          false,
        ),
        chapter(
          "核心概念",
          [
            ["来源、记忆与证据", "/memory/concepts"],
            ["架构与数据流", "/memory/architecture"],
            ["抽象接口与插件实现", "/memory/abstractions"],
            ["记忆分层与证据链", "/memory/layers"],
            ["插件全景与预设对比", "/memory/plugins"],
            ["版本和权限", "/memory/access"],
            ["形成与召回", "/memory/retrieval"],
          ],
          false,
        ),
        chapter(
          "配置与 API",
          [
            ["预设与模型依赖", "/memory/presets"],
            ["配置文件与留存策略", "/memory/configuration"],
            ["核心数据结构", "/memory/structures"],
            ["写入与查询参数", "/memory/parameters"],
            ["Python 与 TypeScript API", "/memory/api"],
          ],
          false,
        ),
        chapter(
          "应用接入",
          [
            ["SDK：更正与撤回", "/memory/sdk"],
            ["HTTP 服务", "/memory/http"],
            ["视图定义与目录示例", "/memory/views"],
            ["BestVFS 授权视图", "/memory/vfs"],
            ["接入 BestSandbox", "/memory/sandbox"],
          ],
          false,
        ),
        chapter("源码与存储架构", [
          ["源码地图与核心类", "/memory/code"],
          ["写入、形成与召回调用链", "/memory/call-paths"],
          ["SQLite 表结构与正文存储", "/memory/storage"],
          ["全文与向量索引", "/memory/indexing"],
        ]),
        chapter("算法与扩展", [
          ["记忆形成与事实更新", "/memory/formation"],
          ["检索、融合与重排", "/memory/ranking"],
          ["选择扩展点与自定义重排", "/memory/extensions"],
          ["二次开发与测试", "/memory/development"],
        ]),
        chapter("运行与部署", [
          ["后台调度与并发", "/memory/scheduling"],
          ["事件、进度与召回跟踪", "/memory/events"],
          ["私有化部署与性能调优", "/memory/deployment"],
        ]),
        chapter(
          "验证与排错",
          [
            ["写入和召回排错", "/memory/troubleshooting"],
            ["双端验证范围", "/memory/parity"],
            ["评估与基准", "/memory/benchmarks"],
          ],
          false,
        ),
      ],
      "/toml": referenceSidebar("toml"),
      "/api/python": referenceSidebar("python"),
      "/api/typescript": referenceSidebar("typescript"),
      "/": sandboxSidebar,
    },
    footer: { message: "Best · MIT License · Copyright © bestlyg" },
  },
});
