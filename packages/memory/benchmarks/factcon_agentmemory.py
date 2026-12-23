"""隔离原生 agentmemory 进程，并核对 FactCon 对照实际使用的向量服务。"""

from contextlib import ExitStack, contextmanager
from hashlib import file_digest, sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import shutil
from pathlib import Path
import socket
from subprocess import Popen, TimeoutExpired
from tempfile import mkdtemp
from threading import Thread
from time import monotonic, sleep

import httpx
import yaml

from auxiliary_models import AUXILIARY_RETRY_POLICY, TRANSPORT_ERRORS, AuxiliaryModels, receive_auxiliary


AGENTMEMORY = "agentmemory"
PROTOCOL = "isolated-native-agentmemory-conan-v1"
ARTIFACTS = {
    "node/bin/node": "67ca5783febb8bf85736c79fcdd92c8d6d465a0eb2a082672bcdfa76a506751c",
    "bin-musl/iii": "0d4094fa7ed56619926e25598c67116a3ecb1b994dc470b74369a762358822b0",
    "install/package-lock.json": "b2f5799b02bed0ac77bcc6c51877acd40a366b5ad6ab271a4dbdd9e831b9fec8",
    "install/node_modules/@agentmemory/agentmemory/dist/index.mjs":
        "3b89b109d7d1e99644f0313949007044f96d722151504c01d73da9edf2fc1617",
}
TEMPLATE = Path(__file__).with_name("factcon_agentmemory_worker.yaml")
PORT_WORKERS = ("iii-http", "iii-stream", "iii-worker-manager")


def verify_artifacts(directory):
    """预检与原生启动都校验同一组实际安装文件。"""
    for path, expected in ARTIFACTS.items():
        with (directory / path).open("rb") as artifact:
            if file_digest(artifact, "sha256").hexdigest() != expected:
                raise ValueError(f"Different native agentmemory artifact: {path}")


def contract(directory, manifest):
    """冻结安装内容和共享向量清单，不记录机器上的绝对路径。"""
    verify_artifacts(directory)
    return {"protocol": PROTOCOL, "package": "agentmemory@0.9.29", "engine": "iii@0.11.2", "node": "24.22.0",
            "artifacts": ARTIFACTS, "worker_template_sha256": sha256(TEMPLATE.read_bytes()).hexdigest(),
            "auxiliary_manifest": sha256(manifest).hexdigest(), "formation_provider": "noop",
            "auxiliary_transport": AUXILIARY_RETRY_POLICY}


def free_ports():
    with ExitStack() as stack:
        sockets = [stack.enter_context(socket.socket()) for _ in PORT_WORKERS]
        for sock in sockets:
            sock.bind(("127.0.0.1", 0))
        return dict(zip(PORT_WORKERS, (sock.getsockname()[1] for sock in sockets), strict=True))


def spawn(stack, directory, name, command, env):
    log = stack.enter_context((directory / f"{name}.log").open("wb"))
    process = Popen(command, cwd=directory, env=env, stdout=log, stderr=log)

    def stop():
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=12)
            except TimeoutExpired:
                process.kill()
                process.wait()

    stack.callback(stop)
    return process


def wait_ready(probe, *processes, timeout=90):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if any(process.poll() is not None for process in processes):
            raise RuntimeError("Native agentmemory service exited during startup")
        try:
            ready = probe()
            if ready:
                return ready
        except (OSError, httpx.HTTPError):
            pass
        sleep(0.5)
    raise TimeoutError("Native agentmemory service did not become ready")


