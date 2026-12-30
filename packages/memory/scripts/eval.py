"""BestMemory 评估入口，Mac 和已有评估环境共用。只运行当前 HEAD 的已提交代码。

python3 scripts/eval.py --source USER@HOST --prepare-only
python3 scripts/eval.py
python3 scripts/eval.py --source USER@HOST --evidence-only --panels locomo
python3 scripts/eval.py --remote USER@HOST --tier l3 --jobs 3
python3 scripts/eval.py --remote USER@HOST --detach --tier standard
python3 scripts/eval.py --remote USER@HOST --panels persona --candidate-preset qwen38-27b
python3 scripts/eval.py --stage candidate --panels persona

首次本地运行需要 uv，可通过 BEST_MEMORY_EVAL_SSH 指定资产服务器。
默认用 qwen38-27b 跑 PersonaMem-v2 5 题，按历史保存运行时库。指定 --tier 后沿用原生档位，支持 --panels、--jobs、
--rotation 等 evaluate.py 参数。网关地址可由 --base-url 或 MODEL_ENDPOINT 提供。
本地资源默认保存在 ~/best-memory-eval，最近一次本地报告见 results/latest/report.md。
--remote 通过 SSH 发送本机已提交 HEAD 的 Git bundle，在远端验证提交后运行。
--detach 在远端保留独立会话、启动日志和退出状态，SSH 只负责提交。
在线密钥依次使用 --api-key、BEST_MEMORY_API_KEY、终端交互输入。
命令行参数可能会保留在终端历史里，自动化运行建议使用环境变量。
"""

import argparse
from datetime import datetime
from getpass import getpass
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DIALOGUE = {"locomo", "longmemeval-s"}
MAB_PANELS = {"eventqa-full", "redial", "infbench", "factcon-sh32k", "factcon-sh262k", "factcon-mh262k"}
BASE = ("openai==1.109.1 httpx[socks]<0.29 numpy onnxruntime==1.20.1 tokenizers==0.22.2 "
        "tqdm pyyaml requests python-dotenv tiktoken")
PERSONA = BASE + " timeout-decorator==0.5.0 json-repair"
OMNI = BASE + " pandas rich nltk rouge-score bert-score scipy transformers==4.57.6 huggingface-hub==0.36.0"


def host(value):
    if not re.fullmatch(r"(?:[\w.][\w.-]*@)?[\w][\w.-]*", value):
        raise argparse.ArgumentTypeError("Expected an SSH host or user@host")
    return value


def run(*argv, **kwargs):
    subprocess.run(argv, check=True, **kwargs)


def checkout_root(checkout):
    """主仓检出时评估代码在 packages/memory；独立仓检出时就是根目录。"""
    package = Path(checkout) / "packages" / "memory"
    return package if package.is_dir() else Path(checkout)


def git_repository_root():
    """返回包含当前包的 Git 仓库根目录，支持主仓子目录和独立仓库。"""
    return Path(subprocess.check_output(
        ["git", "-C", REPO, "rev-parse", "--show-toplevel"], text=True,
    ).strip())


def environment(directory, packages):
    """只为本脚本创建的环境安装依赖，预置环境沿用服务器自己的版本和依赖目录。"""
    python = directory / "bin/python"
    marker = directory / ".best-memory-bootstrap"
    if not python.is_file():
        if directory.exists():
            raise SystemExit(f"Incomplete environment: {directory}. Choose another --root.")
        run("uv", "venv", "--python", "3.12", directory)
        marker.touch()
    if marker.exists() and marker.read_text() != packages:
        run("uv", "pip", "install", "--quiet", "--python", python, *packages.split())
        marker.write_text(packages)
    return python


