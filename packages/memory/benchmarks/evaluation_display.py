"""终端与中文报告共用同一份运行说明。只消费调度器确认过的成绩，进度不参与评分。"""

from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import time
from urllib.parse import urlsplit

from evaluation_tiers import L2, MAB, TIERS, valid_arm
from product_report import timings
from project_sota import panel_verdicts


NAMES = {"full_context": "Full Context", "best_memory": "BestMemory", "recommended": "BestMemory (recommended)",
         "configured": "BestMemory（自定义装配）", "lexical": "词法检索", "bm25": "BM25", "long_context": "长上下文",
         "skill_nudge": "SkillNudge", "stream_icl": "streamICL", "skill_nudge_stream_icl": "SkillNudge + streamICL",
         "hy-memory": "Hy-Memory", "agentmemory": "原生 agentmemory"}
BASIC_CONTROLS = {"full_context", "long_context", "lexical", "bm25", "no_memory", "zero_shot"}


def arm_names(arms, config):
    """按已冻结的实际装配标明产品臂，保留发布方和基础基线的原有名称。"""
    baseline, candidate = (NAMES.get(name, name) for name in arms)
    selection = config.get("candidate")
    if selection and selection.get("preset_version"):
        candidate = f"BestMemory {selection['preset']}@{selection['preset_version']}"
        if selection["factory"]:
            candidate += "（共享辅助模型）"
    elif selection and selection["preset"] == "advanced":
        candidate = "BestMemory Advanced"
    elif selection and selection["factory"]:
        candidate = {
            "examples.evaluation_candidate:advanced_with_shared_reranker": "BestMemory Advanced（共享辅助模型）",
            "examples.evaluation_candidate:complete_with_shared_reranker": "BestMemory 完整组合（共享辅助模型）",
            "examples.evaluation_candidate:session_evidence": "BestMemory 会话证据装配",
        }.get(selection["factory"], selection["factory"])
    elif (selection and selection["preset"] == "recommended") or config.get("profile") == "recommended":
        candidate = NAMES["recommended"]
    return baseline, candidate


def benchmark(panel):
    """区分题集、执行框架和判分方式，避免把所有任务都标成选择题。"""
    if panel in MAB:
        return f"{panel} · MemoryAgentBench 官方评估器"
    if panel in ("db", "os", "alfworld"):
        return f"{panel} · AgentMemoryBench 交互环境"
    if panel == "persona":
        return "PersonaMem-v2 · 官方 PersonaBenchmarkEvaluator · MCQ 选择题"
    if panel in ("locomo", "longmemeval-s"):
        name = "LoCoMo" if panel == "locomo" else "LongMemEval-S"
        return f"{name} · OmniMemEval"
    if panel in ("travel", "math", "shopping", "search"):
        return f"{panel} · MemoryArena"
    return panel


def gateway(url):
    """仅展示网关主机、端口和公开的版本路径，去掉用户信息、查询串及自定义私有路径。"""
    parts = urlsplit(url)
    host = parts.netloc.rsplit("@", 1)[-1]
    path = parts.path if re.fullmatch(r"(?:/higress)?/v[0-9]+/?", parts.path) else ""
    return f"{parts.scheme}://{host}{path}"


def repeat_command(args, panels):
    """显式列出可复跑参数，绝不回显原始命令行、令牌或带鉴权的 URL。"""
    cmd = ["uv", "run", "--no-project", "scripts/eval.py", "--tier", args.tier,
           "--panels", *panels, "--rotation", args.rotation, "--jobs", str(args.jobs),
           "--root", str(args.root)]
    for flag in ("evidence_only", "fresh_controls", "no_passage_cache", "reuse_candidate_passages",
                 "pair_events", "session_order", "candidate_http", "shopping_compare_receipts",
                 "shopping_batch_episode_memory", "travel_no_agent_thinking", "arena_background",
                 "travel_retry_empty_length",
                 "travel_final_response_step", "travel_validation_probe", "travel_serial_arms", "save_snapshots",
                 "archive_for_native_answers", "all_development_histories"):
        if getattr(args, flag, False):
            cmd.append("--" + flag.replace("_", "-"))
    for option in ("reuse_from", "validation_from", "test_from", "persona_ledger", "evidence_plugin",
                   "candidate_preset", "candidate_factory", "candidate_config", "candidate_freeze",
                   "published_control", "published_archive",
                   "auxiliary_config", "travel_hy_memory_url", "travel_agent_timeout_seconds", "travel_memory_timeout_seconds",
                   "generation_gate", "alfworld_baseline",
                   "factcon_agentmemory_runtime", "history_jobs", "fast_from", "compare_from",
                   "development_prefix", "dialogue_budget", "candidate_json_retry_max_tokens"):
        value = getattr(args, option, None)
        if value is not None:
            cmd += ["--" + option.replace("_", "-"), str(value)]
    return shlex.join(cmd)


