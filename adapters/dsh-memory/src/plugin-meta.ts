// Generated from theme/memory-catalog.json for standalone DSH plugin bundling.
export interface PluginMetaEntry {
  title: string;
  group: string;
  portName: string;
  description: string;
  tier: string;
}
export const PLUGIN_GROUPS: readonly string[] = [
  "存储与来源",
  "经历与形成",
  "事实与画像",
  "行动与反馈",
  "召回与索引",
  "融合与排序",
  "片段选择",
  "上下文组装",
  "目录与视图",
  "后台调度"
];
export const PLUGIN_META: Readonly<Record<string, PluginMetaEntry>> = {
  "action.complete": {
    "title": "行动完成消费入口",
    "group": "行动与反馈",
    "portName": "执行经验",
    "description": "复用有独立结果的行动记录，并运行宿主选定的消费流程。",
    "tier": "插件策略层"
  },
  "action.example.curate": {
    "title": "行动成功样例整理器",
    "group": "经历与形成",
    "portName": "记忆整理",
    "description": "以精确经历或行动记录为依据，任务结果不用于判断单个步骤的成败。",
    "tier": "插件策略层"
  },
  "action.example.keep_sources": {
    "title": "行动样例保源组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "按排名在首条同源原文的位置放入最多 max_examples 个成功示例，按配置保留或替换原文。保留与样例对应的原始来源。",
    "tier": "插件策略层"
  },
  "action.example.replace_sources": {
    "title": "行动样例替源组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "按排名在首条同源原文的位置放入最多 max_examples 个成功示例，按配置保留或替换原文。以样例替换对应的同源原文。",
    "tier": "插件策略层"
  },
  "action.example.replace_trace": {
    "title": "行动样例替轨组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "用成功示例替换已选中的精确父轨迹，保留其他已选证据。",
    "tier": "插件策略层"
  },
  "action.lesson": {
    "title": "行动轨迹经验提炼器",
    "group": "经历与形成",
    "portName": "记忆整理",
    "description": "每次执行最多形成一条假设。成功和失败分开，不把整局反馈当成某一步的因果结论。",
    "tier": "插件策略层"
  },
  "action.observations.expand": {
    "title": "工具观察交错扩展器",
    "group": "召回与索引",
    "portName": "证据扩展",
    "description": "按入选经验顺序交错提出工具观察，交付受当前请求余量约束。",
    "tier": "插件策略层"
  },
  "action.observed_lesson.processor": {
    "title": "观察轨迹经验处理器",
    "group": "经历与形成",
    "portName": "处理器",
    "description": "整理行动记录时按需读取已关联的工具返回，复用现有整理事务。",
    "tier": "插件策略层"
  },
  "action.trace": {
    "title": "工具行动轨迹记录器",
    "group": "行动与反馈",
    "portName": "行动记录",
    "description": "由宿主在任务结束后按原顺序提交消息引用，只记录有返回的调用，不要求或推断任务结果。",
    "tier": "插件策略层"
  },
  "adaptive.routing": {
    "title": "自适应查询路由器",
    "group": "召回与索引",
    "portName": "自适应路由",
    "description": "依据来源类型、引号表达的查找意图和可比较的候选决定工作量。",
    "tier": "插件策略层"
  },
  "adjacent_swap.compose": {
    "title": "预算末端邻句置换组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "在预算用尽时，用一条相邻原话替换排名较低且独立的原话。",
    "tier": "插件策略层"
  },
  "all.spans": {
    "title": "全量核验区间保留器",
    "group": "片段选择",
    "portName": "区间选择",
    "description": "将每个来源的已核验区间作为一组保留，由组装器一次核算整个组。",
    "tier": "插件策略层"
  },
  "anchor.compose": {
    "title": "首命中连续段预留组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "在首个命中的连续段内成组预留，默认包含整段。必需成员无法一起交付时沿用原选择。",
    "tier": "插件策略层"
  },
  "anchor.spans": {
    "title": "低频词锚点区间选择器",
    "group": "片段选择",
    "portName": "区间选择",
    "description": "优先保留低频查询词在不同位置的命中，其余预算沿用来源覆盖策略。",
    "tier": "插件策略层"
  },
  "atomic_speaker_pair.compose": {
    "title": "成对发言整体组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "给同会话相邻发言确定共同顺位，可将一对原话作为一个交付单位。不委托其他组装器，将成对发言作为整体处理。",
    "tier": "插件策略层"
  },
  "balanced.groups": {
    "title": "均衡摘要分组策略",
    "group": "经历与形成",
    "portName": "摘要分组",
    "description": "按剩余名额重新分摊节点，减少原文尾段和前部摘要之间的覆盖差异。",
    "tier": "插件策略层"
  },
  "batch.model.curate": {
    "title": "批量联合记忆整理器",
    "group": "经历与形成",
    "portName": "记忆整理",
    "description": "按主体和层级联合整理同批经历，保留每条知识或技能的直接父版本。",
    "tier": "插件策略层"
  },
  "batch.model.review": {
    "title": "批量联合来源审查器",
    "group": "经历与形成",
    "portName": "来源审查",
    "description": "联合阅读一组原始来源，形成带逐字证据和来源版本的可独立召回经历。",
    "tier": "插件策略层"
  },
  "before.section": {
    "title": "附录前正文截断过滤器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "仅保留从原文开头连续可见的正文，在附录起始行之前停止。",
    "tier": "插件策略层"
  },
  "best_rank.fusion": {
    "title": "单通道最优名次融合器",
    "group": "融合与排序",
    "portName": "排名融合",
    "description": "优先保留单通道的靠前命中，最佳名次相同才比较各通道的倒数排名之和。",
    "tier": "插件策略层"
  },
  "bigram.features": {
    "title": "词项与相邻词对特征器",
    "group": "片段选择",
    "portName": "片段特征",
    "description": "同时匹配独立词与有序相邻词对，避免将不同顺序的短语视为完全一致。",
    "tier": "插件策略层"
  },
  "boundary.compose": {
    "title": "连续段首尾状态组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "优先保留连续段的起点、首个命中与末端状态。其余成员仍按原相关性竞争。",
    "tier": "插件策略层"
  },
  "budget.compose": {
    "title": "预算与覆盖均衡组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "在一次分配中兼顾来源覆盖和格式开销，保留原始相关性作为稳定次序。",
    "tier": "插件策略层"
  },
  "budget.rank": {
    "title": "预算去重排序器",
    "group": "融合与排序",
    "portName": "重排器",
    "description": "按融合排名和字符预算选择完整证据，避免重复注入相同文本。",
    "tier": "插件策略层"
  },
  "compact.spans": {
    "title": "紧凑整源升级选择器",
    "group": "片段选择",
    "portName": "区间选择",
    "description": "保留全文优先方案的完整引用，只在完整引用和总条数都增加时改用整条来源。",
    "tier": "插件策略层"
  },
  "contextual.chunk": {
    "title": "语境增强文本分块器",
    "group": "召回与索引",
    "portName": "文本分块",
    "description": "在既有分块上添加证据的角色、主题、标题与时间，供向量模型区分语境。",
    "tier": "底层底座 · 存储索引"
  },
  "contextual_cross_encoder.rank": {
    "title": "带语境交叉编码重排器",
    "group": "融合与排序",
    "portName": "重排器",
    "description": "对去重后的证据重排，可按倒数排名融合初排与模型排序。额外传入 context_store，普通 cross_encoder.rank 不注入此依赖。",
    "tier": "插件策略层"
  },
  "coverage.composition_policy": {
    "title": "宽细粒度动态组装策略",
    "group": "上下文组装",
    "portName": "组装策略",
    "description": "按宿主声明选择宽证据或细粒度证据的组装方案。",
    "tier": "插件策略层"
  },
  "coverage.spans": {
    "title": "多源轮转覆盖选择器",
    "group": "片段选择",
    "portName": "区间选择",
    "description": "先按相关性保留各个来源的最高分区间，再按轮次分配剩余字符预算。",
    "tier": "插件策略层"
  },
  "cross_encoder.passages": {
    "title": "交叉编码全局片段过滤器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "将已获准的片段缩为一个全局候选集，交付顺序由后续组装器决定。",
    "tier": "插件策略层"
  },
  "cross_encoder.rank": {
    "title": "交叉编码重排器",
    "group": "融合与排序",
    "portName": "重排器",
    "description": "对去重后的证据重排，可按倒数排名融合初排与模型排序。",
    "tier": "插件策略层"
  },
  "cross_encoder.spans": {
    "title": "交叉编码区间重排器",
    "group": "片段选择",
    "portName": "区间选择",
    "description": "在原文投影前对每份证据的匹配区间进行相关性重排。",
    "tier": "插件策略层"
  },
  "curate.processor": {
    "title": "记忆整理处理器",
    "group": "经历与形成",
    "portName": "处理器",
    "description": "把已核验的父记忆交给 Curator，按同一空间的游标持续消费。",
    "tier": "插件策略层"
  },
  "density.compose": {
    "title": "单位预算密度组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "保留第一条可交付命中，字符紧张时比较原排序与单位预算得分两种选材。",
    "tier": "插件策略层"
  },
  "embedding.scorer": {
    "title": "向量余弦相关度评分器",
    "group": "融合与排序",
    "portName": "相关度评分",
    "description": "用查询和正文各自的编码入口打分。去重和评分结果仅在本次调用内复用。",
    "tier": "插件策略层"
  },
  "episode.review": {
    "title": "原话经历审查器",
    "group": "经历与形成",
    "portName": "来源审查",
    "description": "保留已观察的来源，以可独立召回的经历表达原话。",
    "tier": "插件策略层"
  },
  "evidence.chain": {
    "title": "文本证据关联链读取器",
    "group": "事实与画像",
    "portName": "证据链读取",
    "description": "按请求构造一条可检查的文本关联链，逐字连接不能代替语义核实。",
    "tier": "插件策略层"
  },
  "evidence.curate": {
    "title": "分层知识与技能整理器",
    "group": "经历与形成",
    "portName": "记忆整理",
    "description": "不确定的经历仍可召回；配置模型后可提炼有直接依据的知识与技能。",
    "tier": "插件策略层"
  },
  "evidence.feedback": {
    "title": "证据使用反馈记录器",
    "group": "行动与反馈",
    "portName": "反馈记录",
    "description": "复用证据链和修订幂等性，反馈不会自行改写原技能或重排权重。",
    "tier": "插件策略层"
  },
  "evidence_utility.compose": {
    "title": "边际信息效用组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "在小窗口内按相关性及边际信息重选，复用预算、来源覆盖和决策追踪。",
    "tier": "插件策略层"
  },
  "excerpt_fallback.compose": {
    "title": "空选超长摘录兜底组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "委托组装没有选中证据时，才用同一组装器尝试超长来源的原文区间。",
    "tier": "插件策略层"
  },
  "fact.corrections": {
    "title": "显式版本边冲突消解器",
    "group": "事实与画像",
    "portName": "冲突处理",
    "description": "应用明确的版本边，或以带引文的旧值匹配较早的事实。",
    "tier": "插件策略层"
  },
  "fact.corrections.curate": {
    "title": "跨源事实勘误整理器",
    "group": "经历与形成",
    "portName": "记忆整理",
    "description": "用新旧两个独立来源核验勘误。事实原版本不被覆盖。",
    "tier": "插件策略层"
  },
  "fact.corrections.expand": {
    "title": "事实更正链扩展器",
    "group": "召回与索引",
    "portName": "证据扩展",
    "description": "由已命中的旧事实提出显式更正版本，交给召回会话复核后参与组装。",
    "tier": "插件策略层"
  },
  "fact.latest": {
    "title": "最新有效单值消解器",
    "group": "事实与画像",
    "portName": "冲突处理",
    "description": "先处理显式纠正，再从仍有效的单值事实中保留最新起点，并列及无日期的依据不猜测。",
    "tier": "插件策略层"
  },
  "fact.model.review": {
    "title": "原文区间事实审查器",
    "group": "经历与形成",
    "portName": "来源审查",
    "description": "只接受有确切原文区间的陈述，来源变更或撤回使依赖旧版本的事实失效。",
    "tier": "插件策略层"
  },
  "fact.path.index": {
    "title": "事实路径索引处理器",
    "group": "经历与形成",
    "portName": "处理器",
    "description": "按空间发布可重建的路径索引，在线仍由事实读取器决定哪些结论有效。",
    "tier": "插件策略层"
  },
  "fact.path.rank_fallback": {
    "title": "事实路径重排回退器",
    "group": "事实与画像",
    "portName": "路径回退",
    "description": "在共享期限内重排可见路径，最后仍由原会话暂存整组事实。",
    "tier": "插件策略层"
  },
  "fact.path.recall": {
    "title": "结构化事实路径召回器",
    "group": "召回与索引",
    "portName": "召回策略",
    "description": "只在唯一完整的当前事实路径可用时采用它，否则交给现有召回。",
    "tier": "插件策略层"
  },
  "fact.predicates": {
    "title": "事实同义谓词词表",
    "group": "事实与画像",
    "portName": "谓词词表",
    "description": "宿主声明同义谓词，让事实读取、补查和组装共享关系键。",
    "tier": "插件策略层"
  },
  "fact.question": {
    "title": "结构化事实查询规划器",
    "group": "事实与画像",
    "portName": "事实规划",
    "description": "向模型发送本次问题、谓词说明及可选的已核验首跳。",
    "tier": "插件策略层"
  },
  "fact.reader": {
    "title": "时序有效事实读取器",
    "group": "事实与画像",
    "portName": "事实读取",
    "description": "按提交日志还原当时可知的版本，再按业务有效时间和当前来源策略回读。",
    "tier": "插件策略层"
  },
  "fact.resolve.compose": {
    "title": "入围事实消解组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "比较已入围的事实版本，保留授权范围内的有效值与原始证据引用。",
    "tier": "插件策略层"
  },
  "fact.row.review": {
    "title": "结构化数据行事实审查器",
    "group": "经历与形成",
    "portName": "来源审查",
    "description": "只处理指定连接的完整行。行版本变化时连同未变字段一起换用新依据。",
    "tier": "插件策略层"
  },
  "fact.speaker.subject": {
    "title": "说话人事实主体解析器",
    "group": "事实与画像",
    "portName": "事实主体",
    "description": "只入库说话者本人的事实，拒绝把他人、复数代词或无身份的发言归给本人。",
    "tier": "插件策略层"
  },
  "feedback.lesson.processor": {
    "title": "应用反馈经验处理器",
    "group": "经历与形成",
    "portName": "处理器",
    "description": "复用整理事务，仅从已经实际应用的反馈生成独立的技能或提醒。",
    "tier": "插件策略层"
  },
  "index.processor": {
    "title": "检索索引同步处理器",
    "group": "经历与形成",
    "portName": "处理器",
    "description": "将召回插件的索引同步暴露给同一个具名任务调度入口。",
    "tier": "插件策略层"
  },
  "inline.source": {
    "title": "内联消息来源提供方",
    "group": "存储与来源",
    "portName": "来源提供方",
    "description": "在授权空间内直接回读来源记录携带的正文。",
    "tier": "底层底座 · 数据源"
  },
  "interaction_order.compose": {
    "title": "工具交互归拢组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "在固定选材里只归拢完整的工具交互，保留其他证据的相对顺序。",
    "tier": "插件策略层"
  },
  "interleave.fusion": {
    "title": "多轮交替排名融合器",
    "group": "融合与排序",
    "portName": "排名融合",
    "description": "每轮独立融合通道，再从原问题起交替取尚未出现的版本引用。",
    "tier": "插件策略层"
  },
  "interval.scheduler": {
    "title": "定时与变更唤醒调度器",
    "group": "后台调度",
    "portName": "任务调度",
    "description": "为本次运行创建兼容定时轮询和变更唤醒的进程内调度器。",
    "tier": "核心引擎层"
  },
  "json.fields": {
    "title": "JSON 顶层字段投影器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "把获准 JSON 对象的顶层字段投影为原文区间，无法确认结构时沿用输入。",
    "tier": "插件策略层"
  },
  "json.first_line": {
    "title": "JSON 字段首行提取器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "在已核验的完整 JSON 来源中交付指定字符串字段的首行原文。",
    "tier": "插件策略层"
  },
  "json.records.compose": {
    "title": "JSON 主字段与整记组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "按正常排名保留主要字段，再按查询匹配补充整个记录和原文坐标。",
    "tier": "插件策略层"
  },
  "lexical.bm25": {
    "title": "BM25 词法检索器",
    "group": "召回与索引",
    "portName": "检索器",
    "description": "本地 BM25 词法检索，可按语义层和原始来源范围控制候选。",
    "tier": "插件策略层"
  },
  "lexical_window.passages": {
    "title": "词面命中长文收窄器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "只收窄带词面命中的完整长原文，保留既定的来源集合。",
    "tier": "插件策略层"
  },
  "lineage_order.compose": {
    "title": "派生与出处相邻组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "将已入选的派生证据与唯一归属的完整出处相邻交付。",
    "tier": "插件策略层"
  },
  "linked.passages": {
    "title": "逆文档频率关联句过滤器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "按逆文档频率选出直接依据，再用其中查询未提及的词连接到其他原句。",
    "tier": "插件策略层"
  },
  "local.directory": {
    "title": "本地只读目录提供方",
    "group": "目录与视图",
    "portName": "目录提供方",
    "description": "将宿主指定的空间根目录映射为只读目录，限制文件大小并拒绝跟随符号链接。",
    "tier": "应用与视图层"
  },
  "local.files": {
    "title": "本地目录不可变正文卷",
    "group": "存储与来源",
    "portName": "正文存储",
    "description": "在专用目录卷中创建按摘要命名的不可变正文。",
    "tier": "底层底座 · 存储索引"
  },
  "long_source.passages": {
    "title": "长原文分流片段过滤器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "长原始来源进入可插拔的片段筛选，短来源和派生依据保留原区间。",
    "tier": "插件策略层"
  },
  "markdown.index": {
    "title": "Markdown 目录索引渲染器",
    "group": "目录与视图",
    "portName": "目录渲染",
    "description": "将当前目录可见条目渲染成 Markdown 链接列表，跳过动态索引页自身。",
    "tier": "应用与视图层"
  },
  "match.excerpt": {
    "title": "首命中居中摘录定位器",
    "group": "片段选择",
    "portName": "摘录定位",
    "description": "以首个命中为中心，在原文边界处移动窗口以保留可用字符。",
    "tier": "插件策略层"
  },
  "measured.chunk": {
    "title": "防截断计量文本分块器",
    "group": "召回与索引",
    "portName": "文本分块",
    "description": "保留内层分块的顺序、原文坐标和上下文，只拆分会被编码器截断的块。",
    "tier": "底层底座 · 存储索引"
  },
  "measured.compose": {
    "title": "宿主计量裁剪组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "在原组装结果上按宿主计量选择完整证据，先确定可交付集合，再做跨条裁剪。",
    "tier": "插件策略层"
  },
  "measured.query": {
    "title": "超长查询分段向量编码器",
    "group": "召回与索引",
    "portName": "向量编码",
    "description": "正文索引不变，超长查询分段调用原查询编码器，按原文长度合成一个检索向量。",
    "tier": "底层底座 · 外部模型"
  },
  "measured_query.search": {
    "title": "超长查询分段检索器",
    "group": "召回与索引",
    "portName": "检索器",
    "description": "按宿主计量分段查询同一通道，再融合各段的候选和出处区间。",
    "tier": "插件策略层"
  },
  "memory.files": {
    "title": "内存不可变正文卷",
    "group": "存储与来源",
    "portName": "正文存储",
    "description": "在专用内存卷中保存不可变正文。",
    "tier": "底层底座 · 存储索引"
  },
  "memory.store": {
    "title": "内存 SQLite 语义库",
    "group": "存储与来源",
    "portName": "语义库",
    "description": "使用 SQLite 内存数据库，保持与持久化 SQLite 同一事务及查询契约。",
    "tier": "底层底座 · 存储索引"
  },
  "memory.vector": {
    "title": "内存精确余弦向量索引",
    "group": "存储与来源",
    "portName": "向量索引",
    "description": "精确余弦向量索引，适于单机和契约测试。",
    "tier": "底层底座 · 存储索引"
  },
  "model.eligibility": {
    "title": "模型合规使用限制过滤器",
    "group": "召回与索引",
    "portName": "使用限制",
    "description": "使用模型判断候选是否符合已生效的自然语言使用限制。",
    "tier": "核心引擎层"
  },
  "model.passages": {
    "title": "模型选号片段过滤器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "让模型选择请求内的片段编号，编号到原文区间的映射始终留在本地。",
    "tier": "插件策略层"
  },
  "model.planner": {
    "title": "模型驱动补查规划器",
    "group": "召回与索引",
    "portName": "补查规划",
    "description": "模型只看到截断的正文和局部编号。模型的部署和数据边界由宿主选择。",
    "tier": "插件策略层"
  },
  "model.query": {
    "title": "模型多查询改写检索器",
    "group": "召回与索引",
    "portName": "检索器",
    "description": "生成多个独立查询，保留原始查询并融合各自的候选排名。",
    "tier": "插件策略层"
  },
  "model.rank": {
    "title": "生成模型分批重排器",
    "group": "融合与排序",
    "portName": "重排器",
    "description": "先分批挑选有用证据，再按相关性和预算合并，输出原证据引用。",
    "tier": "插件策略层"
  },
  "model.review": {
    "title": "动态模型经历审查器",
    "group": "经历与形成",
    "portName": "来源审查",
    "description": "从来源提出带逐字依据的经历与使用限制，适合动态模型提炼。",
    "tier": "插件策略层"
  },
  "neighbor.compose": {
    "title": "邻句名次辅助组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "仅用本次候选中相邻原话的原始名次辅助选材，再按宿主预算交付。",
    "tier": "插件策略层"
  },
  "neighborhood.rank": {
    "title": "锚点邻句优先重排器",
    "group": "融合与排序",
    "portName": "重排器",
    "description": "围绕高相关锚点优先保留相邻原话，让上下文预算覆盖完整交互。",
    "tier": "插件策略层"
  },
  "observation.compose": {
    "title": "历史观察追加组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "追加一条精确历史观察，必要时仅替换一条宿主明确标记的尾部原文。",
    "tier": "插件策略层"
  },
  "omit_layers.compose": {
    "title": "指定层级过滤组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "省略已选集合中的指定层，保留其余条目的顺序和原子组。",
    "tier": "插件策略层"
  },
  "ordered_evidence.recall": {
    "title": "有序整组证据召回器",
    "group": "召回与索引",
    "portName": "召回策略",
    "description": "命中整组有效版本时按原序交付，否则沿用正常召回及其索引。",
    "tier": "插件策略层"
  },
  "overflow.excerpt": {
    "title": "超长来源单窗摘录器",
    "group": "片段选择",
    "portName": "超长来源",
    "description": "为原本不可能整条入选的来源定位一个原文窗口，保留可完整交付的证据优先级。",
    "tier": "插件策略层"
  },
  "overview.ordered": {
    "title": "会话均匀抽样检索器",
    "group": "召回与索引",
    "portName": "检索器",
    "description": "应用显式选择此通道。按会话和序号均匀抽样，不根据问题措辞切换策略。",
    "tier": "插件策略层"
  },
  "pair.compose": {
    "title": "请求响应成对预算组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "给同一条请求及其全部响应一起分配预算，不补读池外来源。",
    "tier": "插件策略层"
  },
  "paired_utility.compose": {
    "title": "双方案效用择优组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "在同一次授权召回内比较两套完整组装结果，不合并两侧片段或改写正文。",
    "tier": "插件策略层"
  },
  "profile.evolution": {
    "title": "用户画像演化整理器",
    "group": "经历与形成",
    "portName": "记忆整理",
    "description": "按宿主确认的顺序关联两条自述。模型不覆盖原事实，也不决定生效日期。",
    "tier": "插件策略层"
  },
  "profile.relation.review": {
    "title": "画像关系提案复核器",
    "group": "事实与画像",
    "portName": "修订选择",
    "description": "按已核验的先后独立判断关系，只选择提案里的原标签。",
    "tier": "插件策略层"
  },
  "profile.review": {
    "title": "用户画像自述审查器",
    "group": "经历与形成",
    "portName": "来源审查",
    "description": "把自述原文作为可查的事实依据，保留适用条件、例外和可能相互矛盾的历史。",
    "tier": "插件策略层"
  },
  "profile.span.review": {
    "title": "带原文区间画像审查器",
    "group": "经历与形成",
    "portName": "来源审查",
    "description": "把自述原文作为可查的事实依据，保留适用条件、例外和可能相互矛盾的历史。与 profile.review 共用实现，但启用 extract_spans，支持按原文区间提取。",
    "tier": "插件策略层"
  },
  "profile.updates.expand": {
    "title": "画像更新关系扩展器",
    "group": "召回与索引",
    "portName": "证据扩展",
    "description": "按已命中的精确事实版本补查关系，版本、授权与依赖由召回会话复核。",
    "tier": "插件策略层"
  },
  "proximity.planner": {
    "title": "共现词补查规划器",
    "group": "召回与索引",
    "portName": "补查规划",
    "description": "在获准证据中找出与当前查询词共现的新词，无需调用规划模型。",
    "tier": "插件策略层"
  },
  "query.excerpt": {
    "title": "低频查询词摘录定位器",
    "group": "片段选择",
    "portName": "摘录定位",
    "description": "从同一证据的多个命中中，选出覆盖低频查询词较多的原文窗口。",
    "tier": "插件策略层"
  },
  "query_overlap.compose": {
    "title": "独立原文区间释放组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "将独立原始来源投影为精确区间，可在选材前释放预算。",
    "tier": "插件策略层"
  },
  "rebalance.compose": {
    "title": "长源缩窗增量组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "缩短有限的长来源来增加完整证据，保留已选引用及其相对顺序。",
    "tier": "插件策略层"
  },
  "recall.pipeline": {
    "title": "标准多阶段召回流水线",
    "group": "召回与索引",
    "portName": "召回策略",
    "description": "官方召回编排插件；检索规模与各阶段策略由宿主注入。",
    "tier": "插件策略层"
  },
  "recency_order.compose": {
    "title": "同层主体时间倒序组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "同层同主体按发生时间倒序交付，其他条目保持原有相对位置和原子组。",
    "tier": "插件策略层"
  },
  "recursive.union": {
    "title": "递归目录合并器",
    "group": "目录与视图",
    "portName": "目录合并",
    "description": "合并同名目录并保留其来源，对冲突文件分配别名，同时生成 index.md 条目。",
    "tier": "应用与视图层"
  },
  "relative.fusion": {
    "title": "相对分差归一化融合器",
    "group": "融合与排序",
    "portName": "排名融合",
    "description": "按通道内的相对分差融合，要求各通道均以更高的原始分数表示更相关。",
    "tier": "插件策略层"
  },
  "relevant.section": {
    "title": "高相关完整章节过滤器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "按查询词覆盖排序，将相关的完整章节提供给后续预算选择。",
    "tier": "插件策略层"
  },
  "remainder.compose": {
    "title": "剩余预算补源组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "先固定普通预算选材，再用余量按原排名补入其他来源的查询命中。",
    "tier": "插件策略层"
  },
  "representation.compose": {
    "title": "等价层优先表达组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "对委托已选中的等价证据优先交付一层，按原始来源版本判断是否属于同一条经历。",
    "tier": "插件策略层"
  },
  "request.criteria.review": {
    "title": "指定条件原话审查器",
    "group": "经历与形成",
    "portName": "来源审查",
    "description": "从宿主指定的发言人提取带完整条件的原话，按经历发布。",
    "tier": "插件策略层"
  },
  "retained_neighbor.compose": {
    "title": "前缀锁定邻句竞争组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "固定原交付前缀，再让相邻原话或有明确关联的回复竞争剩余预算。",
    "tier": "插件策略层"
  },
  "review.processor": {
    "title": "来源审查处理器",
    "group": "经历与形成",
    "portName": "处理器",
    "description": "把来源变更交给可选 Reviewer，由核心统一提交修订及进度。",
    "tier": "插件策略层"
  },
  "rrf.fusion": {
    "title": "倒数排名融合器（RRF）",
    "group": "融合与排序",
    "portName": "排名融合",
    "description": "对各通道内同一引用的首次排名计算倒数排名分数，再跨通道累加。",
    "tier": "插件策略层"
  },
  "scored_neighbor.compose": {
    "title": "满额邻句增补组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "条数触顶时为已选靠前原话补一条相关邻句，保留其余交付。",
    "tier": "插件策略层"
  },
  "semantic.claim": {
    "title": "结构化断言检索器",
    "group": "召回与索引",
    "portName": "检索器",
    "description": "结构化查询规划器由宿主注入，SQL 仅执行类型化条件。",
    "tier": "插件策略层"
  },
  "semantic.episode.review": {
    "title": "语义叙事经历审查器",
    "group": "经历与形成",
    "portName": "来源审查",
    "description": "只让模型提出边界和带引文的叙事，身份、成员、时间和出处由来源确定。",
    "tier": "插件策略层"
  },
  "semantic.scene.curate": {
    "title": "语义场景聚合整理器",
    "group": "经历与形成",
    "portName": "记忆整理",
    "description": "按主体或宿主声明的会话组整理场景。模型可拒绝主题不连贯或包含冲突的合并。",
    "tier": "插件策略层"
  },
  "semantic.scene.expand": {
    "title": "同场景关联事件扩展器",
    "group": "召回与索引",
    "portName": "证据扩展",
    "description": "从已核验事件或其原文命中找到同场的版本引用，交由召回核心回读。",
    "tier": "插件策略层"
  },
  "semantic.scene.profile": {
    "title": "场景参与者画像整理器",
    "group": "经历与形成",
    "portName": "记忆整理",
    "description": "从当前场景中同一参与者的原话提出画像线索。显式自述继续由现有画像 Reviewer 形成。",
    "tier": "插件策略层"
  },
  "semantic.scene.repair": {
    "title": "语义场景换版修复处理器",
    "group": "经历与形成",
    "portName": "处理器",
    "description": "当来源或事件换版时，从仍有效的原成员重建场景摘要和索引。",
    "tier": "插件策略层"
  },
  "semantic.window.processor": {
    "title": "语义窗口事件处理器",
    "group": "经历与形成",
    "portName": "处理器",
    "description": "从当前来源重建受影响的序号窗口，并原子更新事件版本和消费游标。",
    "tier": "插件策略层"
  },
  "sentence.context": {
    "title": "完整句界上下文对齐器",
    "group": "片段选择",
    "portName": "片段上下文",
    "description": "引文之外的文字到最近的句界或换行结束，保持原引文完整。",
    "tier": "插件策略层"
  },
  "sentence.window": {
    "title": "完整原句命中定位器",
    "group": "片段选择",
    "portName": "窗口定位",
    "description": "尽量交付包含原词法命中的完整原句，沿用原排序与字符上限。",
    "tier": "插件策略层"
  },
  "session.compose": {
    "title": "会话连续顺序重排组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "先由委托选材，再按会话顺序或连续片段交付，不添加或移除证据。",
    "tier": "插件策略层"
  },
  "session.passages": {
    "title": "会话顺序语境过滤器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "按会话位置为筛选器排序，再按策略补充已获准的会话上下文。",
    "tier": "插件策略层"
  },
  "session_cohesion.compose": {
    "title": "首命中会话内聚组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "按首条命中顺序在靠前会话后补齐同会话候选，再交给委托组装器按预算选材。",
    "tier": "插件策略层"
  },
  "session_cross_encoder.rank": {
    "title": "会话覆盖交叉编码重排器",
    "group": "融合与排序",
    "portName": "重排器",
    "description": "固定精排名额，保留初排头部并给覆盖较少的可见会话补充候选。",
    "tier": "插件策略层"
  },
  "sliding_text.chunk": {
    "title": "滑窗重叠文本分块器",
    "group": "召回与索引",
    "portName": "文本分块",
    "description": "按固定字符预算和重叠区间切分长正文，保证首尾及中间内容均可建立索引。",
    "tier": "底层底座 · 存储索引"
  },
  "source.adjacent": {
    "title": "同会话邻近原话扩展器",
    "group": "召回与索引",
    "portName": "证据扩展",
    "description": "通过宿主给出的会话与序号找邻近原话，不假设任意 ID 可按字符串推断顺序。",
    "tier": "插件策略层"
  },
  "source.lineage": {
    "title": "派生记忆溯源扩展器",
    "group": "召回与索引",
    "portName": "证据扩展",
    "description": "从排名靠前的候选沿证据链补充其原始来源。",
    "tier": "插件策略层"
  },
  "source.projection": {
    "title": "派生溯源投影重排器",
    "group": "融合与排序",
    "portName": "重排器",
    "description": "融合来源直接命中与派生记忆的来源链命中，仅返回可回读的原始证据。",
    "tier": "插件策略层"
  },
  "source.qualified": {
    "title": "摘要后缀重名解决器",
    "group": "目录与视图",
    "portName": "同名处理",
    "description": "从文件引用生成稳定的摘要后缀，扩展后缀长度以避开已占用名称。",
    "tier": "应用与视图层"
  },
  "source.request": {
    "title": "响应关联前序请求扩展器",
    "group": "召回与索引",
    "portName": "证据扩展",
    "description": "按响应明确引用的版本补查先前请求，不遍历可见空间或推断相邻关系。",
    "tier": "插件策略层"
  },
  "source_projection.compose": {
    "title": "派生出处融合组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "在已有重排顺序上融合派生出处，将原话交给宿主的预算组装器。",
    "tier": "插件策略层"
  },
  "speaker.bm25": {
    "title": "含说话人 BM25 检索器",
    "group": "召回与索引",
    "portName": "检索器",
    "description": "本地 BM25 词法检索，可按语义层和原始来源范围控制候选。相比 lexical.bm25，工厂显式启用 include_speaker，把说话人纳入检索。",
    "tier": "插件策略层"
  },
  "speaker_pair_rank.compose": {
    "title": "成对发言定序委托组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "给同会话相邻发言确定共同顺位，可将一对原话作为一个交付单位。先确定成对发言的顺位，再交给 delegate 选材。",
    "tier": "插件策略层"
  },
  "sql.directory": {
    "title": "语义存储目录提供方",
    "group": "目录与视图",
    "portName": "目录提供方",
    "description": "按记忆层级将语义存储中的当前记忆投影为目录和 Markdown 文件。",
    "tier": "应用与视图层"
  },
  "sqlite.fts": {
    "title": "SQLite 全文检索器",
    "group": "召回与索引",
    "portName": "检索器",
    "description": "SQLite 事务内维护的全文索引。",
    "tier": "插件策略层"
  },
  "sqlite.store": {
    "title": "持久化 SQLite 语义库",
    "group": "存储与来源",
    "portName": "语义库",
    "description": "在 SQLite 事务中维护版本、证据关系、全文索引、事件及消费者进度。",
    "tier": "底层底座 · 存储索引"
  },
  "sqlite.timeline": {
    "title": "SQLite 完整对话补充检索器",
    "group": "召回与索引",
    "portName": "检索器",
    "description": "从已建立全文索引的来源补充完整对话，供预算较大的场景与其他通道组合。",
    "tier": "插件策略层"
  },
  "sqlite.vector": {
    "title": "SQLite 持久化向量索引",
    "group": "存储与来源",
    "portName": "向量索引",
    "description": "用本地 SQLite 持久化分块，按可读空间执行精确余弦检索。",
    "tier": "底层底座 · 存储索引"
  },
  "summary.index": {
    "title": "记忆标题摘要渲染器",
    "group": "目录与视图",
    "portName": "目录渲染",
    "description": "按需总结可入模的当前记忆标题。外部文件、原始内容和路径均不发送给模型。",
    "tier": "应用与视图层"
  },
  "support.budget": {
    "title": "顺序定额支持材料选择器",
    "group": "经历与形成",
    "portName": "支持材料选择",
    "description": "按候选顺序放入完整正文，过长的记录不占用后续记录的名额。",
    "tier": "插件策略层"
  },
  "support.passages": {
    "title": "关联依据补全过滤器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "从当前输入中补齐关联依据，可选地在起点与补充片段中重新筛选。",
    "tier": "插件策略层"
  },
  "term.window": {
    "title": "低频词覆盖窗口定位器",
    "group": "片段选择",
    "portName": "窗口定位",
    "description": "以命中词为中心，优先覆盖多种低频查询词，减少重复区间。",
    "tier": "插件策略层"
  },
  "terms.features": {
    "title": "独立词项统计特征器",
    "group": "片段选择",
    "portName": "片段特征",
    "description": "默认按独立词项统计出现该词的片段数。",
    "tier": "插件策略层"
  },
  "transition.overlap": {
    "title": "重复复述去重过滤器",
    "group": "片段选择",
    "portName": "片段过滤",
    "description": "只有下一步完整复述了上一步输出时才省略前一份，保留调用、状态和后续输入。",
    "tier": "插件策略层"
  },
  "tree.summary": {
    "title": "树形分层摘要合并器",
    "group": "经历与形成",
    "portName": "摘要合并",
    "description": "每层按有序版本分组，落单节点上移，最终根的依赖链覆盖全部输入。",
    "tier": "插件策略层"
  },
  "types.policy": {
    "title": "记忆层依赖图策略",
    "group": "存储与来源",
    "portName": "依赖策略",
    "description": "键为注册类型，值为允许的父类型。空列表表示只接受直接来源。",
    "tier": "核心引擎层"
  },
  "vector.search": {
    "title": "分块向量语义检索器",
    "group": "召回与索引",
    "portName": "检索器",
    "description": "用分块向量检索当前授权空间，按配置返回命中区间或完整来源引用。",
    "tier": "插件策略层"
  },
  "verbatim_coverage.compose": {
    "title": "去重事实换原文组装器",
    "group": "上下文组装",
    "portName": "上下文组装",
    "description": "原文已经交付逐字内容时，用重复事实的预算补入其他原文。",
    "tier": "插件策略层"
  },
  "view.service": {
    "title": "授权只读视图服务",
    "group": "目录与视图",
    "portName": "授权视图",
    "description": "装配可选视图策略及目录组件，保持核心引擎独立于目录业务。",
    "tier": "应用与视图层"
  },
  "whole_first.spans": {
    "title": "全文优先降级窗口选择器",
    "group": "片段选择",
    "portName": "区间选择",
    "description": "按原相关度逐项尝试已获准的全文，放不下再沿用该版本的命中窗口。",
    "tier": "插件策略层"
  },
  "whole_text.chunk": {
    "title": "整段原文分块器",
    "group": "召回与索引",
    "portName": "文本分块",
    "description": "将非空正文作为一个分块，保留完整字符范围。",
    "tier": "底层底座 · 存储索引"
  },
  "window.processor": {
    "title": "会话滑窗经历处理器",
    "group": "经历与形成",
    "portName": "处理器",
    "description": "将具备同一会话、稳定序号的相邻来源组成版本化经历，保留精确出处。",
    "tier": "插件策略层"
  },
  "dreaming.consolidate": {
    "title": "离线整理与投递演化（Dreaming）",
    "group": "经历与形成",
    "portName": "处理器",
    "description": "将零散经历聚合为带证据链的 knowledge 专题页，并在控制面自动升降级投递档位（不覆盖人工覆写）。",
    "tier": "插件策略层"
  },
  "windowed.scorer": {
    "title": "长文滑窗峰值评分器",
    "group": "融合与排序",
    "portName": "相关度评分",
    "description": "为长候选正文分窗打分，取最高窗口分数作为整条候选的相关性。",
    "tier": "插件策略层"
  },
  "word.window": {
    "title": "完整词界窗口定位器",
    "group": "片段选择",
    "portName": "窗口定位",
    "description": "保留命中及窗口宽度，在允许的移动范围内选择最近的两端完整词界。",
    "tier": "插件策略层"
  }
};
