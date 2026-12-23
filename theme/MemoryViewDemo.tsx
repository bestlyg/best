import { useState } from "react";
import "./memory-catalog.css";

const mounts = [
  {
    path: "personal",
    space: "private",
    body: "我习惯先看摘要。",
    file: "个人偏好",
  },
  {
    path: "team",
    space: "reports",
    body: "团队周五提交报表。",
    file: "团队规则",
  },
];

export default function MemoryViewDemo() {
  const [role, setRole] = useState(0);
  const [selected, select] = useState("team");
  const visible = mounts.slice(role);
  const current = visible.find((m) => m.path === selected);
  return (
    <section className="mc-box mc-view">
      <strong>同一份 reports 视图，切换请求身份</strong>
      <div className="mc-tabs" role="group" aria-label="选择视图身份">
        {["本人", "同事", "无权限"].map((name, i) => (
          <button
            key={name}
            aria-pressed={role === i}
            onClick={() => {
              setRole(i);
              select("team");
            }}
          >
            {name}
          </button>
        ))}
      </div>
      <div aria-live="polite">
        <small>
          可读空间：{visible.map((m) => m.space).join("、") || "空集合"}
        </small>
        <div className="mc-view-files">
          <div>
            <b>/</b>
            <div>├ index.md</div>
            {visible.map((m) => (
              <button
                key={m.path}
                aria-pressed={current === m}
                onClick={() => select(m.path)}
              >
                /{m.path}/
              </button>
            ))}
          </div>
          <div>
            {current ? (
              <>
                <small>sql-memory · {current.space} · episode</small>
                <b>/{current.path}/index.md</b>
                <div>└ {current.file}（示意文件名）</div>
                <div className="mc-body">{current.body}</div>
              </>
            ) : (
              <strong>没有可见的挂载目录。根索引不包含记忆条目。</strong>
            )}
          </div>
        </div>
      </div>
      <small>
        这是静态示意。实际文件名由 SDK 生成；程序先列目录，再打开返回的文件。
      </small>
    </section>
  );
}