def asset(root, relative, source, *, local=None, revision=None, upstream=None):
    """优先复用已经准备好的数据。缺失时在同盘临时目录下载，完成后一次发布。"""
    dest = root / relative
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        print(f"Preparing {relative}", flush=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
            staged = Path(temp) / dest.name
            remote = f"{source}:best-memory-eval/{relative}"
            if local and local.exists():
                # 从旧工作区导入一次，删除该工作区后其他项目仍能独立使用资源。
                if local.is_dir():
                    shutil.copytree(local, staged)
                else:
                    shutil.copy2(local, staged)
            elif revision and (upstream or source):
                # 服务器的部分克隆可能缺少历史对象，只取指定提交。
                run("git", "init", "-q", staged)
                run("git", "-C", staged, "fetch", "-q", "--depth=1", upstream or remote, revision)
                run("git", "-C", staged, "checkout", "-q", "--detach", revision)
            elif source:
                run("scp", "-qr", remote, staged)
            else:
                raise SystemExit(f"Missing {relative}. Provide --source USER@HOST or BEST_MEMORY_EVAL_SSH.")
            staged.rename(dest)
    if revision:
        actual = subprocess.check_output(["git", "-C", dest, "rev-parse", "HEAD"], text=True).strip()
        if actual != revision:
            raise SystemExit(f"Unexpected revision in {dest}: {actual}")


def prepare(root, panels, source, *, shared_auxiliary=False, need_published_archive=True):
    """生成原生调度器需要的目录布局，不复制其他平台的二进制依赖。"""
    extra = panels - DIALOGUE - {"persona"}
    if extra and (not (root / "venv/bin/python").is_file() or (root / "venv/.best-memory-bootstrap").exists()):
        raise SystemExit(f"Local bootstrap does not provision {sorted(extra)}. Use --remote USER@HOST.")
    root.mkdir(parents=True, exist_ok=True)
    (root / "receipts").mkdir(exist_ok=True)
    # 原生评估器和回放工具从 receipts 寻址，共用同一份缓存。
    for name in ("development-passages", "development-controls"):
        index = root / "receipts" / name
        if not index.exists():
            (root / "cache" / name).mkdir(mode=0o700, parents=True, exist_ok=True)
            try:
                index.symlink_to(Path("..") / "cache" / name, target_is_directory=True)
            except FileExistsError:
                if not index.is_dir():
                    raise
    python = environment(root / "venv", PERSONA)
    if not shared_auxiliary or "search" in panels:
        asset(root, "models/multilingual-e5-small", source)
    if "persona" in panels:
        cache = REPO / "results"
        asset(root, "data/persona-v2", source, local=cache / "persona-dev-v2")
        asset(root, "data/official-val-ledger-v2.json", source, local=cache / "official-val-ledger-v2.json")
        # 14 上的 Persona 仓库只有四个文件，缺少完整提交，外部机器首次从官方上游获取。
        asset(root, "upstream/PersonaMem-v2-d29d91d0", source, local=cache / "personamem-v2-upstream",
              upstream="https://github.com/bowen-upenn/PersonaMem-v2.git",
              revision="d29d91d016add354e459dfeb0d24af08bc402e2a")
    if panels & DIALOGUE:
        environment(root / "omni-venv", OMNI)
        omni = "upstream/OmniMemEval-ff13e4a5"
        asset(root, omni, source, revision="ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e")
        if "locomo" in panels:
            asset(root, omni + "/data/locomo/locomo10.json", source)
            if need_published_archive:
                asset(root, "assets/omni-top-contexts/cachly-omnimemeval-locomo-20261030.tar.gz", source)
        if "longmemeval-s" in panels:
            asset(root, "data/longmemeval-official/longmemeval_s_cleaned.json", source)
    return python


def publish_latest(output):
    """只有完整写出报告后才原子切换入口，保留用户自行建立的普通文件和目录。"""
    latest = output.parent / "latest"
    if not (output / "report.md").is_file():
        return
    if latest.exists() and not latest.is_symlink():
        print(f"Skipped existing path: {latest}", file=sys.stderr)
        return
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".latest-") as temp:
        link = Path(temp) / "latest"
        link.symlink_to(output.name, target_is_directory=True)
        link.replace(latest)
    print(f"最近报告  {latest / 'report.md'}", flush=True)


def run_matched_memos(args, key):
    """使用评估机上已经启动的隔离竞品和辅助模型服务。"""
    root = (args.root or Path.home() / "best-memory-eval").expanduser().resolve()
    revision = subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"], text=True).strip()
    output = (args.output or root / "receipts" / f"{datetime.now():%Y%m%d-%H%M%S.%f}-memos").expanduser().resolve()
    env = dict(os.environ, BEST_MEMORY_API_KEY=key, MODEL_ENDPOINT=args.base_url, PYTHONDONTWRITEBYTECODE="1",
               BEST_MEMORY_CANDIDATE_RUNTIME=args.candidate_runtime,
               PYTHONHASHSEED="0", PYTHONPATH=os.pathsep.join([
                   "src", "benchmarks", ".", "../vfs/python/src", str(root / "omni-deps"), str(root / "arena-deps"),
                   str(root / "product-e5-deps"),
               ]))
    if args.candidate_freeze:
        env["BEST_MEMORY_EVAL_CANDIDATE_FREEZE"] = str(args.candidate_freeze.expanduser().resolve(strict=True))
    with tempfile.TemporaryDirectory(prefix="best-memory-eval-") as temp:
        checkout = Path(temp) / "checkout"
        run("git", "clone", "--quiet", "--local", "--no-checkout", git_repository_root(), checkout)
        run("git", "-C", checkout, "checkout", "-q", "--detach", revision)
        print(f"PersonaMem-v2 · MemOS OSS 原生配对 · {revision[:12]}\n输出  {output}", flush=True)
        auxiliary = (["--auxiliary-config", args.auxiliary_config.expanduser().resolve()]
                     if args.auxiliary_config else [])
        if args.memos_worker_pool:
            worker = ["--worker-pool", args.memos_worker_pool.expanduser().resolve(),
                      "--generation-gate", args.generation_gate.expanduser().resolve()]
            if args.speed_policy:
                worker += ["--speed-policy", args.speed_policy.expanduser().resolve()]
            if args.follow_generation_gate:
                worker.append("--follow-generation-gate")
        else:
            worker = ["--worker-audit", args.memos_audit_file.expanduser().resolve()]
            if args.memos_worker_url:
                worker += ["--worker", args.memos_worker_url]
        options = ["--resume"] if args.memos_resume else [
            "--count", str(1 if args.memos_count is None else args.memos_count), "--skip", str(args.memos_skip),
            *(["--answer-no-thinking"] if args.memos_answer_no_thinking else []),
        ]
        if args.memos_resume_evaluator_update:
            options.append("--resume-evaluator-update")
        run(root / "omni-venv/bin/python", "benchmarks/omni_persona_matched_memos.py",
            "--root", root, "--output", output / "paired.json", *options, *worker, *auxiliary,
            cwd=checkout_root(checkout), env=env)


