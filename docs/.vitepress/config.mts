import { defineConfig } from "vitepress";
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
      { text: "框架接入", link: "/harness" },
      { text: "后端", link: "/backends" },
      { text: "Playground", link: "/playground" },
      { text: "v0.1.0", link: "/testing" },
    ],
    socialLinks: [
      { icon: "github", link: "https://github.com/bestlyg/best-sandbox" },
    ],
    sidebar: {
      "/guide": menu(),
      "/architecture": menu(),
      "/harness": menu(),
      "/backends": menu(),
      "/configuration": menu(),
      "/extensions": menu(),
      "/testing": menu(),
    },
    search: { provider: "local" },
    outline: { level: [2, 3], label: "本页内容" },
    docFooter: { prev: "上一页", next: "下一页" },
    footer: {
      message: "BestSandbox · MIT License",
      copyright: "Copyright © bestlyg",
    },
  },
});
function menu() {
  return [
    {
      text: "上手",
      items: [
        { text: "快速接入与核心概念", link: "/guide" },
        { text: "LangChain、DSH 与 Pi Agent", link: "/harness" },
        { text: "在线体验", link: "/playground" },
      ],
    },
    {
      text: "深入使用",
      items: [
        { text: "双端架构与运行协议", link: "/architecture" },
        { text: "选择执行后端", link: "/backends" },
        { text: "配置与权限", link: "/configuration" },
        { text: "卷、命令与插件", link: "/extensions" },
        { text: "验证与发布", link: "/testing" },
      ],
    },
  ];
}
