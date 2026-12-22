import { useState } from "react";
import "./products.css";

const files = [
  {
    path: "/docs/guide.md",
    source: "GitVolume",
    access: "只读",
    value: "# Project guide",
  },
  {
    path: "/assets/data.csv",
    source: "HttpVolume",
    access: "只读",
    value: "item,price\ncoffee,24\ntea,18",
  },
  {
    path: "/drafts/report.txt",
    source: "MemoryVolume",
    access: "可读写",
    value: "本次合计 42 元",
  },
];

export default function FilePreview() {
  const [file, select] = useState(files[1]);
  const [python, setPython] = useState(true);
  return (
    <section className="vfs-preview" aria-label="文件路径示例">
      <div className="vfs-bar">
        <span>挂载视图</span>
        <div>
          {["Python", "TypeScript"].map((name) => (
            <button
              key={name}
              aria-pressed={python === (name === "Python")}
              onClick={() => setPython(name === "Python")}
            >
              {name}
            </button>
          ))}
        </div>
      </div>
      {files.map((f) => (
        <button
          key={f.path}
          className="vfs-item"
          onClick={() => select(f)}
          aria-pressed={file === f}
        >
          <svg
            width="19"
            height="19"
            viewBox="0 0 20 20"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="M2 5a1 1 0 0 1 1-1h5l2 2h7a1 1 0 0 1 1 1v9H2z"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
          </svg>
          <code>{f.path}</code>
          <span>{f.source}</span>
        </button>
      ))}
      <div className="vfs-read" aria-live="polite">
        <code>
          <span className="keyword">await</span> fs.
          {python ? "read_file" : "readFile"}(
          <span className="path">"{file.path}"</span>)
        </code>
        <pre>{file.value}</pre>
        <span>
          {file.source} · {file.access}
        </span>
      </div>
    </section>
  );
}