def setup(args, run):
    """所有面板共享的实际 SDK 配置来自本轮已冻结的装配记录。"""
    config = run["runtime"]["evaluation"]["config"]
    archive = run["runtime"].get("archive_for_native_answers", False)
    mode = "准备原生对照上下文" if archive else "离线召回" if run["evidence_only"] else "在线配对"
    scope = "原生评估 · 结果需复核" if run["tier"] == "full" else "开发验证 · 不作榜单成绩"
    panels = run["panels"]
    repo = os.environ.get("BEST_MEMORY_LAUNCH_DIR", Path.cwd())
    run_id = args.output.parent.name if args.output.name == "run" else args.output.name
    system = "macOS" if platform.system() == "Darwin" else platform.system()
    batch = run["phase"] if run["tier"] == "full" else run["rotation"]
    lines = [
        f"{mode} · {scope} · {run['tier']} · {batch} · 并行上限 {min(len(panels), args.jobs)}",
        f"运行  {run_id}    版本  {run['commit'][:12]}    任务  {', '.join(panels)}",
        f"主机  {run['runtime']['host']} · {system} {platform.machine()} · Python {platform.python_version()}",
        f"代码  {repo}", f"资源  {args.root}", f"输出  {args.output}",
    ]
    if development_mode := run["runtime"].get("development_mode"):
        lines.append({"snapshot": "冷启动 · 保存首次召回前快照", "fast": "快速开发 · 复用已核验的对照答案",
                      "compare": ("快照开发 · 从独立快照重新召回" if archive
                                  else "快照开发 · 从独立快照重新召回和答题")}[development_mode])
        if development_mode != "snapshot":
            lines.append(f"原始运行  {args.fast_from or args.compare_from}")
    if history_jobs := run["runtime"].get("history_jobs"):
        lines.append(f"调度  每个对话任务最多 {history_jobs} 段独立历史并行 · 同一历史逐题执行")
    if run["evidence_only"]:
        lines.append("模型  本轮只检验召回，不调用答题或裁判模型")
    else:
        lines.append(f"模型  {config['model']}    网关  {gateway(args.base_url)}")
        if archive:
            steps = "恢复 SDK 形成快照和召回" if development_mode == "compare" else "SDK 形成、索引和召回"
            lines.append(f"执行  {steps} · 本轮只归档候选上下文")
        elif development_mode == "fast":
            lines.append("对照  已验证的历史结果 · 耗时仅用于开发")
        elif published := run["runtime"].get("published_control"):
            lines.append(f"对照  {published['profile']} · 使用冻结的公开检索结果重答和判分")
        elif native := run["runtime"].get("factcon_agentmemory"):
            lines.append(f"对照  {native['package']} · 独立进程及存储 · 共用向量服务 · 原生召回无重排")
        else:
            lines.append("对照  " + ("重新运行" if config.get("candidate") or args.fresh_controls or args.tier == "full"
                                   else "指定历史结果" if args.reuse_from else "允许复用已验证答案"))
    if config.get("candidate"):
        selection = config["candidate"]
        if selection.get("preset_version"):
            runtime_label = "TypeScript (Node 24)" if selection.get("runtime") == "ts" else "Python"
            sdk_sha = config.get("preset_sdk_sha256")
            suffix = f" · SDK {sdk_sha}" if sdk_sha else ""
            lines.append(f"记忆预设  {selection['preset']}@{selection['preset_version']} · {runtime_label}{suffix}")
            lines.append("辅助模型  共享向量和重排，以实际收件为准" if selection["factory"] else
                         "辅助模型  本地 E5 向量 · budget.rank · 本地验证")
        if selection.get("storage"):
            lines.append(f"运行时存储  {args.output / 'tasks'} · SQLite 语义库、正文文件和 SQLite 向量索引")
        return [*lines, f"候选  {selection['factory'] or config['profile']}",
                f"宿主向量资产摘要  {config['host_embedding_sha256']}",
                f"预算  最多 {config['limit']} 条 / {config['budget_chars']:,} 字符"]
    sdk = config["sdk"]
    plugins = {b["name"]: b for b in sdk["bindings"]}
    deps = plugins[sdk["recall"]]["dependencies"]
    channels = " + ".join(plugins[k]["plugin_id"] for k in deps["retrievers"])
    pipeline = " → ".join(plugins[deps[k]]["plugin_id"] for k in ("fusion", "ranker", "composer"))
    storage = plugins[sdk["storage"]]["plugin_id"]
    memory = "InMemory" if storage == "memory.store" else storage
    lines += [f"记忆  {config['profile']} · {memory} · {config['embedding']}",
              f"召回  {channels} → {pipeline}",
              f"预算  最多 {config['limit']} 条 / {config['budget_chars']:,} 字符"]
    return lines


def call_chain(panel, runner, experiment, *, selection=None, candidate_http=False):
    """展示调度器选定的候选路径。直接启动 evaluate.py 时没有外层启动脚本。"""
    steps = []
    if os.environ.get("BEST_MEMORY_LAUNCH_DIR"):
        steps.append(("scripts/eval.py", ""))
    steps.append(("benchmarks/evaluate.py", ""))
    entry = {"persona": "evaluate()", "locomo": "profile_memory()", "longmemeval-s": "profile_memory()",
             "search": "memory_backend()"}
    if selection and panel in (*MAB, "locomo", "longmemeval-s"):
        entry[panel] = "run()"
    steps.append((runner, entry.get(panel, "")))
    if selection:
        if panel in ("db", "os", "alfworld"):
            steps.append(("benchmarks/agentmemorybench_adapter.py", "AgentMemoryBenchMemory._start()"))
        elif panel in ("travel", "search", "shopping"):
            steps.append(("benchmarks/memoryarena_backend.py", "ArenaMemory.start()"))
        steps.append(("benchmarks/configured_candidate.py", "open_candidate()"))
        if selection["factory"]:
            # 工厂可能来自宿主安装的模块，报告用 Python 导入路径标识。
            steps.append((None, selection["factory"]))
        if selection.get("preset_version"):
            constructor = f'BestMemory(preset="{selection["preset"]}", embedding=..., model=..., ...)'
            steps.append(("src/best_memory/config/loader.py", constructor))
        elif not selection["factory"]:
            if selection.get("storage"):
                constructor = ("BestMemory.advanced(embedding, model, storage_root=...)" if selection["preset"] == "advanced"
                               else "BestMemory.recommended(embedding, storage_root=...)")
            else:
                constructor = ("BestMemory.advanced(embedding, model)" if selection["preset"]
                               else "BestMemory(config_file=..., registry=...)")
            steps.append(("src/best_memory/config/loader.py", constructor))
        if candidate_http:
            steps.extend([("benchmarks/dialogue_http.py", "DialogueHTTP.open()"),
                          ("src/best_memory_server/app.py", "create_app()")])
        return steps
    if panel in MAB:
        steps.append(("benchmarks/omni_dialogue.py", "profile_memory()"))
    elif panel in ("db", "os", "alfworld"):
        steps.append(("benchmarks/agentmemorybench_adapter.py", "AgentMemoryBenchMemory._start()"))
    elif panel in ("travel", "math", "shopping", "search"):
        if panel == "shopping":
            steps.append(("benchmarks/official_memoryarena_search.py", "memory_backend()"))
        steps.append(("benchmarks/memoryarena_backend.py", "ArenaMemory"))
    steps.append(("benchmarks/product_baseline.py", "product_memory()"))
    constructor = ("BestMemory(experiment_config(...), registry, environ={})" if experiment
                   else "BestMemory.recommended(embedding)")
    steps.append(("src/best_memory/config/loader.py", constructor))
    return steps


