import { useState } from "react";
import { withBase } from "@rspress/core/runtime";
import "./memory-catalog.css";

const paths = [
  {
    name: "经历与技能",
    hint: "示例采用 evidence.curate 的默认转换规则，需要显式配置整理任务。离线 advanced 默认只即时处理经历。",
    steps: [
      [
        "来源",
        "Source",
        "用户：先核对财务月，再按部门导出报表。",
        "inline-source",
      ],
      ["经历", "episode", "会议中确认了报表导出顺序。", "episode-review"],
      [
        "知识",
        "knowledge",
        "该项目按财务月统计，报表按部门拆分。",
        "evidence-curate",
      ],
      [
        "技能",
        "skill",
        "核对财务月 → 按部门分组 → 导出并核对合计。",
        "curate-processor",
      ],
    ],
  },
  {
    name: "事实与画像",
    hint: "这里是两条独立发言，不是对同一消息的编辑。只有保留两份可用依据，才能解释偏好变化。",
    steps: [
      [
        "两条来源",
        "Source × 2",
        "周一：我习惯看月报。周五：以后改看周报。",
        "inline-source",
      ],
      [
        "两条自述",
        "fact × 2",
        "分别保留月报、周报的原话及来源版本。",
        "profile-review",
      ],
      [
        "变化关系",
        "profile_evolution",
        "周五的自述更新了周一的报表偏好。",
        "profile-evolution",
      ],
    ],
  },
  {
    name: "行动与反馈",
    hint: "轨迹必须来自已经返回的工具调用。成功经验和失败警示是两种可能的产物，不会根据计划自动判定成功。",
    steps: [
      ["执行来源", "Source", "导出调用返回：缺少部门参数。", "inline-source"],
      [
        "行动轨迹",
        "action_trace",
        "记录调用、已收到的结果和失败状态。",
        "action-trace",
      ],
      [
        "失败警示",
        "caution",
        "按部门导出前，先确认部门参数已填写。",
        "action-lesson",
      ],
    ],
  },
];

export default function MemoryLayers() {
  const [selected, select] = useState(0);
  const [withdrawn, withdraw] = useState(false);
  const path = paths[selected];
  return (
    <section className="mc-box mc-layers">
      <div className="mc-tabs" role="group" aria-label="记忆路径">
        {paths.map((p, i) => (
          <button
            key={p.name}
            aria-pressed={selected === i}
            onClick={() => {
              select(i);
              withdraw(false);
            }}
          >
            {p.name}
          </button>
        ))}
      </div>
      <div className="mc-count">
        <b>示例 · {withdrawn ? "撤回后" : "来源可见"}</b>
        <button onClick={() => withdraw(!withdrawn)}>
          {withdrawn
            ? "重置示例"
            : selected === 1
              ? "撤回周五发言"
              : "撤回来源"}
        </button>
      </div>
      <div aria-live="polite">
        {path.steps.map(([label, layer, example, slug], i) => (
          <div key={layer} className="mc-step" data-invalid={withdrawn}>
            <div>
              <b>{label}</b> <code>{layer}</code>
            </div>
            <div>
              {withdrawn
                ? selected === 1 && i < 2
                  ? i === 0
                    ? "周一发言仍可见，周五发言已撤回。"
                    : "只保留周一的可见依据。"
                  : i === 0
                    ? "来源已撤回，停止交付。"
                    : "依据不再有效，当前读取不交付这条记录。"
                : example}
            </div>
            <a href={withBase("/memory/plugins/" + slug)}>
              {slug.replaceAll("-", ".")}
            </a>
          </div>
        ))}
      </div>
      <small>{path.hint}</small>
    </section>
  );
}