def restored_search_stage(log, expected, audit, spec):
    """固定版本的存活接口先于索引完成。只有完整索引才能开始记录召回。"""
    rebuilt = re.search(r"Search index rebuilt: (\d+) entries", log)
    if rebuilt:
        rows = sum(entry.get("rows", 0) for entry in audit)
        if (int(rebuilt[1]) != expected or rows != expected or "vector-index add batch:" in log
                or any("error" in entry or entry["dimensions"] != spec.dimensions for entry in audit)
                or spec.verified_roles(audit) != {"embedding"}):
            raise ValueError("Restored agentmemory did not rebuild every fact with verified embeddings")
        return "rebuilt"
    bm25 = re.search(r"Loaded persisted BM25 index \((\d+) docs\)", log)
    if bm25 and "Ready." in log:
        vector = re.search(r"Loaded persisted vector index \((\d+) vectors\)", log)
        backfilled = re.search(r"Backfilled (\d+) memories into BM25", log)
        docs = int(bm25[1]) + (int(backfilled[1]) if backfilled else 0)
        if docs != expected or not vector or int(vector[1]) != expected:
            raise ValueError("Restored agentmemory persisted search index is incomplete")
        return "persisted"
    return None


@contextmanager
def start(directory, output, manifest, *, restore=None):
    """每轮持久化一份独立进程状态。向量转发器仅接受固定模型且只记录收件元数据。"""
    directory, output = directory.resolve(), output.resolve()
    frozen = json.loads(manifest)
    spec = AuxiliaryModels(**frozen["configuration"])
    state = Path(mkdtemp(prefix="native-agentmemory-", dir=output))
    if restore:
        from formation_snapshot import restore_tree

        receipt, case, expected, facts = restore
        restore_tree(receipt, case, AGENTMEMORY, expected, state / "data")
        memories = persisted_memories(state)
        if len(memories) != facts:
            raise ValueError("Restored agentmemory snapshot differs from recorded formation")
        # 原生冷启动只索引仍处于最新状态且正文完整的记录。
        searchable = sum(item.get("isLatest") is not False and bool(item.get("title")) and bool(item.get("content"))
                         for item in memories.values())
        if not searchable:
            raise ValueError("Restored agentmemory snapshot has no searchable facts")
    audit = []

    class Embeddings(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_POST(self):
            try:
                if self.path != "/v1/embeddings":
                    raise ValueError("Unexpected native embedding path")
                size = int(self.headers["Content-Length"])
                if not 0 < size <= 1024 * 1024:
                    raise ValueError("Invalid native embedding request size")
                request = json.loads(self.rfile.read(size))
                texts = request["input"] if isinstance(request["input"], list) else [request["input"]]
                if (request["model"] != spec.embedding_model or request.get("dimensions", spec.dimensions) != spec.dimensions
                        or request.get("encoding_format", "float") != "float"
                        or not texts or any(not isinstance(text, str) or not text.strip() for text in texts)):
                    raise ValueError("Native embedding request differs from the frozen contract")
                # 与候选共用同载荷传输恢复。HTTP 错误、空响应或错误维度仍直接终止配对。
                query = {"model": request["model"], "input": texts}
                response, attempt = receive_auxiliary(
                    lambda: auxiliary.post("embeddings", json=query), TRANSPORT_ERRORS,
                    "embeddings", query, retry_transport=True,
                )
                response.raise_for_status()
                body = response.json()
                spec.embeddings(body, len(texts))
                payload = response.content
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                # 客户端收到足够字节返回前发布校验结果，避免下一次阶段截取漏记本次请求。
                audit.append({"role": "embedding", "requested_model": request["model"],
                              "response_model": body["model"], "rows": len(texts), "dimensions": spec.dimensions,
                              **attempt})
                self.wfile.write(payload)
            except Exception as error:
                audit.append({"error": type(error).__name__})
                self.send_error(502, "Verified embedding request failed")

    with ExitStack() as stack:
        auxiliary = stack.enter_context(httpx.Client(base_url=spec.base_url + "/", timeout=spec.timeout_seconds,
                                                    trust_env=False))
        if spec.verify_catalog(auxiliary.get("models").raise_for_status().json()) != frozen["registered"]:
            raise ValueError("The native worker received a different auxiliary catalog")
        supervisor = stack.enter_context(httpx.Client(timeout=2, trust_env=False))
        bridge = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Embeddings))
        Thread(target=bridge.serve_forever, daemon=True).start()
        stack.callback(bridge.shutdown)
        ports = free_ports()
        config = yaml.safe_load(TEMPLATE.read_text())
        for worker in config["workers"]:
            if worker["name"] in ports:
                worker["config"].update(host="127.0.0.1", port=ports[worker["name"]])
        config_path = state / "iii-config.yaml"
        config_path.write_text(yaml.safe_dump(config))
        xdg = state / "xdg"
        xdg.mkdir()
        env = {"PATH": os.defpath, "XDG_CONFIG_HOME": str(xdg), "III_TELEMETRY_ENABLED": "false"}
        rest = ports["iii-http"]
        url = f"http://127.0.0.1:{rest}"
        engine = spawn(stack, state, "engine", [directory / "bin-musl/iii", "--no-update-check", "--config", config_path], env)

        def engine_ready():
            with socket.create_connection(("127.0.0.1", rest), timeout=1):
                return True

        wait_ready(engine_ready, engine)
        env.update(III_ENGINE_URL=f"ws://127.0.0.1:{ports['iii-worker-manager']}", III_REST_PORT=str(rest),
                   III_STREAMS_PORT=str(ports["iii-stream"]), AGENTMEMORY_DATA_DIR=str(state / "data"),
                   AGENTMEMORY_PROVIDER="noop", AGENTMEMORY_IMAGE_EMBEDDINGS="false", EMBEDDING_PROVIDER="openai",
                   OPENAI_API_KEY="local-proxy-only", OPENAI_EMBEDDING_BASE_URL=f"http://127.0.0.1:{bridge.server_port}/v1",
                   OPENAI_EMBEDDING_MODEL=spec.embedding_model, OPENAI_EMBEDDING_DIMENSIONS=str(spec.dimensions))
        if restore:
            env["AGENTMEMORY_VERBOSE"] = "1"
        program = directory / "install/node_modules/@agentmemory/agentmemory/dist/index.mjs"
        worker = spawn(stack, state, "worker", [directory / "node/bin/node", program], env)
        wait_ready(lambda: supervisor.get(url + "/agentmemory/livez").is_success, engine, worker)
        if restore:
            started = monotonic()
            log = state / "worker.log"
            stage = None
            try:
                stage = wait_ready(
                    lambda: restored_search_stage(log.read_text(), searchable, audit, spec), engine, worker, timeout=420,
                )
            finally:
                # 重建收件单独归档，随后单题召回从当前偏移取切片。
                (state / "restore-index.json").write_text(json.dumps({
                    "status": stage or "failed", "persisted_facts": facts, "expected_searchable_facts": searchable,
                    "elapsed_ms": (monotonic() - started) * 1000, "responses": list(audit),
                }, indent=2))
        yield url, audit, state, spec