def panel_plan(panel, cmd, arms, args, *, report_commit=None):
    """以调度器最终传给原生进程的命令为准，区分候选池和实际抽样数量。"""
    opts = {flag: cmd[i + 1] for i, flag in enumerate(cmd[:-1]) if flag.startswith("--")}
    unit = "组" if panel in ("travel", "search", "shopping") else "题"
    size = "原生分区" if args.tier == "full" else f"{TIERS[args.tier][panel]} {unit}"
    if "--all-development-histories" in cmd:
        size = "开发历史的全部合格题"
    elif "--development-prefix" in opts:
        size = f"{opts['--development-prefix']} 题 · 开发前缀"
    selection = getattr(args, "candidate_selection", None)
    baseline, candidate = arm_names(arms, {"candidate": selection})
    lines = [f"环境  {cmd[0]}"]
    if args.tier in L2 or args.tier in ("check-20", "dev-pool"):
        stage = {"check-20": "候选筛选", "dev-pool": "开发池验证"}.get(args.tier, "日常检查")
        pool = TIERS["dev-pool"].get(panel)
        scope = f" · 常规开发池 {pool} {unit}" if pool else ""
        lines.append(f"抽样  {stage}{scope} · 进度分母为本批计划量")
    if "--archive-for-native-answers" in cmd:
        lines.append(f"候选  {candidate} · 为后续原生配对准备上下文")
    elif not args.evidence_only:
        lines.append(f"对照  {baseline}    候选  {candidate}")
    if panel == "travel" and "--shared-auxiliary" in cmd:
        dev = opts.get("--split", "dev") == "dev"
        parallel = dev and all(k in cmd for k in ("--hy-memory-url", "--local-archive", "--generation-gate"))
        execution = "独立进程并行" if parallel and "--serial-arms" not in cmd else "串行"
        timeout = opts.get("--agent-timeout-seconds", 60 if dev and "--no-agent-thinking" in cmd else 300)
        lines.append(f"两组执行  {execution} · Agent 单次请求超时 {timeout} 秒")
        if "--memory-timeout-seconds" in opts:
            lines.append(f"本机记忆服务  两臂 HTTP 单次请求超时 {opts['--memory-timeout-seconds']} 秒")
        if "--final-response-step" in cmd:
            lines.append("评估范围  Travel 末步专项诊断 · 通用产品成绩另行评估")
    if panel == "persona":
        pool = f" · 共 {opts['--count']} 题" if args.tier == "full" else f" · 从 {opts['--count']} 题分层抽样"
        lines += [f"题库  {opts.get('--persona-split', 'val')}{pool} · 官方判分，无额外裁判模型",
                  f"答题  思考{'开启' if '--answer-thinking' in cmd else '关闭'} · "
                  f"最多 {opts['--answer-max-tokens']} tokens · 并发 {opts['--concurrency']}"]
    elif "--split" in opts:
        lines.append(f"分区  {opts['--split']}")
    for flag, title in (("--persona", "数据"), ("--dataset", "数据"), ("--published-archive", "公开检索归档"), ("--panel", "清单"),
                        ("--embedding-dir", "向量"), ("--embedding", "向量"), ("--ledger", "清单"),
                        ("--panels", "清单"), ("--upstream", "上游"), ("--omni", "上游"),
                        ("--agentbench", "上游"), ("--assets", "资源")):
        if flag in opts:
            lines.append(f"{title}  {opts[flag]}")
    if selection:
        if selection.get("preset_version"):
            lines.append(f"记忆预设  {selection['preset']}@{selection['preset_version']}")
        lines.append(f"候选装配  {selection['factory'] or selection['preset'] or 'SDK TOML'}")
    candidate_http = "--candidate-http" in cmd
    if candidate_http:
        lines.append("候选传输  回环 HTTP")
    steps = call_chain(panel, cmd[2], args.experiment, selection=selection, candidate_http=candidate_http)
    if panel == "shopping" and "--compare-receipts" in cmd:
        lines.append("回执消融  两臂共用 SDK 装配，候选从预算中预留已完成成交的原文")
        steps = [*steps, ("benchmarks/shopping_receipts.py", "ShoppingReceiptMemory.wrap_user_prompt")]
    title = f"{benchmark(panel)} · {size}"
    if report_commit:
        # 临时检出目录会被删除，源码链接固定到本轮提交。
        base = f"https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/{report_commit}"
        links = []
        for n, (path, symbol) in enumerate(steps, 1):
            label = f"[`{path}`]({base}/{path})" if path else "宿主工厂"
            links.append(f"{n}. {label}" + (f" · `{symbol}`" if symbol else ""))
        return ["### 调用链", "", *links, "", "### 运行参数", "", "```text", title, *lines, "```", ""]
    chain = [(path or "宿主工厂") + (f" · {symbol}" if symbol else "") for path, symbol in steps]
    return [title, f"调用链  {chain[0]}", *(f"      → {step}" for step in chain[1:]), *lines]


