import { withBase } from "@rspress/core/runtime";
import "./product-guide.css";

export interface GuideSection {
  title: string;
  question: string;
  pages: [string, string][];
}

export const vfsSections: GuideSection[] = [
  {
    title: "入门与架构",
    question: "在 Python 或 Node 中 3 分钟挂载并读写第一棵虚拟文件树。",
    pages: [
      ["设计理念（万物皆卷）", "/vfs/philosophy"],
      ["快速开始", "/vfs/guide"],
      ["架构与路径解析", "/vfs/architecture"],
    ],
  },
  {
    title: "卷与组合视图",
    question:
      "接入目录、HTTP、Git、ZIP、SQLite、OpenDAL，并按需合并或写时复制。",
    pages: [
      ["选择卷与数据源", "/vfs/volumes"],
      ["合并目录与写入目标", "/vfs/union"],
    ],
  },
  {
    title: "权限、版本与性能",
    question:
      "按路径与能力限制读写，使用乐观版本防并发覆盖，处理大文件与快照。",
    pages: [
      ["权限与版本控制", "/vfs/permissions"],
      ["大文件、缓存与快照", "/vfs/io"],
    ],
  },
  {
    title: "API 与生态组合",
    question: "查阅双语言完整接口，或把文件树无缝交给沙箱与记忆引擎。",
    pages: [
      ["Python 与 TypeScript API", "/vfs/api"],
      ["接入 BestSandbox", "/vfs/sandbox"],
      ["与 BestMemory 组合", "/memory/vfs"],
    ],
  },
];

export const sandboxSections: GuideSection[] = [
  {
    title: "上手与扩展",
    question: "跑通首个多语言脚本任务，或按任务检索配置、命令与观测插件。",
    pages: [
      ["快速接入", "/guide"],
      ["按任务查找", "/advanced"],
      ["加载与合并配置", "/configuration"],
      ["架构与执行流程", "/architecture"],
      ["扩展点：命令、服务与插件", "/extensions"],
    ],
  },
  {
    title: "核心概念与安全",
    question: "理解桥接理念、会话生命周期、脚本执行、工作区写回与隔离边界。",
    pages: [
      ["设计理念（桥接层）", "/concepts/bridge"],
      ["核心概念与实现索引", "/concepts"],
      ["会话生命周期与隔离键", "/concepts/session"],
      ["执行脚本与交互进程", "/concepts/execution"],
      ["工作区、权限与隔离边界", "/concepts/workspace"],
    ],
  },
  {
    title: "文件卷与挂载模式",
    question:
      "接入多种数据源，并根据读写与吞吐需求选择 Bind / Sync / WebDAV / FUSE。",
    pages: [
      ["路径与挂载表", "/volumes/vfs"],
      ["选择文件卷（16 种卷）", "/volumes/volume"],
      ["选择挂载模式", "/volumes/modes"],
      ["哪些挂载支持写入", "/volumes/writes"],
      ["缓存与 I/O 预算限制", "/volumes/budgets"],
    ],
  },
  {
    title: "Agent 框架接入",
    question: "保留 Agent 原有工具接口与审批流程，接入主流框架与 DSH。",
    pages: [
      ["绑定已有工具", "/harness"],
      ["让 Agent 调节沙盒参数", "/agents/sandbox-manager"],
      ["DeepSeek Harness（DSH）", "/agents/dsh"],
      ["LangChain 接入", "/agents/langchain"],
      ["FreeHand", "/agents/freehand"],
      ["Pi Coding Agent 沙盒扩展", "/agents/pi"],
      ["Pi Agent Core 工具", "/agents/piagent"],
    ],
  },
  {
    title: "执行后端与远程计算",
    question: "从本机隔离、Docker 到云端 MicroVM、E2B、Cube 或自有作业服务。",
    pages: [
      ["执行后端总览与选型", "/backends"],
      ["同步接入自有服务（SyncBackend）", "/backend/sync"],
      ["macOS / Linux / Windows / Docker", "/backend/docker"],
      ["E2B / Cube / MicroVM 与实例池", "/backend/pool"],
      ["自定义执行后端", "/backend/custom"],
    ],
  },
  {
    title: "交互工具与参考手册",
    question: "在线体验隔离策略、可视化生成 TOML，或精确检索双语言 API 符号。",
    pages: [
      ["Playground 在线体验", "/playground"],
      ["可视化沙盒配置器", "/configurator"],
      ["Python API 符号手册", "/api/python"],
      ["TypeScript API 符号手册", "/api/typescript"],
      ["TOML 配置字段参考", "/toml"],
    ],
  },
];

