# 经历：保留发生过的事

经历 `episode` 把一次可回溯的观察组织成可独立召回的记录。它回答「当时说了什么、做了什么」，不是对未来行为的指令。

## 一条消息和一条经历

用户发来「七月起改用财务月」。原消息是 `SourceRef(reports, inline, rule-7, v2)`；在同一空间内，经历有自己的 `MemoryRef`，直接来源 `sources` 才指向 `rule-7@v2`。两者版本号不是同一个计数器。

| 需要保留的单位 | 可选实现 | 需要的输入 |
| --- | --- | --- |
| 一条消息的原话 | [episode.review](./plugins/episode-review) | 允许复制的非空正文、稳定来源 ID |
| 相邻多轮对话 | [window.processor](./plugins/window-processor) | 可信会话标识和稳定序号 |
| 能独立解释的事件 | [semantic.episode.review](./plugins/semantic-episode-review) | 带原文依据的事件边界与模型提案 |

## 更正以后

原话经历按连接和来源 ID 找到当前经历。同一来源版本不会反复生成新经历。消息换版时更新经历引用；撤回后，当前读取不能再交付基于旧原文的结论。若只等待了 `accepted`，还需运行处理器，不能靠查看目录判断来源是否已提交。

试运行[离线 advanced](./presets/advanced-offline)和[视图示例](./views#example)。如果只需要找原话，直接调用 [default](./presets/default) 即可。
