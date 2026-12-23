"""仅用于公开开发面板的本机 E5 正文批次复用。不会缓存用户查询、检索结果或答案。"""

from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from benchmark_env import execution_environment
from product_baseline import E5_SHA, fingerprint


class PassageCache:
    """按量化编码器实际处理的有序输入整体复用，避免把不同批次中同一段文字的向量混用。"""

    def __init__(self, directory: Path, *, candidate_scope: tuple[str, str] | None = None):
        runtime = {package: version(package) for package in ("numpy", "onnxruntime", "tokenizers")}
        provenance = {
            "environment": execution_environment(), "runtime": runtime, "model": E5_SHA,
            "encoder": sha256(Path(__file__).with_name("onnx_embedding.py").read_bytes()).hexdigest(),
            "cache": sha256(Path(__file__).read_bytes()).hexdigest(),
        }
        if candidate_scope is not None:
            provenance["candidate"] = candidate_scope
        self.namespace = fingerprint(provenance)
        self.directory = directory / self.namespace
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.encoded = self.reused = 0

    def encode(self, encoder, texts):
        """输入已按原逻辑去重排序。文件同时绑定有序正文与向量字节，损坏即中止该轮。"""
        if encoder.manifest_sha256 != E5_SHA or encoder.cache_queries:
            raise ValueError("Development cache requires the frozen E5 model and uncached queries")
        token = fingerprint([self.namespace, encoder.batch_size, texts])
        path = self.directory / token
        np = encoder.np
        if path.is_file():
            raw = path.read_bytes()
            data = raw[32:]
            if len(data) != len(texts) * 384 * 8 or raw[:32] != sha256(token.encode() + data).digest():
                raise ValueError("Invalid E5 passage batch")
            values = np.frombuffer(data, dtype="<f8").reshape(len(texts), 384)
            encoder.cache.update((text, tuple(row.tolist())) for text, row in zip(texts, values, strict=True))
            self.reused += len(texts)
            return
        encoder._calculate(texts)
        values = np.asarray([encoder.cache[text] for text in texts], dtype="<f8")
        if values.shape != (len(texts), 384) or not np.isfinite(values).all():
            raise ValueError("Unexpected E5 passage vectors")
        data = values.tobytes()
        with NamedTemporaryFile(dir=self.directory, delete=False) as tmp:
            tmp.write(sha256(token.encode() + data).digest() + data)
        Path(tmp.name).replace(path)
        self.encoded += len(texts)

    def finish(self, path):
        """耗时和命中数属于运行记录，不能进入对照指纹。"""
        stats = {"namespace": self.namespace, "encoded": self.encoded, "reused": self.reused,
                 "receipt_sha256": sha256(path.read_bytes()).hexdigest()}
        path.with_suffix(".passages.json").write_text(json.dumps(stats, indent=2))


def passage_counts(path, doc):
    """只在运行明确启用批复用时读取计数，拒绝借用其他面板的记录。"""
    namespace = doc["protocol"]["screening"].get("passage_cache")
    if not namespace:
        return {}
    stats = json.loads(path.with_suffix(".passages.json").read_bytes())
    if stats["namespace"] != namespace or stats["receipt_sha256"] != sha256(path.read_bytes()).hexdigest():
        raise ValueError("Passage counters differ from the development run")
    return {"passages": stats}