class Progress:
    """只读日志中的计数前缀，不向终端转发原始记录、用户内容或模型响应。"""

    def __init__(self, output):
        self.output = output
        self.last = {}
        self.start = time.monotonic()
        self.notice = self.start

    def update(self, pending):
        now = time.monotonic()
        active = []
        for panel in pending:
            path = self.output / f"{panel}.log"
            if not path.exists():
                continue
            active.append(panel)
            size = path.stat().st_size
            offset, previous = self.last.get(panel, (0, 0))
            if size <= offset:
                continue
            # 原生入口持续追加日志。只看新写入的尾部，避免反复解析增长中的大回执。
            with path.open("rb") as stream:
                stream.seek(max(offset, size - 16384))
                chunk = stream.read(size - stream.tell())
            end = chunk.rfind(b"\n") + 1
            self.last[panel] = (size - len(chunk) + end, previous)
            counts = re.findall(rb"(?m)^([0-9]{1,9}) / ([0-9]{1,9}) ", chunk[:end])
            if counts:
                count, total = map(int, counts[-1])
                if previous < count <= total and (total <= 20 or count == total or
                                                  count * 20 // total > previous * 20 // total):
                    self.last[panel] = (self.last[panel][0], count)
                    message = f"  [{panel}] {count}/{total} · {count / total:.0%} · 已用 {now - self.start:.0f} 秒"
                    # 小样本的逐题结果来自原生进程原子发布的快照，日志只提供计数。
                    checkpoint = path.with_suffix(".json")
                    if panel == "persona" and total <= 20 and checkpoint.is_file():
                        rows = json.loads(checkpoint.read_bytes())["rows"]
                        for i, row in enumerate(rows[previous:count], previous + 1):
                            left, right = row["arms"]["full_context"], row["arms"]["best_memory"]
                            message += (f"\n    第 {i} 题 · {row['category']} · "
                                        f"Full Context {grade(left)} · BestMemory {grade(right)}")
                    print(message, flush=True)
                    self.notice = now
        if pending and now - self.notice >= 20:
            queued = [p for p in pending if p not in active]
            state = [f"{p} 运行中" for p in active] + [f"{p} 等待或准备中" for p in queued]
            print(f"  运行 {now - self.start:.0f} 秒 · " + " · ".join(state), flush=True)
            self.notice = now


def result_lines(panel, stats, arms, document):
    """分母、调用数和分数只用已结算的统计。逐项胜负只覆盖双方共同有效的样本。"""
    if shopping := stats.get("shopping_metrics"):
        protocol = document["protocol"]
        baseline, candidate = arm_names(arms, protocol["evaluation"]["config"])
        if protocol.get("receipt_comparison"):
            baseline, candidate = candidate, candidate + " + 成交回执"
            control = "同一 SDK 装配的成交回执消融 · 最强对照待验证"
        else:
            control = "本轮对照为官方长上下文基础线 · 最强对照待验证"
        lines = [f"共同有效 {shopping['valid_groups']}/{stats['attempted']} 组 · 无效 {stats['failed']} 组 · "
                 f"有效步骤 {shopping['valid_steps']}", control]
        if stats.get("native_audit_pending"):
            lines.append(f"开场后的有效配对步骤 {shopping['steps_after_opening']} · 等待独立原生复核")
        if stats["valid"]:
            left, right = (shopping["arms"][name] for name in arms)
            for metric in ("ps", "sr"):
                lines.append(f"{metric.upper()}  {baseline} {left[metric]:.2%} · {candidate} {right[metric]:.2%} · "
                             f"候选相对对照 {(right[metric]-left[metric])*100:+.2f} 个百分点")
        candidate_rows = [row["arms"][arms[1]] for row in document["rows"]]
        if "candidate" in protocol["evaluation"]["config"]:
            lines.append(f"候选宿主模型调用  形成 {sum(r['formation_calls'] for r in candidate_rows)} 次 · "
                         f"召回 {sum(r['recall_calls'] for r in candidate_rows)} 次")
        if protocol.get("generation_gate"):
            for role, title in (("agent", "购物 Agent"), ("judge", "属性裁判"), ("memory", "记忆模型")):
                receipts = []
                for name in arms:
                    records = [row["arms"][name]["generation_counts"][role] for row in document["rows"]]
                    receipts.append(f"{sum(r['verified'] for r in records)}/{sum(r['requests'] for r in records)}")
                lines.append(f"{title} 模型收件  {baseline} {receipts[0]} · {candidate} {receipts[1]}")
        return lines
    if stats.get("native_answer_archive"):
        return [f"已复核 {stats['prepared']}/{stats['attempted']} 份原生候选上下文 · 未准备 {stats['failed']} 份",
                "答题和判分调用 0 次 · 准确率由下一步原生配对结算"]
    if stats.get("native_audit_pending"):
        if "candidate_assembly" in stats:
            return [f"有效配对 {stats['valid']}/{stats['attempted']} · 无效 {stats['failed']} · 等待原生复核",
                    *assembly_lines(panel, stats, arms, document, answer_usage=True)]
        return [f"已取得 {stats['valid']} 个有效配对，等待原生判分复核和独立性检查。"]
    if "arms" not in stats:
        lines = [f"已验证 {stats['attempted']} 项召回 · 答题和判分调用 0 次"]
        if "annotated" in stats:
            total = stats["annotated"]
            if total:
                lines.append(f"有标注 {total} 项 · 命中至少一个来源 {stats['any']}/{total}（{stats['any']/total:.1%}） · "
                             f"覆盖全部来源 {stats['all']}/{total}（{stats['all']/total:.1%}）")
            else:
                lines.append("没有可定位的来源标注，无法计算覆盖率。")
        return lines

    a, b = arms
    baseline, candidate = (stats["arms"][name] for name in arms)
    protocol = document["protocol"]
    base_label, candidate_label = arm_names(arms, protocol["evaluation"]["config"])
    total = stats["valid"]
    lines = [f"有效配对 {total}/{stats['attempted']} · 无效 {stats['failed']}"]
    if protocol.get("published_replay"):
        provenance = "发布上下文同环境重答"
    elif a in BASIC_CONTROLS:
        provenance = "本轮基础基线"
    else:
        provenance = "本轮原生对照"
    lines.append(f"本轮对照  {base_label} · {provenance} · 全部竞品中的最强对照待验证")
    if total:
        pairs = [(row["arms"][a], row["arms"][b]) for row in document["rows"]
                 if all(valid_arm(row["arms"][name]) for name in arms)]
        field = "score" if "score" in pairs[0][0] else "correct"
        default_metric = {"search": "最终成功率 SR", "travel": "任务通过率", "alfworld": "原生任务成功率 ASR"}.get(panel, "准确率")
        metric = protocol.get("primary_metric", default_metric)
        left, right = baseline["score"], candidate["score"]
        delta = right - left
        if field == "correct":
            lines.append(f"{metric}  {base_label} {left:.1%}（{round(left * total)}/{total}） · "
                         f"{candidate_label} {right:.1%}（{round(right * total)}/{total}） · "
                         f"候选相对对照 {delta * 100:+.1f} 个百分点")
        else:
            lines.append(f"{metric}  {base_label} {left:.4f} · {candidate_label} {right:.4f} · "
                         f"候选相对对照 {delta:+.4f}")
        wins = sum(y[field] > x[field] for x, y in pairs)
        losses = sum(y[field] < x[field] for x, y in pairs)
        lines.append(f"候选胜 {wins} · 平 {total - wins - losses} · 负 {losses}")
        if panel == "persona":
            diff = wins - losses
            difference = f"比对照组{'多' if diff > 0 else '少'}答对 {abs(diff)} 题" if diff else "与对照组答对的题数相同"
            lines.append(f"这 {total} 道有效题中，BestMemory {difference}。")
    else:
        lines.append("没有共同有效的配对，无法比较成绩。")
    if completion := stats.get("answer_completion"):
        results = []
        for name, label in ((a, base_label), (b, candidate_label)):
            record = completion["arms"][name]
            if not record["observed"]:
                results.append(f"{label} 未记录结束原因")
                continue
            length = record["finish_reasons"].get("length", 0)
            incorrect = (f"（其中 {record['length_incorrect']} 题答错）"
                         if "length_incorrect" in record else "")
            results.append(f"{label} {length}/{record['observed']}{incorrect}")
        lines.append(f"答题触及输出上限（{completion['max_tokens']} Token） · " + " · ".join(results))
    if baseline["answer_judge_calls"] is not None:
        lines.append(f"本轮答题及判分调用  对照 {baseline['answer_judge_calls']} 次 · "
                     f"候选 {candidate['answer_judge_calls']} 次")
    if panel == "search" and total:
        metrics = stats["native_metrics"]
        lines.append(f"原生进度分 PS  {metrics[a]['ps']:.2%} / {metrics[b]['ps']:.2%} · "
                     f"完整组内步骤 {stats['paired_steps']} 对")
    if panel == "travel" and total:
        metrics = stats["native_metrics"]
        group_count = len({row["case"] for row in document["rows"]
                           if all(valid_arm(row["arms"][name]) for name in arms)})
        final_response = protocol.get("agent_final_response")
        if final_response:
            lines.append(f"Travel 专项诊断  两臂第 {final_response['step']} 步仅作答 · 通用产品成绩另行评估")
        label = "原生评分器（收尾介入）" if final_response else "原生"
        for key in ("sps", "ps", "sr"):
            x, y = (metrics[name][key] for name in arms)
            lines.append(f"{label} {key.upper()}  {base_label} {x:.2f}% · {candidate_label} {y:.2f}% · "
                         f"候选相对对照 {y-x:+.2f} 个百分点 · 共同有效 {group_count} 组 / {total} 人")
    if external := stats.get("external_comparison"):
        roles = "、".join(external["auxiliary_roles"]) or "无"
        lines.append(f"{base_label} 生成收件 {external['verified_generation']}/{external['generation_requests']} 次"
                     f" · 辅助收件 {roles} · 召回分路异常 {len(external['recall_errors'])} 次")
    if auxiliary := stats.get("auxiliary_receipts"):
        lines.append(f"实际辅助收件  向量 {auxiliary['embedding']['requests']} 次 · 重排 {auxiliary['rerank']['requests']} 次")
    if native_memory := stats.get("baseline_memory_generation"):
        lines.append(f"{base_label} 记忆模型收件 {native_memory['verified']}/{native_memory['requests']} 次")
    if panel == "alfworld" and "execution_receipts" in stats:
        lines.append(f"{candidate_label} 局后形成收到 {stats['execution_receipts']} 条已确认操作回执")
    if native_auxiliary := stats.get("baseline_auxiliary_receipts"):
        if a == "agentmemory":
            lines.append(f"{base_label} 形成向量 {native_auxiliary['formation_requests']:,} 次 · "
                         f"召回向量 {native_auxiliary['recall_requests']:,} 次 · "
                         f"已核对 {native_auxiliary['audited_questions']} 题 · 原生形成未调用生成模型")
            if retries := native_auxiliary.get("transport_retries"):
                lines.append(f"{base_label} 向量收件中有 {retries} 次同载荷传输重试，按原请求计数")
            if "reused_recall_requests" in native_auxiliary:
                lines.append(f"{base_label} 历史收件  形成向量 {native_auxiliary['reused_formation_requests']:,} 次 · "
                             f"召回向量 {native_auxiliary['reused_recall_requests']:,} 次")
        else:
            injected = (f"{native_auxiliary['injected_episodes']} 题" if panel in ("db", "os")
                        else f"{native_auxiliary['injected_games']} 局")
            lines.append(f"{base_label} 形成向量 {native_auxiliary['formation_requests']} 次 · "
                         f"入库 {native_auxiliary['indexed']} 条 · 召回向量 {native_auxiliary['online_requests']} 次 · "
                         f"召回示例 {native_auxiliary['retrieved']} 条 · 实际注入 {injected}")
    if panel == "travel" and (generation := stats.get("native_generation")):
        for name, label in ((a, base_label), (b, candidate_label)):
            calls = generation[name]
            lines.append(f"{label} 动作收件 {calls['verified']}/{calls['requests']} 次"
                         f" · 空回包同请求重试 {calls.get('empty_stop_retries', 0)} 次")
    if panel == "alfworld" and (generation := stats.get("native_generation")):
        for name, label in ((a, base_label), (b, candidate_label)):
            calls = generation[name]
            phases = (("准入等待", "queue_ms"), ("HTTP", "http_ms"), ("整局", "interaction_ms"))
            latency = [f"{phase} " + "/".join(f"{calls[key][p]:.0f}" for p in ("p50", "p95", "p99"))
                       for phase, key in phases]
            lines.append(f"{label} 动作收件 {calls['verified']}/{calls['requests']} 次 · "
                         "P50/P95/P99（毫秒） " + " · ".join(latency))
    if panel in ("db", "os") and (generation := stats.get("native_generation")):
        labels = {a: f"{base_label}答题", b: f"{candidate_label}答题", "formation": "候选形成", "recall": "候选召回"}
        lines.append("生成模型收件  " + " · ".join(
            f"{labels[name]} {calls['verified']}/{calls['requests']} 次" for name, calls in generation.items()
        ))
    if review := stats.get("dialogue_review"):
        calls = review["auxiliary_requests"]
        lines.extend([
            f"原生复核  上下文 {review['verified_contexts']} 份 · 判分 {review['verified_grades']} 次",
            f"实际收件  向量 {calls.get('embedding', 0)} 次 · 重排 {calls.get('rerank', 0)} 次 · "
            f"辅助传输终止 {review['auxiliary_transport_failures']} 次",
            f"生成模型收件  形成 {review['verified_formation_generation']}/{review['formation_generation_requests']} 次 · "
            f"在线 {review['verified_online_generation']}/{review['online_generation_requests']} 次",
        ])
    if "candidate_assembly" in stats:
        lines.extend(assembly_lines(panel, stats, arms, document, answer_usage=baseline["answer_judge_calls"] is not None))
    if stats["reused"]:
        lines.append(f"复用对照 {stats['reused']} 项，耗时不代表两组从头运行。")
    return lines


def assembly_lines(panel, stats, arms, document, *, answer_usage):
    """从已核验的候选装配和实际尝试展示宿主调用和插件运行情况。"""
    assembly = stats["candidate_assembly"]
    rows = document["rows"]
    attempts = [attempt for row in rows for attempt in (*row.get("previous_attempts", ()), row["arms"])]
    if stats.get("native_audit_pending"):
        formation = sum(attempt[arms[1]]["formation_calls"] for attempt in attempts)
        recall = sum(attempt[arms[1]]["recall_calls"] for attempt in attempts)
    else:
        formation = sum(row["formation_calls"] for row in rows)
        recall = sum(row["recall_calls"] for row in rows)
    background = assembly.get("host_lifecycle", {}).get("write_wait") == "accepted"
    formation_label = "同步形成" if background else "形成"
    lines = [f"候选宿主模型调用  {formation_label} {formation} 次 · 召回 {recall} 次"]
    if background:
        # 每组独立计数，逐轮快照是累计值，只取该组末轮。
        latest = {row["case"]: row["delivery"]["background_before_recall"] for row in rows}
        attempts_count = sum(x["model_attempts"] for x in latest.values())
        received = sum(x["model_received"] for x in latest.values())
        lines.append(f"候选后台形成收件  {received}/{attempts_count} 次（各组最后一次召回前）")
    if answer_usage:
        answers = [sum(attempt[name].get("answer_calls", 0) for attempt in attempts) for name in arms]
        judges = [sum(attempt[name].get("judge_calls", 0) for attempt in attempts) for name in arms]
        lines.append(f"对照 / 候选调用  答题 {answers[0]} / {answers[1]} 次 · 裁判 {judges[0]} / {judges[1]} 次")
    lines += [
        f"存储  {assembly['storage']} · 召回 {assembly['recall']}",
        "同步处理器  " + (("、".join(assembly["eager_processors"]) if not background else "") or "无"),
        "定时处理器  " + ("、".join(assembly["scheduled_processors"]) or "无"),
        "插件  " + "、".join(f"{b['name']}={b['plugin_id']}" for b in assembly["bindings"]),
        f"有效装配摘要  {stats['candidate_assembly_sha256']}",
    ]
    contract = document["protocol"]["evaluation"]
    if freeze := contract.get("candidate_freeze_sha256"):
        lines.append(f"统一装配清单摘要  {freeze}")
    if any(binding["plugin_id"] == "adaptive.routing" for binding in assembly["bindings"]):
        measured, counts = routing_counts(rows, arms[1])
        if measured:
            lines.append(f"请求路由  已记录 {measured}/{len(rows)} 项 · "
                         f"省略延迟通道 {counts['retrievers_skipped']}/{measured} · "
                         f"恢复延迟通道 {counts['retrievers_resumed']}/{measured} · "
                         f"省略模型重排 {counts['model_ranker_unneeded']}/{measured}")
        else:
            lines.append("请求路由  本轮回执没有完整召回追踪")
    if panel in (*MAB, "db", "os", "alfworld") and any("processor_runs" in row for row in rows):
        completed = Counter(run["name"] for row in rows for run in row.get("processor_runs", []))
        produced, delivered = Counter(), Counter()
        for row in rows:
            for run in row.get("processor_runs", []):
                produced[run["name"]] += run["records"]
            arm = row["arms"][arms[1]]
            delivered.update(arm.get("delivered_layers", {}))
            for request in arm.get("recall_deliveries", []):
                delivered.update(request["layers"])
        lines.append("实际完成 / 形成记录  " + ("、".join(
            f"{name} {count} 次 / {produced[name]} 条" for name, count in sorted(completed.items())
        ) or "无"))
        lines.append("实际交付证据  " + ("、".join(f"{layer} {count} 条" for layer, count in sorted(delivered.items())) or "无"))
    return lines


def routing_counts(rows, candidate):
    """按本次答题使用的完整召回计数，重跑前和未记追踪的请求不参与。"""
    measured = 0
    counts = Counter()
    for row in rows:
        arm = row["arms"][candidate]
        if arm.get("recall_ms") is None or arm.get("error_stage") == "recall":
            continue
        stages = arm.get("recall_stages")
        if not stages:
            continue
        measured += 1
        counts.update({name for name, count in stages if count > 0})
    return measured, counts


def grade(arm):
    """连续分数保持原尺度，未完成的一侧单独标记，不能当成答错。"""
    if not valid_arm(arm):
        return "无效"
    if "score" in arm:
        return f"{arm['score']:.4f}"
    return "正确" if arm["correct"] else "错误"


def persona_details(doc, arms):
    """只在报告中给出定位题目的编号和来源引用，保留原文与回答的访问边界。"""
    a, b = arms
    table = [f"| 序号 | 题型 | {NAMES[a]} | {NAMES[b]} | 对照来源 | 召回 | 证据数 | 来源示例 |",
             "| ---: | --- | --- | --- | --- | ---: | ---: | --- |"]
    groups = {}
    changed = Counter()
    for i, row in enumerate(doc["rows"], 1):
        category = row["category"]
        left, right = row["arms"][a], row["arms"][b]
        if valid_arm(left) and valid_arm(right):
            totals = groups.setdefault(category, [0, 0, 0])
            totals[0] += 1
            totals[1] += left["correct"]
            totals[2] += right["correct"]
            if left["correct"] != right["correct"]:
                changed[category] += 1
        refs = "、".join(row["source_refs"][:3]) or "—"
        origin = "本轮" if a in row["requested_arms"] else "复用"
        table.append(f"| {i} | {category} | {grade(left)} | {grade(right)} | {origin} | "
                     f"{row['recall_seconds'] * 1000:.1f} ms | {row['evidence_count']} | {refs} |")
    summary = ["| 题型 | 有效配对 | 对照答对 | 候选答对 |", "| --- | ---: | ---: | ---: |"]
    summary.extend(f"| {category} | {n} | {x} | {y} |" for category, (n, x, y) in groups.items())
    seconds = sum(row["arms"][name].get("seconds", 0) for row in doc["rows"] for name in row["requested_arms"])
    highlights = [f"本轮模型答题累计 {seconds:.3f} 秒"]
    if changed:
        highlights.append("双方正误不同的题型  " + "、".join(f"{k}（{n} 题）" for k, n in changed.most_common(5)))
    return highlights, ["### 按题型汇总", "", *summary, "", "### 逐题明细", "",
                        "序号对应 persona.json 的 rows 顺序。每题最多显示三个来源，完整引用见 source_refs。", "", *table]


def artifacts(directory, panels):
    """只列出实际存在的文件，失败时也能找到留下的日志。"""
    items = [("summary.json", "汇总与运行配置"), ("paired.json", "两次运行的配对比较"),
             ("latency.json", "按阶段统计的耗时分位数")]
    for panel in panels:
        items.extend((panel + suffix, title) for suffix, title in (
            (".log", "运行日志"), (".json", "原始回执"),
            (".verified.json", "已校验的对照记录"), (".native-review.json", "原生上下文和收件复核"),
            (".passages.json", "向量缓存统计")))
    files = [(name, title) for name, title in items if (directory / name).is_file()]
    if (directory / "snapshots").is_dir():
        files.append(("snapshots/", "按面板与历史保存的首次召回前快照"))
    return files


LATENCY_LABELS = {
    "preparation": "历史准备（形成与索引）",
    "post_task_update": "交互结束后的记忆形成与索引",
    "recall": "在线召回（含排序与组装）",
    "recall.ranking": "候选排序（含已启用的重排）",
    "recall.vector.probe": "向量索引可用性检查",
    "recall.vector.embedding": "查询向量编码",
    "recall.vector.search": "向量索引检索（含授权过滤）",
    "answer_completion": "从召回开始到答复完成",
    "interaction_completion": "原生交互完成（含工具与环境）",
    "environment_reset": "Shopping 环境重置",
    "environment_action": "Shopping 单次工具执行",
    "first_token": "首 Token",
}


def phase_latency(panel, document, candidate):
    """只合并计时边界相同的原生记录，缺失阶段保留未知。"""
    samples = {name: [] for name in LATENCY_LABELS}
    per_history = {}
    if panel == "travel":
        samples["recall"].extend(document.get("recall_ms", ()))
    for row in document["rows"]:
        arm = row["arms"][candidate]
        if panel == "persona":
            per_history.setdefault(row["case"], row["formation_seconds"] * 1000)
            if "seconds" in arm:
                recall = row["recall_seconds"] * 1000
                samples["recall"].append(recall)
                if valid_arm(arm):
                    samples["answer_completion"].append(recall + arm["seconds"] * 1000)
        elif panel != "travel":
            recall = arm.get("recall_ms")
            if isinstance(recall, list):
                samples["recall"].extend(recall)
            elif recall is not None:
                samples["recall"].append(recall)
                if "answer_ms" in arm:
                    samples["answer_completion"].append(recall + arm["answer_ms"])
        for key, stage in (("preparation_ms", "preparation"), ("update_ms", "post_task_update")):
            if key in row:
                samples[stage].append(row[key])
        if panel in {"db", "os", "alfworld"} and "seconds" in arm and valid_arm(arm):
            samples["interaction_completion"].append(arm["seconds"] * 1000)
        if panel == "shopping" and arm["valid"]:
            for episode in arm["episodes"]:
                if "interaction_ms" in episode:
                    samples["interaction_completion"].append(episode["interaction_ms"])
                environment = episode.get("environment_ms", {})
                samples["environment_reset"].extend(environment.get("reset", ()))
                samples["environment_action"].extend(environment.get("action", ()))
        if "first_token_ms" in arm:
            samples["first_token"].append(arm["first_token_ms"])
        for stage, elapsed in row.get("recall_timing_ms", arm.get("recall_timing_ms", {})).items():
            # 同一通道或阶段的重复轮次合并为一次请求。并行通道不跨阶段相加。
            samples.setdefault(f"recall.{stage}", []).append(sum(elapsed))
    samples["preparation"].extend(per_history.values())
    return {name: timings(values) for name, values in samples.items()}


def render_panel(directory, panel, run, arms, latency_by_panel):
    """失败、纯召回、线上配对和等待审计的正式轮各自展示其能支持的结论。"""
    stats = run["results"].get(panel)
    lines, details = [], []
    if panel in run["failures"]:
        help_text = f"请检查 {panel}.log" if (directory / f"{panel}.log").is_file() else "尚未启动原生进程，请核对数据和清单"
        lines.append(f"执行失败 · {run['failures'][panel]} · {help_text}")
    if not stats:
        return lines, details
    doc = None
    if "arms" in stats or "candidate_assembly" in stats or stats.get("native_answer_archive"):
        raw = (directory / f"{panel}.json").read_bytes()
        if sha256(raw).hexdigest() != stats["receipt_sha256"]:
            raise ValueError("Receipt changed after verification")
        doc = json.loads(raw)
    lines.extend(result_lines(panel, stats, arms, doc))
    if (run.get("tier") in (*L2, "check-20", "dev-pool") and stats.get("arms")
            and not stats.get("native_answer_archive") and not stats.get("native_audit_pending")):
        target = TIERS["full"]["minimum_valid"]
        gap = max(0, target - stats["valid"])
        size = f"距 {target} 对还差 {gap} 对" if gap else f"已满足 {target} 对的数量要求"
        lines.append(f"发布前样本量  本项本批共同有效 {stats['valid']} 对，{size}。跨框架覆盖与主对照另行核验。")
    if doc and panel not in run["failures"] and not stats.get("native_answer_archive"):
        lines.extend(panel_verdicts(directory, panel, stats, arms, doc["protocol"], run["runtime"]))
    if "passages" in stats:
        cache = stats["passages"]
        lines.append(f"向量片段  复用 {cache['reused']:,} · 新编码 {cache['encoded']:,}")
    if "arms" in stats:
        protocol = doc["protocol"]
        if panel == "persona":
            extra, details = persona_details(doc, arms)
            lines.extend(extra)
        else:
            a, b = arms
            base_label, candidate_label = arm_names(arms, protocol["evaluation"]["config"])
            details = ["### 逐项结果", "", f"序号对应 {panel}.json 的 rows 顺序。", "",
                       f"| 序号 | {base_label} | {candidate_label} |", "| ---: | --- | --- |"]
            for i, row in enumerate(doc["rows"], 1):
                left, right = row["arms"][a], row["arms"][b]
                details.append(f"| {i} | {grade(left)} | {grade(right)} |")
    if "arms" in stats or stats.get("native_answer_archive"):
        protocol = doc["protocol"]
        latency_by_panel[panel] = phase_latency(panel, doc, arms[1])
        for name, latency in latency_by_panel[panel].items():
            if latency:
                label = LATENCY_LABELS.get(name, "召回阶段 " + name.removeprefix("recall."))
                lines.append(f"{label}  N={latency['n']} · P50 {latency['p50']:.2f} ms · "
                             f"P95 {latency['p95']:.2f} ms · P99 {latency['p99']:.2f} ms")
        if latency_by_panel[panel]["first_token"] is None:
            lines.append("首 Token  本轮原生协议未记录")
        if "upstream_commit" in protocol:
            lines.append(f"上游版本  {protocol['upstream_commit'][:12]}")
        if "temperature" in protocol:
            lines.append(f"答题温度  {protocol['temperature']}")
        if "judge_max_tokens" in protocol:
            lines.append(f"裁判模型  {protocol['model']} · 最多 {protocol['judge_max_tokens']} tokens")
    return lines, details


DEFAULT_REPOSITORY = "https://github.com/bestlyg/best"
DEFAULT_PACKAGE = "packages/memory"
REFERENCE = "benchmarks/sota-reference.md"


def reference_url(commit, *, package=Path(__file__).resolve().parents[1]):
    """按检出推断竞品池文件页地址，读不到远端时回退到主仓默认位置。"""
    fallback = f"{DEFAULT_REPOSITORY}/blob/{commit}/{DEFAULT_PACKAGE}/{REFERENCE}"
    try:
        root = Path(subprocess.check_output(
            ["git", "-C", str(package), "rev-parse", "--show-toplevel"], text=True, stderr=subprocess.DEVNULL,
        ).strip())
        remote = subprocess.check_output(
            ["git", "-C", str(root), "remote", "get-url", "origin"], text=True, stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return fallback
    if remote.startswith("git@") and ":" in remote:
        remote = "https://" + remote[4:].replace(":", "/", 1)
    try:
        origin = urlsplit(remote)
    except ValueError:
        return fallback
    if origin.scheme not in ("https", "http") or not origin.hostname:
        return fallback
    # Reports may be shared; never copy credentials, query parameters or fragments from Git configuration.
    web = f"{origin.scheme}://{origin.netloc.rsplit('@', 1)[-1]}{origin.path.rstrip('/').removesuffix('.git')}"
    relative = package.relative_to(root) if package.is_relative_to(root) else Path(DEFAULT_PACKAGE)
    route = "-/blob" if origin.hostname in {"gitlab.com", "gitlab.dipeak.com"} else "blob"
    return f"{web}/{route}/{commit}/{(relative / REFERENCE).as_posix()}"


def publish(args, run, plans, info, *, comparison_error=None):
    """按请求顺序输出结果。展示层错误不重写 summary.json 或改变原生任务的结算。"""
    directory = args.output
    failures = run["failures"]
    incomplete = any(r.get("failed") for r in run["results"].values())
    status = "存在失败" if failures or comparison_error else "部分样本无效" if incomplete else "运行完成"
    headline = f"{status} · {len(plans) - len(failures)}/{len(plans)} 个任务成功 · 总耗时 {run['elapsed_seconds']:.3f} 秒"
    print(f"\n── {headline} ──", flush=True)
    started = datetime.fromisoformat(run["started_at"]).astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    sections = ["# BestMemory 评估报告", "", f"**{headline}**", "", f"开始时间 {started}", ""]
    sections += [f"[各任务竞品池与公开参照]({reference_url(run['commit'])})", ""]
    if comparison_error:
        message = f"两次运行比较失败 · {comparison_error}"
        print(message, flush=True)
        sections += [message, ""]
    if run["tier"] != "full":
        sections += ["本轮用于开发验证。各任务按自己的指标结算，不合并为总分。", ""]
    if published := run["runtime"].get("published_control"):
        sections += [f"对照使用 [{published['profile']} 原始发布归档]({published['release']})。"
                     f"归档 SHA-256 为 `{published['sha256']}`。本轮测量同环境重答，"
                     "竞品写入和实时检索未在本轮执行。", ""]
    latency_by_panel = {}
    for panel, (cmd, _, arms) in plans.items():
        lines, details = render_panel(directory, panel, run, arms, latency_by_panel)
        stats = run["results"].get(panel)
        elapsed = f" · {stats['elapsed_seconds']:.3f} 秒" if stats else ""
        title = f"{benchmark(panel)}{elapsed}"
        print(title + "\n  " + "\n  ".join(lines), flush=True)
        sections += [f"## {title}", "", *(f"- {line}" for line in lines), "", *details, ""]
        if (directory / f"{panel}.log").exists():
            sections += panel_plan(panel, cmd, arms, args, report_commit=run["commit"])
    if latency_by_panel:
        from local_evaluation import write_json

        write_json(directory / "latency.json", {"unit": "ms", "panels": latency_by_panel})
    files = artifacts(directory, plans)
    if getattr(args, "local_archive", False):
        sections += ["## 本轮运行时存储", "", "[脱敏配置](configuration.json) · [运行状态](status.json)", ""]
        for history in sorted((directory / "tasks").glob("*/history-*")):
            relative = history.relative_to(directory)
            label = f"{history.parent.name} · {history.name}"
            sections.append(f"- [{label}]({relative}/README.md) · [语义库]({relative}/memory.sqlite3) · "
                            f"[向量索引]({relative}/vectors.sqlite3)")
            if (history / "trajectory.json").is_file():
                sections[-1] += f" · [原生轨迹与判分]({relative}/trajectory.json)"
            for question in sorted((history / "questions").glob("*.json")):
                index = json.loads(question.read_bytes())["index"]
                sections.append(f"  - [问题 {index}]({question.relative_to(directory)})")
        sections.append("")
    sections += ["## 运行环境与记忆配置", "", "```text", *info, "```", "",
                 "## 文件索引", "", *(f"- [{name}](./{name})　{label}" for name, label in files), "",
                 "## 复跑", "",
                 "在相同主机和代码版本的仓库根目录执行。输出会写入新目录，缓存命中和模型回答可能不同。", ""]
    if not run["evidence_only"]:
        sections += ["请先设置 `MODEL_ENDPOINT` 和 `BEST_MEMORY_API_KEY`，或按终端提示输入。", ""]
    sections += ["```bash", repeat_command(args, run["panels"]), "```", ""]
    report = directory / "report.md"
    report.write_text("\n".join(sections), encoding="utf-8")
    print(f"\n中文报告  {report}\n产物目录  {directory}", flush=True)
    for name, title in files:
        print(f"  {name:<26} {title}", flush=True)