def detached_command(command, remote_run):
    """通过私有管道向独立终端传递标准输入，SSH 只等待交接。"""
    worker = f'''set -eu
umask 077
D="$HOME/best-memory-eval/receipts/{remote_run}"
trap 'status=$?; printf "%s\\n" "$status" > "$D/launcher.exit.tmp"; mv "$D/launcher.exit.tmp" "$D/launcher.exit"' EXIT
printf "%s\\n" "$$" > "$D/launcher.pid"
exec 3< "$D/model-input"
rm -f -- "$D/model-input"
(
{command}
) <&3 3<&- > "$D/launcher.log" 2>&1'''
    return f'''set -eu
umask 077
D="$HOME/best-memory-eval/receipts/{remote_run}"
command -v tmux >/dev/null
command -v timeout >/dev/null
mkfifo -m 600 "$D/model-input"
trap 'rm -f -- "$D/model-input"' EXIT
eval_socket="best-memory-{remote_run}"
tmux -f /dev/null -L "$eval_socket" new-session -d -s evaluation /bin/sh -c {shlex.quote(worker)}
printf "%s\\n" "$eval_socket" > "$D/launcher.session"
timeout 20 /bin/sh -c 'cat > "$1"' sh "$D/model-input"
printf "远端评估已提交  %s\\n启动日志  %s\\n退出状态  %s\\n" "$D/run" "$D/launcher.log" "$D/launcher.exit"'''


def evaluation_config_path(path, *, remote, revision):
    """远端可读的绝对路径原样传递，相对路径只取随已提交版本检出的普通文件。"""
    if not remote:
        return path.expanduser().resolve()
    if path.is_absolute():
        return path
    if ".." in path.parts or not path.parts:
        raise ValueError("expected a path inside the committed checkout")
    prefix = subprocess.check_output(["git", "-C", REPO, "rev-parse", "--show-prefix"], text=True).rstrip("\n")
    tree_path = f":(literal){prefix}{path.as_posix()}"
    entry = subprocess.check_output(
        ["git", "-C", REPO, "ls-tree", "-z", "--full-tree", revision, "--", tree_path],
    )
    if not entry.startswith((b"100644 blob ", b"100755 blob ")):
        raise ValueError("relative TOML must be a regular file in the committed checkout")
    return path


def run_remote(host, revision, native, key_input, *, check_args=None, asset_root=None, detach=False):
    """在远端验证已提交源码，另开 SSH 通道启动评估并传入密钥。"""
    with tempfile.TemporaryDirectory(prefix="best-memory-bundle-") as temp:
        bundle = Path(temp) / "source.bundle"
        run("git", "-C", REPO, "bundle", "create", bundle, "HEAD")
        heads = subprocess.check_output(["git", "bundle", "list-heads", bundle], text=True).split()
        if heads != [revision, "HEAD"]:
            raise ValueError("Local HEAD changed while preparing the remote evaluation")
        stage = f'''set -eu
umask 077
B="$HOME/best-memory-eval"
mkdir -p "$B/receipts"
D=$(mktemp -d "$B/receipts/manual-XXXXXXXX")
trap 'rm -f -- "$D/source.bundle"' EXIT
cat > "$D/source.bundle"
git init --quiet "$D/checkout"
cd "$D/checkout"
git bundle verify "$D/source.bundle" >/dev/null
git fetch --quiet --no-tags "$D/source.bundle" HEAD
test "$(git rev-parse FETCH_HEAD)" = {shlex.quote(revision)}
git checkout --quiet --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = {shlex.quote(revision)}
test -z "$(git status --porcelain)"
basename "$D"'''
        with bundle.open("rb") as source:
            remote_run = subprocess.check_output(["ssh", "-T", host, stage], stdin=source, text=True).strip()
    if not re.fullmatch(r"manual-[A-Za-z0-9]{8}", remote_run):
        raise ValueError("Remote staging did not return a valid evaluation directory")
    if check_args is None:
        invocation = f'-P benchmarks/evaluate.py --root "$ASSETS" --output "$D/run" {shlex.join(native)}'
        location = 'echo "远端运行目录  $D/run"'
    else:
        invocation = f'-P -c {shlex.quote(CHECK)} "$ASSETS" {shlex.join(check_args)}'
        location = 'echo "远端预检目录  $D"'
    # 只有第二条命令接收模型密钥。交互运行保留终端的口令提示。
    assets = shlex.quote(str(asset_root)) if asset_root is not None else '"$B"'
    command = f'''set -eu
umask 077
B="$HOME/best-memory-eval"
D="$B/receipts/{remote_run}"
ASSETS={assets}
cd "$D/checkout"
test "$(git rev-parse HEAD)" = {shlex.quote(revision)}
test -z "$(git status --porcelain)"
[ -d packages/memory ] && cd packages/memory
echo "远端评估资产  $ASSETS"
{location}
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 BEST_MEMORY_LAUNCH_DIR="$PWD"
export PYTHONPATH="src:benchmarks:../vfs/python/src:$ASSETS/memoryagentbench-deps:$ASSETS/arena-deps:$ASSETS/product-e5-deps"
exec "$B/venv/bin/python" {invocation}'''
    if detach:
        run("ssh", "-T", host, detached_command(command, remote_run), input=key_input or b"")
    else:
        run("ssh", "-T" if key_input or check_args is not None else "-t", host, command, input=key_input)


