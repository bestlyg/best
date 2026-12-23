"""在评估主机启动互相隔离的 MemOS worker，再运行和复核同模型配对。"""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
from tempfile import mkdtemp
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen


REPO = Path(__file__).resolve().parents[1]


def ready(process, url, retry_transport):
    """先完成一个隔离槽位的建库，再启动下一个。"""
    deadline = monotonic() + 480
    while monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"MemOS worker {url} exited before readiness")
        try:
            with urlopen(url + "/benchmark-contract", timeout=2) as response:
                contract = json.load(response)
        except (TimeoutError, URLError):
            sleep(2)
            continue
        if ("generation_gate" not in contract or contract.get("qdrant_timeout_seconds") != 60
                or bool(contract.get("auxiliary_transport")) != retry_transport):
            raise ValueError("MemOS worker contract differs from the pool startup configuration")
        return
    raise TimeoutError("MemOS worker did not become ready")


def stop(process):
    """只释放由本次运行创建的 worker。"""
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "run", "spec", "worker-python", "memos-source", "auxiliary-config", "speed-policy"):
        parser.add_argument(f"--{name}", type=Path, required=name not in {"auxiliary-config", "speed-policy"})
    parser.add_argument("--count", type=int)
    parser.add_argument("--skip", type=int, default=0)
    parser.add_argument("--auxiliary-transport-retry", action="store_true")
    parser.add_argument("--answer-no-thinking", action="store_true", help="Disable thinking for both answer arms")
    parser.add_argument("--resume", action="store_true", help="Recreate isolated workers and continue the original batch")
    args = parser.parse_args()
    root, run = args.root.resolve(), args.run.resolve()
    spec = json.loads(args.spec.read_bytes())
    ports = [row[key] for row in spec for key in ("port", "neo4j_port", "qdrant_port")]
    if not spec or len(set(ports)) != len(ports) or any(type(port) is not int or not 1024 <= port < 65536 for port in ports):
        parser.error("Each MemOS worker needs its own API, Neo4j and Qdrant ports")
    if args.resume:
        if args.count is not None or args.skip or args.answer_no_thinking or not (run / "result/batch.runtime.json").is_file():
            parser.error("Resume requires an existing resumable run and uses the frozen sampling and thinking settings")
    elif args.count is None or args.count < 2:
        parser.error("Pool evaluation requires at least two histories")
    endpoint = os.environ["MODEL_ENDPOINT"]
    if not os.environ.get("BEST_MEMORY_API_KEY"):
        parser.error("BEST_MEMORY_API_KEY must be set")
    run.mkdir(mode=0o700, parents=True, exist_ok=True)
    attempt = Path(mkdtemp(prefix="worker-restart-", dir=run)) if args.resume else run
    gate = run / "gate"
    paths = [str(path) for path in (REPO / "src", REPO / "benchmarks", REPO)]
    for name in ("omni-deps", "arena-deps", "product-e5-deps"):
        paths.append(str(root / name))
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(paths), "PYTHONHASHSEED": "0",
           "PYTHONDONTWRITEBYTECODE": "1", "TOKENIZERS_PARALLELISM": "false"}
    worker_env = {**env, "PYTHONPATH": os.pathsep.join([*paths, str(args.memos_source.resolve())])}
    auxiliary = ["--auxiliary-config", str(args.auxiliary_config.resolve())] if args.auxiliary_config else []
    recovery = ["--auxiliary-transport-retry"] if args.auxiliary_transport_retry else []
    options = ["--speed-policy", str(args.speed_policy.resolve())] if args.speed_policy else []
    if args.resume:
        options.append("--memos-resume")
    else:
        options.extend(["--memos-count", str(args.count), "--memos-skip", str(args.skip)])
        if args.answer_no_thinking:
            options.append("--memos-answer-no-thinking")
    pool = []
    with ExitStack() as cleanup:
        for i, row in enumerate(spec, 1):
            directory = attempt / f"worker-{i}"
            directory.mkdir(mode=0o700)
            audit = directory / "model.jsonl"
            pool.append({"url": f"http://127.0.0.1:{row['port']}", "audit": str(audit),
                         "qdrant_port": row["qdrant_port"]})
            password = (args.spec.resolve().parent / row["neo4j_password_file"]).resolve()
            with (directory / "worker.log").open("x") as log:
                process = subprocess.Popen(
                    [str(args.worker_python.expanduser().absolute()), "-u", "benchmarks/memos_worker.py",
                     "--base-url", endpoint, "--model", "qwen38_27b_junlian_tp4", "--state", str(directory / "state"),
                     "--port", str(row["port"]), "--neo4j-port", str(row["neo4j_port"]),
                     "--qdrant-port", str(row["qdrant_port"]), "--qdrant-timeout", "60",
                     "--neo4j-password-file", str(password),
                     "--llm-audit", str(audit), "--generation-gate", str(gate), *auxiliary, *recovery],
                    cwd=REPO, stdin=subprocess.DEVNULL, stdout=log, stderr=log, env=worker_env,
                )
            cleanup.callback(stop, process)
            (directory / "worker.pid").write_text(f"{process.pid}\n")
            ready(process, pool[-1]["url"], args.auxiliary_transport_retry)
        manifest = attempt / "pool.json"
        manifest.write_text(json.dumps(pool, indent=2) + "\n")
        python = str(root / "omni-venv/bin/python")
        result = run / "result"
        measured = subprocess.run(
            [python, "-u", "scripts/eval.py", "--root", str(root), "--panels", "persona", "--output", str(result),
             "--memos-worker-pool", str(manifest),
             "--generation-gate", str(gate), *auxiliary, *options],
            cwd=REPO, env=env, stdin=subprocess.DEVNULL,
        )
        (attempt / "evaluation.exit").write_text(f"{measured.returncode}\n")
        if (result / "paired.json").is_file():
            verification_env = {key: value for key, value in env.items()
                                if key not in {"BEST_MEMORY_API_KEY", "MODEL_ENDPOINT"}}
            checked = subprocess.run([python, "benchmarks/omni_persona_matched_memos.py", "--root", str(root),
                                      "--output", str(result / "paired.json"), "--verify"],
                                     cwd=REPO, env=verification_env)
            (attempt / "verification.exit").write_text(f"{checked.returncode}\n")
            if checked.returncode:
                raise SystemExit(checked.returncode)
        raise SystemExit(measured.returncode)


if __name__ == "__main__":
    main()
