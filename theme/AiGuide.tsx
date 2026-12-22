import { useState, useEffect, useRef } from "react";
import { withBase } from "@rspress/core/runtime";

export default function AiGuide({ product = "sandbox" }: { product?: string }) {
  const url = withBase(`/${product}/llms.txt`);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  async function copyGuide() {
    clearTimeout(timer.current);
    setBusy(true);
    try {
      const response = await fetch(url);
      if (
        !response.ok ||
        !response.headers.get("content-type")?.startsWith("text/plain")
      )
        throw Error("Unavailable guide");
      await navigator.clipboard.writeText(await response.text());
      setMessage("已复制指南");
    } catch {
      setMessage("请打开纯文本手动复制");
    } finally {
      setBusy(false);
      timer.current = setTimeout(() => setMessage(""), 4000);
    }
  }
  return (
    <div className="ai-guide">
      <div>
        <a href={url} target="_blank" rel="noopener">
          AI 纯文本指南
        </a>
        <span>包含安装、导入、可运行示例和权限说明</span>
      </div>
      <button type="button" disabled={busy} onClick={copyGuide}>
        <svg
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.7"
          aria-hidden="true"
        >
          <rect x="8" y="8" width="13" height="13" rx="2" />
          <path d="M15 5V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h1" />
        </svg>
        <span aria-live="polite">{message || "复制给 AI"}</span>
      </button>
    </div>
  );
}