def persisted_memories(state):
    """读取固定版本 iii 的记忆表。JSON 对象后是 NUL 和二进制尾部。"""
    payload, separator, _ = (state / "data/state_store.db/mem%3Amemories.bin").read_bytes().partition(b"\0")
    if not separator:
        raise ValueError("Incomplete native agentmemory memory table")
    return json.loads(payload)


def wait_persisted(state, project, facts):
    """原生 flush 只确认写入内存。等待本项目全部事实真正落盘。"""
    deadline = monotonic() + 30
    while monotonic() < deadline:
        try:
            records = persisted_memories(state)
        except (FileNotFoundError, ValueError):
            # 文件可能尚未创建或刚开始写入。
            pass
        else:
            if len(records) == facts and all(record["project"] == project for record in records.values()):
                return
        sleep(0.5)
    raise TimeoutError("Native agentmemory did not persist the entire history")


def capture(service, phase, identity, operation, *args):
    """为已完成的原生调用归档响应身份和行数，阶段与官方样本绑定。"""
    _, audit, state, spec = service
    offset = len(audit)
    try:
        result = operation(*args)
    finally:
        records = audit[offset:]
        body = json.dumps({"phase": phase, "identity": identity, "responses": records}, indent=2).encode()
        path = state / f"{phase}-{offset}-{sha256(body).hexdigest()[:12]}.json"
        path.write_bytes(body)
    if (any("error" in record or record["dimensions"] != spec.dimensions for record in records)
            or spec.verified_roles(records) != {"embedding"}):
        raise ValueError("Native agentmemory did not complete a verified embedding exchange")
    return result, {"file": str(path.relative_to(state.parent)), "sha256": sha256(body).hexdigest()}


