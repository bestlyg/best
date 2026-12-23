import { useState } from "react";
import "./memory.css";

const events = [
  { action: "记录", message: "报告按自然月汇总。", answer: "按自然月汇总" },
  { action: "更正", message: "以后改按财务月汇总。", answer: "按财务月汇总" },
  { action: "撤回", message: "撤回这条汇总规则。", answer: "暂无可用依据" },
];

export default function MemoryPreview() {
  const [step, setStep] = useState(1);
  const [owner, setOwner] = useState(true);
  const current = events[step];
  return (
    <section className="memory-preview" aria-label="记忆版本与权限演示">
      <div className="memory-scope">
        <strong>私人笔记</strong>
        <div role="group" aria-label="切换查询身份">
          {["本人", "同事"].map((name, i) => (
            <button key={name} aria-pressed={owner === (i === 0)} onClick={() => setOwner(i === 0)}>
              {name}
            </button>
          ))}
        </div>
      </div>
      <div role="group" aria-label="选择来源版本" className="memory-history">
        {events.map(({ action, message }, i) => (
          <button
            key={action}
            aria-pressed={step === i}
            onClick={() => setStep(i)}
          >
            <code>v{i + 1}</code>
            <span>{action}</span>
            <strong>{message}</strong>
          </button>
        ))}
      </div>
      <div className="memory-result" aria-live="polite" aria-atomic="true">
        <span>报告按什么周期汇总？</span>
        <strong>{owner ? current.answer : "暂无可用依据"}</strong>
        <small>
          {!owner ? "同事没有私人笔记的读取权限" :
            step === 2 ? "来源已撤回，不回退到旧版本" :
              `依据 · 私人笔记 / 汇总规则 · v${step + 1}`}
        </small>
      </div>
    </section>
  );
}
