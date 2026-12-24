import { withBase } from "@rspress/core/runtime";
import { memoryGuide } from "./memorySections";

export default function MemoryGuide() {
  return (
    <nav className="memory-guide" aria-label="BestMemory 文档目录">
      {memoryGuide.map(({ title, question, pages }, i) => (
        <section key={title}>
          <h3>
            <span>{String(i + 1).padStart(2, "0")}</span>
            {title}
          </h3>
          <p>{question}</p>
          <ul>
            {pages.map(([name, path]) => (
              <li key={path}>
                <a href={withBase("/memory/" + path)}>{name}</a>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </nav>
  );
}