export function ProductGuideGrid({
  sections,
  tone,
  ariaLabel,
}: {
  sections: GuideSection[];
  tone: "vfs" | "sandbox";
  ariaLabel: string;
}) {
  return (
    <div
      className="pg-grid"
      data-tone={tone}
      role="region"
      aria-label={ariaLabel}
    >
      {sections.map(({ title, question, pages }, i) => (
        <section key={title}>
          <h3>
            <span>{String(i + 1).padStart(2, "0")}</span>
            {title}
          </h3>
          <p>{question}</p>
          <ul>
            {pages.map(([label, href]) => (
              <li key={href}>
                <a href={withBase(href)}>{label}</a>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

export function VfsPillars() {
  return (
    <section
      className="pg-pillars"
      data-tone="vfs"
      aria-label="BestVFS 核心理念"
    >
      <div className="pg-pillars-head">
        <div>
          <span className="pg-eyebrow">CORE PHILOSOPHY</span>
          <h2>万物皆卷，一树通达</h2>
        </div>
        <a className="pg-pillars-more" href={withBase("/vfs/philosophy")}>
          阅读完整设计理念 →
        </a>
      </div>
      <div className="pg-pillars-grid">
        <a href={withBase("/vfs/volumes")}>
          <span className="pg-p-num">01</span>
          <h3>多源统一抽象</h3>
          <p>
            本地目录、HTTP、Git 提交、ZIP 归档、SQLite 与 S3/OpenDAL
            全部实现同一套 <code>Volume</code> 契约。
          </p>
        </a>
        <a href={withBase("/vfs/union")}>
          <span className="pg-p-num">02</span>
          <h3>组合与安全边界</h3>
          <p>
            支持目录合并、写时复制叠加、路径拒绝规则与乐观版本提交，把只读底稿与可写草稿彻底隔离。
          </p>
        </a>
        <a href={withBase("/vfs/sandbox")}>
          <span className="pg-p-num">03</span>
          <h3>独立可用 · 生态底座</h3>
          <p>
            应用内零驱动直接读写文件；需要跑代码或管记忆时，同一棵文件树无缝接入
            BestSandbox 与 BestMemory。
          </p>
        </a>
      </div>
    </section>
  );
}

export function SandboxPillars() {
  return (
    <section
      className="pg-pillars"
      data-tone="sandbox"
      aria-label="BestSandbox 核心理念"
    >
      <div className="pg-pillars-head">
        <div>
          <span className="pg-eyebrow">CORE PHILOSOPHY</span>
          <h2>权限留宿主，算力随心换</h2>
        </div>
        <a className="pg-pillars-more" href={withBase("/concepts/bridge")}>
          阅读桥接设计理念 →
        </a>
      </div>
      <div className="pg-pillars-grid">
        <a href={withBase("/concepts/permissions")}>
          <span className="pg-p-num">01</span>
          <h3>凭据与授权永留宿主</h3>
          <p>
            宿主决定业务身份、可访问路径与提交审批，脚本只看到获准的文件视图，接触不到底层密钥。
          </p>
        </a>
        <a href={withBase("/volumes/modes")}>
          <span className="pg-p-num">02</span>
          <h3>同一路径适配多种挂载</h3>
          <p>
            基于 BestVFS 统一文件树，按场景切换 Bind、Sync、WebDAV 或
            FUSE，自动处理缓存预算与结果写回。
          </p>
        </a>
        <a href={withBase("/backends")}>
          <span className="pg-p-num">03</span>
          <h3>执行后端自由替换</h3>
          <p>
            同一份任务无缝切换本机 Seatbelt/Bubblewrap、Docker、E2B、Cube 或{" "}
            <code>SyncBackend</code> 自有隔离服务。
          </p>
        </a>
      </div>
    </section>
  );
}
