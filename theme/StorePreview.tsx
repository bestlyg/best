import { useState } from "react";
import { withBase } from "@rspress/core/runtime";
import { Arrow } from "./ProductDirectory";
import "./store.css";

const sections = [
  [
    "01",
    "版本与合并",
    "查看目录如何共享内容，理解哪些修改会产生冲突。",
    "architecture",
  ],
  [
    "02",
    "产品接入",
    "让会话写入独立分支，为检查点和记忆正文提供专用卷。",
    "integration",
  ],
  [
    "03",
    "存储与复制",
    "从 SQLite 起步，按需接入 PostgreSQL 和 S3。",
    "backends",
  ],
  ["04", "双语言 API", "对照两个 SDK 的参数、返回值与异常处理。", "api"],
];

export function StoreGuides() {
  return (
    <nav className="store-guides" aria-label="BestStore 指南">
      {sections.map(([number, title, body, path]) => (
        <a key={path} href={withBase("/store/" + path)}>
          <span>{number}</span>
          <strong>
            {title}
            <Arrow />
          </strong>
          <p>{body}</p>
        </a>
      ))}
    </nav>
  );
}

export default function StorePreview() {
  const [choice, setChoice] = useState<"ours" | "theirs" | null>(null);
  return (
    <section className="store-demo" aria-label="分支合并演示">
      <header>
        <strong>report.md</strong>
        <button onClick={() => setChoice(null)}>重置演示</button>
      </header>
      <svg
        viewBox="0 0 350 124"
        role="img"
        aria-label={choice ? "两个分支已合并" : "两个分支从同一版报告出发"}
      >
        <g strokeWidth="3" fill="none">
          <path d="M24 40H184" stroke="currentColor" />
          <path d="M24 40C98 40 81 93 151 93H184" stroke="var(--brand)" />
          <g
            strokeDasharray={choice ? "none" : "5 5"}
            opacity={choice ? 1 : 0.35}
          >
            <path d="M184 40H324" stroke="currentColor" />
            <path d="M184 93C259 93 260 40 324 40" stroke="var(--brand)" />
          </g>
        </g>
        <g fill="currentColor">
          <circle cx="24" cy="40" r="6" />
          <circle cx="184" cy="40" r="6" />
        </g>
        <circle cx="184" cy="93" r="6" fill="var(--brand)" />
        <circle
          cx="324"
          cy="40"
          r="8"
          stroke="var(--brand)"
          strokeWidth="3"
          fill={choice ? "var(--brand)" : "var(--paper)"}
        />
        <g fontSize="13" fill="currentColor">
          <text x="8" y="22">
            初稿
          </text>
          <text x="184" y="22" textAnchor="middle">
            main
          </text>
          <text x="184" y="77" textAnchor="middle" fill="var(--brand)">
            draft
          </text>
          <text x="344" y="22" textAnchor="end">
            {choice ? "已合并" : "待解决"}
          </text>
        </g>
      </svg>
      <div className="store-choices">
        <button
          aria-pressed={choice === "ours"}
          onClick={() => setChoice("ours")}
        >
          保留主分支<code>review</code>
        </button>
        <button
          aria-pressed={choice === "theirs"}
          onClick={() => setChoice("theirs")}
        >
          采用草稿<code>v2</code>
        </button>
      </div>
      <output aria-live="polite">
        {choice
          ? "合并后，main 中的报告内容为 " +
            (choice === "ours" ? "review" : "v2") +
            "。"
          : "双方修改了同一份报告。选择要保留的内容。"}
      </output>
    </section>
  );
}