def import_receipts(source, destination, document, *, formation_only=False):
    """把原有向量收件按摘要复制到新归档，绝不把历史调用算为本轮调用。"""
    receipt_summary(source, document)
    copied = set()
    for row in document["rows"]:
        arm = row["arms"][AGENTMEMORY]
        if "native_retrieval" not in arm:
            continue
        files = [arm["native_formation"]["embedding_receipt"]]
        if not formation_only:
            files.append(arm["native_recall_embedding_receipt"])
        for ref in files:
            relative = Path(ref["file"])
            if relative in copied:
                continue
            copied.add(relative)
            target = destination / relative
            if target.resolve() != destination.resolve() / relative:
                raise ValueError("Unexpected imported native agentmemory receipt path")
            if target.is_file():
                with target.open("rb") as existing:
                    if file_digest(existing, "sha256").hexdigest() != ref["sha256"]:
                        raise ValueError("Imported native agentmemory receipt differs")
                continue
            target.parent.mkdir(mode=0o700, exist_ok=True)
            with (source / relative).open("rb") as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)


def receipt_summary(directory, document):
    """运行和回放复用同一检查。写入元数据按服务会话去重，召回按问题复核。"""
    frozen = (directory / "auxiliary/manifest.json").read_bytes()
    if document["protocol"]["agentmemory"]["shared_runtime"]["auxiliary_manifest"] != sha256(frozen).hexdigest():
        raise ValueError("Different native agentmemory manifest")
    spec = AuxiliaryModels(**json.loads(frozen)["configuration"])
    counts = {"formation_requests": 0, "formation_vectors": 0, "recall_requests": 0, "recall_vectors": 0,
              "audited_questions": 0}
    seen = set()
    for row in document["rows"]:
        arm = row["arms"][AGENTMEMORY]
        if "native_retrieval" not in arm:
            continue
        counts["audited_questions"] += 1
        for phase, identity, reference in (
            ("formation", [row["case"]], arm["native_formation"]["embedding_receipt"]),
            ("recall", [row["case"], row["index"]], arm["native_recall_embedding_receipt"]),
        ):
            path = Path(reference["file"])
            if len(path.parts) != 2 or not path.parts[0].startswith("native-agentmemory-") or path.suffix != ".json" or (
                    (directory / path).resolve() != directory.resolve() / path):
                raise ValueError("Unexpected native agentmemory receipt path")
            key = phase, tuple(identity), path, reference["sha256"]
            if key in seen:
                continue
            seen.add(key)
            raw = (directory / path).read_bytes()
            saved = json.loads(raw)
            records = saved["responses"]
            if (sha256(raw).hexdigest() != reference["sha256"] or saved["phase"] != phase or saved["identity"] != identity
                    or any(record.get("dimensions") != spec.dimensions for record in records)
                    or spec.verified_roles(records) != {"embedding"}):
                raise ValueError("Invalid archived native agentmemory embedding exchange")
            counts[f"{phase}_requests"] += len(records)
            retries = sum(record.get("transport_attempts", 1) - 1 for record in records)
            if retries:
                counts["transport_retries"] = counts.get("transport_retries", 0) + retries
            counts[f"{phase}_vectors"] += sum(record["rows"] for record in records)
    protocol = document["protocol"]
    mode = protocol.get("screening", {}).get("development_mode")
    shared_control = protocol.get("agentmemory_control", {}).get("shared_auxiliary")
    for phase in (("formation", "recall") if mode == "fast" or shared_control
                  else ("formation",) if mode == "compare" else ()):
        for unit in ("requests", "vectors"):
            key = f"{phase}_{unit}"
            counts[f"reused_{key}"], counts[key] = counts[key], 0
    return counts
