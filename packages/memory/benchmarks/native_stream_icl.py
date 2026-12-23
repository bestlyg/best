"""运行官方 streamICL，隔离每轮的轨迹库并记录实际向量资产。"""

from asyncio import Runner
from contextlib import contextmanager, ExitStack
from hashlib import file_digest
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


def stream_icl_protocol(upstream: Path, model_dir: Path, *, shared_manifest: Path | None = None) -> dict:
    """记录恢复原始轨迹库时需要的源码、配置、编码器和运行时。"""
    source = upstream / "memory/streamICL"
    assets = {
        "source": (source / "streamICL.py", source / "streamICL.yaml",
                   upstream / "memory/base.py", upstream / "src/utils/message_schema.py"),
    }
    if shared_manifest:
        with shared_manifest.open("rb") as stream:
            embedding = {"manifest_sha256": file_digest(stream, "sha256").hexdigest()}
        with Path(__file__).open("rb") as stream:
            embedding["adapter_sha256"] = file_digest(stream, "sha256").hexdigest()
        protocol = {"embedding": embedding, "packages": {name: version(name) for name in ("faiss-cpu", "numpy")}}
    else:
        assets["embedding"] = tuple(sorted(path for path in model_dir.iterdir() if path.is_file()))
        if not assets["embedding"]:
            raise ValueError("Expected local streamICL embedding files")
        packages = ("faiss-cpu", "huggingface-hub", "numpy", "safetensors", "tokenizers", "torch", "transformers")
        protocol = {"packages": {name: version(name) for name in packages}}
    for kind, paths in assets.items():
        protocol[kind] = {}
        for path in paths:
            with path.open("rb") as stream:
                protocol[kind][path.name] = file_digest(stream, "sha256").hexdigest()
    return protocol


@contextmanager
def shared_stream_icl(manifest):
    """只替换上游编码器。索引、距离、排序、记忆格式和注入仍由原实现处理。"""
    import faiss
    import numpy as np
    from memory.streamICL import streamICL as upstream

    from auxiliary_models import open_shared_auxiliary

    events = []
    with Runner() as runner, ExitStack() as cleanup:
        client = open_shared_auxiliary(manifest, retry_transport=True)
        auxiliary = runner.run(client.__aenter__())
        cleanup.callback(lambda: runner.run(client.__aexit__(None, None, None)))

        class SharedRAG(upstream.RAG):
            def __init__(self, embedding_model, top_k, order, seed):
                if Path(embedding_model) != manifest.parent:
                    raise ValueError("Different streamICL embedding contract")
                self.embed_dim = auxiliary.spec.dimensions
                self.top_k, self.order, self.seed = top_k, order, seed
                self.insert_acc, self.id2evidence = 0, {}
                upstream.random.seed(seed)
                self.create_faiss_index()

            def encode_data(self, text):
                event = {"verified_response": False}
                events.append(event)
                vector, = runner.run(auxiliary.embed([text]))
                feature = np.asarray(vector, dtype="float32")
                norm = np.linalg.norm(feature)
                if not np.isfinite(norm) or not norm:
                    raise ValueError("Invalid streamICL embedding norm")
                event.update(auxiliary.audit[-1], verified_response=True)
                return feature / norm

            def insert(self, key, value):
                super().insert(key, value)
                events[-1]["indexed"] = 1

            def retrieve(self, query, top_k):
                result = super().retrieve(query, top_k)
                if result:
                    events[-1]["retrieved"] = len(result)
                return result

        with patch.multiple(upstream, RAG=SharedRAG, HAS_DEPENDENCIES=True, faiss=faiss, create=True):
            yield events


class NativeStreamICL:
    """使用上游配置和 FAISS 实现，按轨迹文件恢复被冻结的检索状态。"""

    def __init__(self, upstream: Path, model_dir: Path, state: dict | None):
        import yaml
        from memory.streamICL.streamICL import load_stream_icl_from_yaml

        self.directory = TemporaryDirectory(prefix="native-stream-icl-")
        root = Path(self.directory.name)
        self.storage = root / "trajectories.jsonl"
        self.storage.write_text(state["trajectories"] if state is not None else "", encoding="utf-8")
        config = yaml.safe_load((upstream / "memory/streamICL/streamICL.yaml").read_text())
        options = config["stream_icl"]
        options["storage_path"] = str(self.storage)
        options["rag"]["embedding_model"] = str(model_dir.resolve())
        path = root / "config.yaml"
        path.write_text(yaml.safe_dump(config))
        self.memory = load_stream_icl_from_yaml(str(path))

    def update(self, task: str, arm: dict) -> None:
        """只消费环境在终局实际返回的奖励。"""
        if (reward := arm["environment_reward"]) is not None:
            status = arm["status"].rsplit(".", 1)[-1].lower().replace("_", " ")
            self.memory.update_memory(task, arm["history"], {"status": status, "reward": reward})

    def snapshot(self) -> dict:
        """保留上游可重建向量索引的完整轨迹日志。"""
        return {"trajectories": self.storage.read_text(encoding="utf-8")}

    def close(self) -> None:
        """释放本次原生对照的私有轨迹文件。"""
        self.directory.cleanup()
