# 技能、轨迹与反馈

`skill` 是有依据、能在特定条件下复用的操作经验，不是一个可以直接执行的工具，也不赋予 Agent 任何权限。比如「先核对财务月，再导出，最后用总额校验」必须说明适用对象和怎么判断完成。

## 区分观察和结论

```text
真实工具调用与响应 → action_trace ─┐
已用记忆与执行结果 → feedback ─────┴→ 按需整理 → skill 或 caution
```

`action_trace` 记录实际交互；`feedback` 关联具体记忆版本和观察结果。一次执行成功并不能证明某一条被检索到的记忆导致成功。Python 的 `MemoryUsage` 因此区分 `retrieved`（只检索）、`injected`（已放进上下文）和 `applied`（实际使用）。

## 示例：一次报表导出失败

| 观察 | 可记录的内容 | 不应推导的内容 |
| --- | --- | --- |
| Agent 提议执行导出 | 尚无完成回执 | 不能声称文件已生成 |
| 工具返回缺少部门参数 | 已失败的轨迹，可提炼为 `caution` | 不能把失败步骤当成功做法 |
| 重新提交并校验总额成功 | 保留实际操作、适用条件和完成依据 | 不认定所有项目都需要相同参数 |

在 [qwen38-27b](./presets/qwen38-27b#layers) 中，`actions` 与 `feedback` 负责记录，`skills` 与 `lessons` 是不同的消费任务，默认写入不会自动运行它们。选配[样例整理](./plugins/action-example-curate)还可保留 `example` 与 `failed_attempt`。如果依据撤回，应重新验证技能是否仍可交付。

[轨迹记录器](./plugins/action-trace) · [反馈记录器](./plugins/evidence-feedback) · [经验整理](./plugins/action-lesson) · [原生行动任务成绩](./benchmarks#main)
