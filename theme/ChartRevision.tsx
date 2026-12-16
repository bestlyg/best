import { useState } from "react";
import "./chart-revision.css";

export default function ChartRevision() {
  const [sorted, setSorted] = useState(false);
  const [latest, setLatest] = useState(false);
  const rows: [string, number | null][] = [
    ["海湾", latest ? 85 : 42],
    ["西岭", 68],
    ["江城", 0],
    ["松林", null],
  ];
  if (sorted) rows.sort((a, b) => (b[1] ?? -1) - (a[1] ?? -1));
  const total = rows.reduce((sum, [, value]) => sum + (value ?? 0), 0);
  return (
    <figure className="chart-revision rp-not-doc">
      <figcaption>各地区销量（台）</figcaption>
      <div className="controls">
        <label>
          <input
            type="checkbox"
            checked={sorted}
            onChange={(event) => setSorted(event.target.checked)}
          />
          按销量降序
        </label>
        <label>
          <input
            type="checkbox"
            checked={latest}
            onChange={(event) => setLatest(event.target.checked)}
          />
          使用更新后的表
        </label>
      </div>
      <div aria-live="polite" aria-atomic="true">
        {rows.map(([name, value]) => (
          <div key={name} className="region">
            <span>{name}</span>
            <div aria-hidden="true" className="track">
              {value !== null && <div style={{ width: value + "%" }} />}
            </div>
            <span>{value ?? "未上报"}</span>
          </div>
        ))}
        <div className="source">
          {latest ? "更新后的表" : "首版快照"} · 已上报 {total} 台
        </div>
      </div>
    </figure>
  );
}