def select_stage(parser, args, native, tiers):
    """阶段只选择公开开发范围。正式验收仍由原生入口单独授权和核验。"""
    if not args.stage:
        return
    if len(args.panels or []) != 1:
        parser.error("--stage requires one explicit --panels value")
    panel, = args.panels
    memos = args.memos_worker_pool or args.memos_audit_file
    if args.stage == "release":
        flags = {flag.split("=")[0] for flag in native if flag.startswith("--")}
        if (not args.candidate_freeze or not args.auxiliary_config or not args.generation_gate
                or args.candidate_factory or args.candidate_config or args.candidate_http
                or args.evidence_only or args.reuse_from or args.fast_from or args.compare_from
                or args.factcon_control_from or args.published_control or args.memos_answer_no_thinking
                or (args.candidate_preset or "qwen38-27b").split("@")[0] != "qwen38-27b"
                or flags & {"--development-prefix", "--session-order", "--pair-events", "--evidence-plugin",
                            "--travel-validation-probe", "--travel-final-response-step",
                            "--travel-no-agent-thinking", "--resume-travel-from"}):
            parser.error("Release development runs need a fresh frozen preset, shared auxiliary models and generation gate")
        if panel == "persona" and not args.memos_worker_pool:
            parser.error("Use --memos-worker-pool for release Persona pairing")
        if panel == "locomo" and not args.archive_for_native_answers:
            parser.error("Use --archive-for-native-answers before the native LoCoMo MemOS pairing")
        if panel == "alfworld" and args.alfworld_baseline != "skill_nudge_stream_icl":
            parser.error("Use --alfworld-baseline skill_nudge_stream_icl for release ALFWorld pairing")
        if panel.startswith("factcon-") and not args.factcon_agentmemory_runtime:
            parser.error("Use --factcon-agentmemory-runtime for release FactCon pairing")
        if panel == "travel" and "--travel-hy-memory-url" not in flags:
            parser.error("Use --travel-hy-memory-url for release Travel pairing")
        if panel not in DIALOGUE | MAB_PANELS | {"persona", "alfworld", "db", "os", "travel"}:
            parser.error("No shared-model release development pool for this panel")
        tier = "dev-pool"
    elif args.stage == "candidate":
        # Travel 保留同行者整组和官方交互顺序，不能截到第 20 个人。
        tier = "standard" if panel == "travel" else "check-20"
        if panel not in tiers[tier]:
            parser.error(f"No candidate screen for {panel}. Select a supported native --tier explicitly")
    else:
        tier = "quick" if panel in ("travel", "search") else f"l2-{max(tiers['l2_counts'])}"
    if memos:
        if args.memos_resume or args.memos_count is not None or args.memos_skip:
            parser.error("Use either --stage or an explicit MemOS count, skip or resume")
        # MemOS 批量入口保留独立的首次试运行历史，不可把它算入批次。
        args.memos_count = {"daily": max(tiers["l2_counts"]), "candidate": tiers["check-20"]["persona"],
                            "release": tiers["full"]["minimum_valid"]}[args.stage]
    else:
        args.tier = tier


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     allow_abbrev=False)
    parser.add_argument("--source", type=host, default=os.getenv("BEST_MEMORY_EVAL_SSH"),
                        help="首次从该 SSH 主机拉取缺失的评估资源")
    parser.add_argument("--remote", type=host, help="通过 SSH 传送、核验并运行本机当前已提交的 HEAD")
    parser.add_argument("--detach", action="store_true", help="在远端独立会话启动评估，提交后返回")
    parser.add_argument("--prepare-only", action="store_true", help="仅检查评估依赖，不答题；本地运行可准备缺失资产")
    parser.add_argument("--root", type=Path, help="评估主机的资产根，默认 ~/best-memory-eval；远端要求绝对路径")
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--tier", help="显式原生档位，正式验收单独使用 full")
    size.add_argument("--stage", choices=("daily", "candidate", "release"),
                      help="单项开发验证，日常 5 题、候选 20 题、预设发布前完整开发池。整组任务沿用原生粒度")
    parser.add_argument("--panels", nargs="+")
    parser.add_argument("--output", type=Path, help="指定本轮输出目录，不更新项目的 results/latest")
    parser.add_argument("--reuse-from", type=Path)
    memos = parser.add_mutually_exclusive_group()
    memos.add_argument("--memos-audit-file", type=Path,
                        help="在已部署评估机运行 PersonaMem-v2 与 MemOS 的共享模型配对")
    memos.add_argument("--memos-worker-pool", type=Path, help="分时调度所用的隔离 MemOS worker 清单")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--fast-from", type=Path, help="开发轮复用指定 run 目录中核验过的对照答案")
    modes.add_argument("--compare-from", type=Path, help="开发轮从指定 run 的形成快照重新召回和答题")
    modes.add_argument("--save-snapshots", action="store_true", help="冷启动时单独保存首次召回前的形成快照")
    modes.add_argument("--factcon-control-from", type=Path, help="复用指定 run 目录中已核验的原生 agentmemory 对照")
    parser.add_argument("--generation-gate", type=Path, help="原生评估共用的生成限流目录")
    parser.add_argument("--alfworld-baseline", choices=("stream_icl", "skill_nudge_stream_icl"),
                        help="ALFWorld 使用共享向量服务的原生 streamICL 对照")
    parser.add_argument("--speed-policy", type=Path, help="自定义分时调度 TOML")
    parser.add_argument("--follow-generation-gate", action="store_true", help="跟随既有生成限流，仅管理本批 worker 并发")
    parser.add_argument("--memos-count", type=int, help="固定的开发配对数，默认单题接入核验")
    parser.add_argument("--memos-skip", type=int, default=0, help="排除已运行的冻结开发前缀题数")
    parser.add_argument("--memos-resume", action="store_true", help="核验此前回执并只运行待完成的历史")
    parser.add_argument("--memos-resume-evaluator-update", action="store_true",
                        help="使用经过核验的 Persona 单文件评估器子提交续跑冻结 SDK")
    parser.add_argument("--memos-worker-url", help="指定隔离 MemOS worker 的本机地址")
    parser.add_argument("--memos-answer-no-thinking", action="store_true", help="关闭 MemOS 配对两臂的答题思考")
    parser.add_argument("--auxiliary-config", type=Path, help="指定同环境对照的远程向量和重排服务契约")
    parser.add_argument("--factcon-agentmemory-runtime", type=Path, help="FactCon 原生 agentmemory 隔离运行环境")
    parser.add_argument("--published-control", help="指定公开检索归档对照")
    parser.add_argument("--published-archive", type=Path, help="运行主机上已下载的公开归档")
    parser.add_argument("--evidence-only", action="store_true")
    parser.add_argument("--archive-for-native-answers", action="store_true",
                        help="只准备持久化 SDK 对话上下文，供后续原生竞品配对")
    candidate = parser.add_mutually_exclusive_group()
    candidate.add_argument("--candidate-preset", help="主候选默认 qwen38-27b，可指定名称@版本")
    candidate.add_argument("--candidate-factory", help="宿主 Python 工厂，格式 module:function")
    parser.add_argument("--candidate-config", type=Path, help="已提交仓库内的 SDK TOML，或运行主机绝对路径")
    parser.add_argument(
        "--candidate-runtime",
        choices=("ts", "python"),
        default=os.environ.get("BEST_MEMORY_CANDIDATE_RUNTIME", "ts"),
        help="被测记忆引擎运行时，默认 ts（TypeScript / Node 24），可显式指定 python 复现历史基线",
    )
    parser.add_argument("--candidate-freeze", type=Path, help="运行主机已核验的统一 Advanced 装配清单")
    parser.add_argument("--candidate-http", action="store_true", help="以真实 HTTP 运行自定义 Omni 对话候选")
    parser.add_argument("--base-url", default=os.getenv("MODEL_ENDPOINT"))
    # 只把密钥交给答题进程，准备环境、下载资源和检出版本时均不继承。
    parser.add_argument("--api-key", default=os.environ.pop("BEST_MEMORY_API_KEY", None),
                        help="在线答题密钥，优先于 BEST_MEMORY_API_KEY")
    args, native = parser.parse_known_args()
    tiers = json.loads((REPO / "benchmarks/tiers.json").read_text())
    select_stage(parser, args, native, tiers)
    if args.fast_from or args.compare_from or args.save_snapshots:
        if (args.memos_audit_file or args.prepare_only or not args.auxiliary_config or args.tier == "full"
                or args.reuse_from or args.evidence_only or not args.panels or args.candidate_http):
            parser.error("Snapshots and fast development runs require explicit shared SDK panels")
        if args.save_snapshots:
            native.append("--save-snapshots")
        else:
            source = args.fast_from or args.compare_from
            if args.remote and not source.is_absolute():
                parser.error("Use an absolute run directory on the evaluation host")
            native.extend(["--fast-from" if args.fast_from else "--compare-from",
                           str(source if args.remote else source.expanduser().resolve())])
    if args.factcon_control_from:
        source = args.factcon_control_from
        if args.reuse_from or args.memos_audit_file or args.memos_worker_pool:
            parser.error("FactCon control reuse cannot be combined with another comparison mode")
        if args.remote and not source.is_absolute():
            parser.error("Use an absolute run directory on the evaluation host")
        native.extend(["--factcon-control-from", str(source if args.remote else source.expanduser().resolve())])
    if args.alfworld_baseline and (args.panels != ["alfworld"] or not args.auxiliary_config):
        parser.error("The streamICL control requires the ALFWorld panel and shared auxiliary configuration")
    if args.detach and (not args.remote or args.prepare_only):
        parser.error("--detach requires an online or evidence-only remote evaluation")
    key = None if args.evidence_only or args.prepare_only else args.api_key
    if args.detach and not args.evidence_only and key is None:
        key = getpass("Model token: ").strip()
        if not key:
            parser.error("A detached online run requires a model token")
    if key is not None and not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", key):
        parser.error("Invalid model bearer token format")
    if args.memos_resume_evaluator_update and (not args.memos_resume or not args.candidate_freeze):
        parser.error("Evaluator-only updates require --memos-resume and --candidate-freeze")
    if args.memos_worker_pool:
        if args.generation_gate is None or args.memos_worker_url or (not args.memos_resume and (args.memos_count or 0) < 2):
            parser.error("Adaptive MemOS pairing requires a shared generation gate and a multi-history count")
    elif (args.follow_generation_gate or args.speed_policy is not None
          or (args.memos_audit_file and args.generation_gate is not None)):
        parser.error("MemOS scheduling options require --memos-worker-pool")
    if args.memos_audit_file or args.memos_worker_pool:
        if (args.remote or args.prepare_only or args.evidence_only or args.tier or args.reuse_from or native
                or args.candidate_preset not in (None, "qwen38-27b") or args.candidate_factory
                or args.candidate_config or args.candidate_http
                or args.published_control or args.published_archive or args.archive_for_native_answers
                or args.panels not in (None, ["persona"])):
            parser.error("The MemOS pairing uses the dedicated native Persona protocol on the evaluation host")
        if not key or not args.base_url:
            parser.error("The MemOS pairing requires BEST_MEMORY_API_KEY and MODEL_ENDPOINT")
        if args.memos_resume and (args.output is None or args.memos_count is not None or args.memos_skip
                                 or args.memos_answer_no_thinking):
            parser.error("Resume requires the original --output and reads the saved count, skip and thinking mode")
        run_matched_memos(args, key)
        return
    if (args.memos_worker_url or args.memos_count is not None or args.memos_skip or args.memos_answer_no_thinking
            or args.memos_resume):
        parser.error("MemOS worker and auxiliary options require --memos-audit-file")
    key_input = (key + "\n").encode("ascii") if key is not None else None
    if args.remote and args.output:
        parser.error("--remote creates its own output directory")
    if args.remote and args.root is not None and not args.root.is_absolute():
        parser.error("--remote requires an absolute asset root path on the evaluation host")
    panels = args.panels
    # 旅行和搜索的最小原生开发批次为整组，不能按 L2 题数截断。
    tier = args.tier
    if tier is None:
        if panels and set(panels) & {"travel", "search"}:
            tier = "quick"
        else:
            tier = "l3" if args.evidence_only or len(panels or []) > 1 else "l2-5"
    if not panels and tier.startswith("l2-") and not args.evidence_only:
        panels = ["persona"]
    if tier.startswith("l2-"):
        if tier not in {f"l2-{n}" for n in tiers["l2_counts"]} or len(panels or []) != 1:
            parser.error("L2 needs one --panels value and a supported size")
    elif tier not in tiers or tier in ("seed", "l2_counts"):
        parser.error("Unknown tier")
    default_panels = DIALOGUE if args.evidence_only or tier == "dev-pool" else tiers.get(tier)
    selected = set(panels or (tiers["standard"] if tier == "full" else default_panels))
    if not panels and tier != "full":
        selected.discard("search")
    if args.archive_for_native_answers and (
        not panels or selected - DIALOGUE or tier == "full" or not args.auxiliary_config
        or args.evidence_only or args.published_control or args.published_archive or args.candidate_http
    ):
        parser.error("Native context archives require explicit shared-model development dialogue panels")
    if args.evidence_only and "persona" in selected:
        parser.error("Persona requires online answers. For offline recall use --evidence-only --panels locomo.")
    explicit = args.candidate_preset or args.candidate_factory or args.candidate_config
    legacy = (args.evidence_only or args.reuse_from or
              any(flag in native for flag in ("--session-order", "--pair-events", "--evidence-plugin",
                                              "--resume-travel-from")))
    frozen_shopping = tier == "full" and selected == {"shopping"} and args.candidate_freeze
    archive_panels = DIALOGUE | MAB_PANELS | {"persona", "travel", "search", "shopping", "db", "os", "alfworld"}
    if not legacy and not explicit:
        args.candidate_preset = "qwen38-27b"
    if ((frozen_shopping or (not legacy and tier != "full")) and not args.candidate_http
            and (args.candidate_preset or args.auxiliary_config) and selected <= archive_panels
            and "--local-archive" not in native):
        native.append("--local-archive")
    if args.generation_gate:
        if (not panels or selected - (DIALOGUE | MAB_PANELS | {"alfworld", "db", "os", "travel", "shopping", "search"})
                or (selected & {"alfworld", "db", "os", "travel", "shopping"} and not args.auxiliary_config)
                or args.evidence_only):
            parser.error("Generation admission requires supported online panels and auxiliary models")
        if args.remote and not args.generation_gate.is_absolute():
            parser.error("--remote requires an absolute generation gate path on the evaluation host")
        gate = args.generation_gate if args.remote else args.generation_gate.expanduser().resolve()
        native += ["--generation-gate", str(gate)]
    if args.reuse_from:
        previous = args.reuse_from if args.remote else args.reuse_from.expanduser().resolve()
        native += ["--reuse-from", str(previous)]
    if args.candidate_http:
        native.append("--candidate-http")
    if args.candidate_preset:
        native += ["--candidate-preset", args.candidate_preset]
    if args.candidate_factory:
        native += ["--candidate-factory", args.candidate_factory]
    if args.candidate_runtime:
        native += ["--candidate-runtime", args.candidate_runtime]
    revision = subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"], text=True).strip()
    if args.candidate_config:
        try:
            config = evaluation_config_path(args.candidate_config, remote=args.remote, revision=revision)
        except ValueError as exc:
            parser.error(f"--candidate-config: {exc}")
        native += ["--candidate-config", str(config)]
    if args.candidate_freeze:
        if args.remote and not args.candidate_freeze.is_absolute():
            parser.error("--remote requires an absolute candidate freeze path on the evaluation host")
        freeze = args.candidate_freeze if args.remote else args.candidate_freeze.expanduser().resolve(strict=True)
        native += ["--candidate-freeze", str(freeze)]
    if args.auxiliary_config:
        try:
            cfg = evaluation_config_path(args.auxiliary_config, remote=args.remote, revision=revision)
        except ValueError as exc:
            parser.error(f"--auxiliary-config: {exc}")
        native += ["--auxiliary-config", str(cfg)]
    if args.factcon_agentmemory_runtime:
        if args.remote and not args.factcon_agentmemory_runtime.is_absolute():
            parser.error("--remote requires an absolute agentmemory runtime path on the evaluation host")
        runtime = args.factcon_agentmemory_runtime if args.remote else args.factcon_agentmemory_runtime.expanduser().resolve()
        native += ["--factcon-agentmemory-runtime", str(runtime)]
    check_args = sorted(selected)
    if args.alfworld_baseline:
        native.extend(["--alfworld-baseline", args.alfworld_baseline])
        check_args.extend(["--alfworld-baseline", args.alfworld_baseline])
    if args.generation_gate:
        check_args.extend(["--generation-gate", str(gate)])
    if args.factcon_agentmemory_runtime:
        check_args.extend(["--factcon-agentmemory-runtime", str(runtime)])
    if args.published_control or args.published_archive:
        if not (args.published_control and args.published_archive) or args.evidence_only or len(selected) != 1 or selected - DIALOGUE:
            parser.error("Published control and archive require one matching online dialogue panel")
        if args.remote and not args.published_archive.is_absolute():
            parser.error("--remote requires an absolute published archive path on the evaluation host")
        archive = args.published_archive if args.remote else args.published_archive.expanduser().resolve()
        if not args.remote and not archive.is_file():
            parser.error("Published archive must be a readable local file")
        published = ["--published-control", args.published_control, "--published-archive", str(archive)]
        native.extend(published)
        check_args.extend(published)
    if args.auxiliary_config:
        check_args.extend(["--auxiliary-config", str(cfg)])
    if panels:
        native += ["--panels", *panels]
    native += ["--tier", tier]
    if args.evidence_only:
        native.append("--evidence-only")
        check_args.append("--evidence-only")
    if args.archive_for_native_answers:
        native.append("--archive-for-native-answers")
        check_args.append("--archive-for-native-answers")
    target = f"远端 {args.remote}" if args.remote else "本地"
    print(f"BestMemory  ·  {target}  ·  {revision[:12]}  ·  仅运行已提交代码\n"
          f"代码仓库  {REPO}", flush=True)
    if not args.remote:
        root = (args.root or Path.home() / "best-memory-eval").expanduser().resolve()
        print(f"检查评估环境和数据  {root}", flush=True)
        python = prepare(
            root, selected, args.source, shared_auxiliary=bool(args.auxiliary_config),
            need_published_archive=not (args.evidence_only or args.archive_for_native_answers or args.published_archive),
        )
    if not args.evidence_only and not args.prepare_only:
        url = args.base_url or input("Model base URL: ").strip()
        if not url:
            parser.error("Missing MODEL_ENDPOINT or --base-url")
        native += ["--base-url", url]
    if args.remote:
        run_remote(args.remote, revision, native, key_input, check_args=check_args if args.prepare_only else None,
                   asset_root=args.root, detach=args.detach)
        return

    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0", BEST_MEMORY_LAUNCH_DIR=str(REPO),
               PYTHONPATH=os.pathsep.join(["src", "benchmarks", ".", "../vfs/python/src",
                                           str(root / "memoryagentbench-deps"), str(root / "arena-deps"),
                                           str(root / "product-e5-deps")]))
    with tempfile.TemporaryDirectory(prefix="best-memory-eval-") as temp:
        checkout = Path(temp) / "checkout"
        run("git", "clone", "--quiet", "--local", "--no-checkout", git_repository_root(), checkout)
        run("git", "-C", checkout, "checkout", "-q", "--detach", revision)
        if args.prepare_only:
            run(python, "-P", "-c", CHECK, root, *check_args, cwd=checkout_root(checkout), env=env)
            return
        audit_output = None
        if args.output:
            output = args.output.expanduser().resolve()
        else:
            # 同一版本可并发启动多轮，微秒区分同一秒内的运行。
            output = REPO / "results" / f"{datetime.now():%Y%m%d-%H%M%S.%f}-{revision[:7]}"
            if selected & {"travel", "math", "search"}:
                # 原生审计会跨工作区扫描 receipts 下完整和中断的任务，不能丢掉已接触的题组。
                audit_output = root / "receipts" / output.name
        print(f"本地运行目录  {audit_output or output}", flush=True)
        # 仅向评估器的标准输入传递密钥，保留终端对整组进程的中断控制。
        try:
            run(python, "-P", "benchmarks/evaluate.py", "--root", root, "--output", audit_output or output, *native,
                cwd=checkout_root(checkout), env=env, input=key_input)
        except KeyboardInterrupt:
            status = (audit_output or output) / "status.json"
            if status.is_file():
                temporary = status.with_suffix(".tmp")
                temporary.write_text(json.dumps({"state": "interrupted"}) + "\n")
                temporary.replace(status)
            raise
        finally:
            if audit_output and audit_output.is_dir():
                output.parent.mkdir(exist_ok=True)
                output.symlink_to(audit_output, target_is_directory=True)
            if not args.output:
                publish_latest(output)


