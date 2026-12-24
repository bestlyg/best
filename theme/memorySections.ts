// Shared by the product landing page and Rspress sidebar, in reading order.
export const memoryGuide: {
  title: string;
  question: string;
  pages: [string, string][];
}[] = [
  {
    title: "快速上手",
    question: "跑通最小示例，选择 SDK 或 HTTP 接入方式。",
    pages: [
      ["快速开始", "guide"],
      ["接入方式选型", "integration"],
      ["SDK：写入、更正与撤回", "sdk"],
      ["HTTP 服务与端点", "http"],
    ],
  },
  {
    title: "核心概念与架构",
    question: "理解系统分层、核心对象、记忆层、视图与插件机制。",
    pages: [
      ["系统架构与数据流", "architecture"],
      ["核心对象：空间、来源、记忆与证据", "concepts"],
      ["记忆分层：经历、知识与技能", "layers"],
      ["版本控制与权限模型", "access"],
      ["视图层与上下文注入", "views"],
      ["插件化与抽象接口", "plugin-system"],
    ],
  },
  {
    title: "预设方案（架构与参数）",
    question: "按预设看架构流向图、记忆分层、完整插件和实际参数。",
    pages: [
      ["预设选型与模型依赖", "presets"],
      ["qwen38-27b（主评估预设）", "presets/qwen38-27b"],
      ["default（原文检索）", "presets/default"],
      ["recommended（混合检索）", "presets/recommended"],
      ["advanced 离线（经历）", "presets/advanced-offline"],
      ["advanced 在线（画像）", "presets/advanced-online"],
    ],
  },
  {
    title: "API、配置与文件接入",
    question: "查阅方法签名、调用参数、返回值、TOML 与 VFS/Sandbox 集成。",
    pages: [
      ["双语言 API 与调用参数", "api"],
      ["数据结构与返回值", "structures"],
      ["配置文件与留存策略", "configuration"],
      ["BestVFS 正文卷与只读视图", "vfs"],
      ["接入 BestSandbox", "sandbox"],
    ],
  },
  {
    title: "插件全景与深度原理",
    question: "搜索全部内置插件，深入算法链路、源码存储与部署排错。",
    pages: [
      ["内置插件目录与预设对比", "plugins"],
      ["形成、索引与召回算法", "retrieval"],
      ["自定义插件开发教程", "extensions"],
      ["引擎源码、调用链与存储", "code"],
      ["部署、调度、观测与排错", "deployment"],
    ],
  },
  {
    title: "基准成绩与验证",
    question: "查看同环境 Benchmark 实测成绩、标准环境与双端验证范围。",
    pages: [
      ["基准成绩与评估环境", "benchmarks"],
      ["双端验证范围", "parity"],
    ],
  },
];
