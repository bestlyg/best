// Shared by the product landing page and Rspress sidebar, in reading order.
export const memoryGuide: {
  title: string;
  question: string;
  pages: [string, string][];
}[] = [
  {
    title: "开始使用",
    question: "先跑通一条消息，再决定如何接入应用。",
    pages: [
      ["快速开始", "guide"],
      ["选择接入方式", "integration"],
      ["SDK：更正与撤回", "sdk"],
      ["HTTP 服务与端点", "http"],
    ],
  },
  {
    title: "核心概念",
    question: "区分来源、派生记忆和一次请求可用的证据。",
    pages: [
      ["来源、记忆与证据", "concepts"],
      ["空间与请求授权", "space"],
      ["来源、连接与提供方", "source"],
      ["派生记忆与修订", "record"],
      ["证据与精确回读", "evidence"],
      ["版本和权限", "access"],
      ["系统架构与数据流", "architecture"],
    ],
  },
  {
    title: "记忆分层",
    question: "跟踪原话、事实和行动经验的依据关系。",
    pages: [
      ["分层图与证据链", "layers"],
      ["经历", "episode"],
      ["知识、事实与画像", "knowledge"],
      ["技能、轨迹与反馈", "skill"],
    ],
  },
  {
    title: "预设与插件",
    question: "按预设查看插件清单、参数、依赖图和调用流程。",
    pages: [
      ["选型与模型依赖", "presets"],
      ["qwen38-27b · 插件与参数", "qwen38-27b-plugins"],
      ["qwen38-27b · 架构与流程", "presets/qwen38-27b"],
      ["default · 原文检索", "presets/default"],
      ["recommended · 混合检索", "presets/recommended"],
      ["advanced · 离线经历", "presets/advanced-offline"],
      ["advanced · 在线画像", "presets/advanced-online"],
    ],
  },
  {
    title: "配置与 API",
    question: "设置留存策略，查找方法、参数和返回值。",
    pages: [
      ["配置文件与留存策略", "configuration"],
      ["双语言 API 索引", "api"],
      ["写入与查询参数", "parameters"],
      ["数据结构与返回值", "structures"],
    ],
  },
  {
    title: "视图与文件接入",
    question: "把可读记忆组织成目录，按需交给脚本。",
    pages: [
      ["视图层与目录投影", "view-layer"],
      ["三种身份的视图示例", "views"],
      ["上下文注入与优先级", "context"],
      ["BestVFS：正文卷与只读视图", "vfs"],
      ["BestSandbox：交付给脚本", "sandbox"],
    ],
  },
  {
    title: "记忆形成与检索",
    question: "从写入到回答，定位哪些环节影响效果。",
    pages: [
      ["选择形成与召回策略", "retrieval"],
      ["形成与事实更新", "formation"],
      ["全文与向量索引", "indexing"],
      ["检索、融合与重排", "ranking"],
    ],
  },
  {
    title: "插件与扩展",
    question: "从已有实现开始，按接口替换一个处理环节。",
    pages: [
      ["插件注册、绑定与运行", "plugin-system"],
      ["插件目录与预设对比", "plugins"],
      ["抽象接口与实现类", "abstractions"],
      ["自定义重排教程", "extensions"],
    ],
  },
  {
    title: "引擎实现",
    question: "从公开调用追到源码、数据库和测试。",
    pages: [
      ["源码地图与核心类", "code"],
      ["写入与召回调用链", "call-paths"],
      ["SQLite 表与正文存储", "storage"],
      ["二次开发与测试", "development"],
    ],
  },
  {
    title: "部署与排错",
    question: "部署服务，检查任务进度并排查召回问题。",
    pages: [
      ["私有化部署与性能调优", "deployment"],
      ["后台调度与并发", "scheduling"],
      ["事件、进度与跟踪", "events"],
      ["写入与召回排错", "troubleshooting"],
    ],
  },
  {
    title: "验证与评估",
    question: "分开看 SDK 行为验证与真实模型任务表现。",
    pages: [
      ["双端验证范围", "parity"],
      ["基准成绩与评估环境", "benchmarks"],
    ],
  },
];