# 预检与正式评估共用仓库内的模型、版本校验和原生入口。不会请求模型服务。
CHECK = """
import argparse
import os
import subprocess
import sys
from pathlib import Path
from auxiliary_models import AuxiliaryModels
from evaluate import DIALOGUE, FACTCON_PANELS, MAB, native
from full_protocol import read_manifest
from omni_dialogue import digest
from product_baseline import PRODUCT, MODEL, BUDGET, LIMIT, evaluation
from published_contexts import PUBLISHED_ARCHIVES, archive_protocol
from onnx_embedding import LocalE5
parser = argparse.ArgumentParser()
parser.add_argument('root', type=Path)
parser.add_argument('panels', nargs='+')
parser.add_argument('--evidence-only', action='store_true')
parser.add_argument('--archive-for-native-answers', action='store_true')
parser.add_argument('--auxiliary-config', type=Path)
parser.add_argument('--generation-gate', type=Path)
parser.add_argument('--alfworld-baseline', choices=('stream_icl', 'skill_nudge_stream_icl'))
parser.add_argument('--factcon-agentmemory-runtime', type=Path)
parser.add_argument('--published-control', choices=PUBLISHED_ARCHIVES)
parser.add_argument('--published-archive', type=Path)
args = parser.parse_args()
root = args.root
if args.generation_gate and not (args.generation_gate / 'limit').is_file():
    parser.error('The shared generation gate is not initialized')
if args.factcon_agentmemory_runtime and (not args.auxiliary_config or set(args.panels) - FACTCON_PANELS):
    parser.error('Native agentmemory preflight requires shared auxiliary models and FactCon panels')
if args.factcon_agentmemory_runtime:
    from factcon_agentmemory import verify_artifacts
    verify_artifacts(args.factcon_agentmemory_runtime)
if args.auxiliary_config:
    if args.evidence_only or set(args.panels) - {*DIALOGUE, *MAB, 'travel', 'shopping', 'search', 'alfworld', 'db', 'os'}:
        parser.error('Shared auxiliary preflight requires the supported online panels')
    AuxiliaryModels.load(args.auxiliary_config)
else:
    model = root / 'models/multilingual-e5-small'
    evaluation(PRODUCT, MODEL, model, BUDGET, LIMIT)
    LocalE5(model, cache_queries=False)
failed = False
for panel in args.panels:
    try:
        cmd, paths, _ = native(panel, root, evidence_only=args.evidence_only,
                               configured=bool(args.auxiliary_config), published_control=args.published_control,
                               published_archive=args.published_archive, alfworld_baseline=args.alfworld_baseline,
                               factcon_agentmemory=bool(args.factcon_agentmemory_runtime),
                               shared_auxiliary=bool(args.auxiliary_config),
                               archive_for_native_answers=args.archive_for_native_answers)
        optional = set()
        if args.auxiliary_config and panel != 'search':
            optional.add(cmd[cmd.index('--embedding-dir') + 1])
        if panel in DIALOGUE:
            # 对话采样清单由原生入口从官方全量数据生成。
            optional.add(cmd[cmd.index('--panels') + 1])
        inputs = (Path(arg) for arg in cmd if os.path.isabs(arg) and arg not in optional)
        missing = [str(path.relative_to(root) if path.is_relative_to(root) else path)
                   for path in inputs if not path.exists()]
        if missing:
            raise ValueError('missing inputs: ' + ', '.join(missing))
        if panel in MAB:
            read_manifest(panel, cmd)
        if args.published_control:
            dataset = Path(cmd[cmd.index('--dataset') + 1])
            archive_protocol(args.published_control, args.published_archive, panel, digest(dataset))
        env = dict(os.environ, PYTHONPATH=paths)
        subprocess.run([cmd[0], cmd[2], '--help'], env=env, stdout=subprocess.DEVNULL, check=True)
        if (panel == 'alfworld' and args.alfworld_baseline) or (panel in {'db', 'os'} and args.auxiliary_config):
            subprocess.run([cmd[0], '-c', 'import faiss; assert faiss.IndexFlatL2(1792).d == 1792'],
                           env=env, check=True)
        if panel == 'db' and args.auxiliary_config:
            read_manifest(panel, cmd)
            subprocess.run(['docker', 'image', 'inspect', cmd[cmd.index('--image') + 1]],
                           stdout=subprocess.DEVNULL, check=True)
        if panel == 'os' and args.auxiliary_config:
            from official_os_interaction import IMAGES

            read_manifest(panel, cmd)
            subprocess.run(['docker', 'image', 'inspect', *IMAGES.values()], stdout=subprocess.DEVNULL, check=True)
        if panel == 'persona':
            subprocess.run([cmd[0], '-c',
                'from inference import PersonaBenchmarkEvaluator; from smoke import read_personas; '
                'from pathlib import Path; import sys; '
                'list(read_personas(Path(sys.argv[1]),Path(sys.argv[2]),120,"best-memory-val-v1",wide=True,split="val"))',
                cmd[cmd.index('--persona')+1], cmd[cmd.index('--ledger')+1]],
                env=dict(env, PYTHONPATH=paths+os.pathsep+cmd[cmd.index('--upstream')+1]),check=True)
    except subprocess.CalledProcessError as error:
        failed = True
        print(f'{panel}: unavailable (native check exited {error.returncode})', file=sys.stderr, flush=True)
    except (OSError, ValueError) as error:
        failed = True
        print(f'{panel}: unavailable ({error})', file=sys.stderr, flush=True)
    else:
        print(f'{panel}: ready', flush=True)
sys.exit(int(failed))
"""


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except (OSError, ValueError, EOFError) as exc:
        sys.exit(str(exc))
