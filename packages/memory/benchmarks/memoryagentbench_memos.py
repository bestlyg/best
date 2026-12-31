"""Pair native MemOS retrieval with the official MemoryAgentBench reader."""

import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from hashlib import sha256

from auxiliary_models import DEFAULT_PATH, AuxiliaryModels
from omni_dialogue import digest
from product_baseline import fingerprint
from qdrant_readiness import STORAGE_AUDITS

READER_OVERHEAD = len("Memory 1:\n\n") + 1
REFERENCE_VERSION = "official-chunks-native-memos-v1"


def reference_protocol(protocol):
    """Use the same generation endpoint, retrieval limit and total delivery budget."""
    keys = ("source", "dataset", "config", "panel_sha", "official_files", "nltk_resources", "limit",
            "model", "generation_gate", "arm_order_seed")
    return {**{key: protocol[key] for key in keys}, "adapter": REFERENCE_VERSION,
            "budget": protocol["budget"] - READER_OVERHEAD, "seed": protocol["arm_order_seed"],
            "worker_endpoint_sha256": sha256(protocol["base_url"].encode()).hexdigest(),
            "generation_gate_sha256": protocol["generation_gate"], "auxiliary_config_sha256": digest(DEFAULT_PATH)}


def reference_inputs(cases, selected, config, official):
    """Expose original chunks and original retrieval queries without references or scoring data."""
    from official_memoryagentbench import official_conversation

    module, normalize, *_ = official
    grouped = defaultdict(list)
    for case, index in selected:
        grouped[case].append(index)
    histories, queries = {}, {}
    epoch = datetime(2025, 1, 1, tzinfo=UTC)
    for case, indices in grouped.items():
        chunks, _, raw_queries = official_conversation(module, normalize, config, cases[case])
        histories[case] = [(case, str(i), epoch + timedelta(seconds=i), "user", text)
                           for i, text in enumerate(chunks)]
        for index in indices:
            queries[case, index] = ((None, raw_queries[index]), "")
    # Development selection can interleave questions from different histories.
    return histories, {tuple(key): queries[tuple(key)] for key in selected}


def checkpoint_slice(prefix, offset, available):
    if (type(offset) is not int or offset < 0 or (prefix is None and offset)
            or (prefix is not None and (type(prefix) is not int or not offset < prefix <= available))):
        raise ValueError("Native MemOS receipt does not cover the frozen question prefix")
    return slice(offset, prefix)


def read_reference(path, contract, histories, queries, spec, *, expected_sha=None, prefix=None, offset=0):
    from answer_dialogue_memos import MEMOS_RECALL_INPUT, comparison_plan

    raw = path.read_bytes()
    receipt_sha = sha256(raw).hexdigest()
    if expected_sha is not None and receipt_sha != expected_sha:
        raise ValueError("Native MemOS retrieval receipt differs from the paired evaluation")
    record = json.loads(raw)
    if record.get("memos_recall_input") != MEMOS_RECALL_INPUT:
        raise ValueError("Native MemOS requires actual outgoing query receipts")
    if record["worker"].get("storage_audit") not in STORAGE_AUDITS:
        raise ValueError("Native MemOS requires native storage receipts")
    saved_contract = record["protocol"]
    if saved_contract != contract:
        differences = [key for key in sorted(contract) if key not in saved_contract or saved_contract[key] != contract[key]]
        if saved_contract.keys() - contract.keys():
            differences.append("unexpected fields")
        raise ValueError(f"MemOS history or model contract changed ({', '.join(differences)})")
    window = checkpoint_slice(prefix, offset, len(record["rows"]))
    if prefix is not None:
        planned = list(queries)
        published = [(row["case"], row["index"]) for row in record["rows"]]
        if published != planned[:len(published)]:
            raise ValueError("Native MemOS receipt does not cover the frozen question prefix")
        # The worker can publish one new history before answering its first query.
        written = set(record["histories"])
        if not {case for case, _ in published} <= written <= {case for case, _ in planned[:len(published) + 1]}:
            raise ValueError("Native MemOS published histories differ from the frozen prefix")
        queries = {key: queries[key] for key in planned[window]}
        histories = {case: histories[case] for case in dict.fromkeys(case for case, _ in queries)}
        record["histories"] = {case: record["histories"][case] for case in histories}
        record["rows"] = record["rows"][window]
    plan, excluded = comparison_plan(record, contract, queries, histories, spec)
    if not record["worker"].get("environment", {}).get("host"):
        raise ValueError("The native MemOS worker did not record its host")
    rows = {(row["case"], row["index"]): row for row in record["rows"]}
    ready = {key: rows[key] for key, *_ in plan}
    rejected = {(row["case"], row["index"]): row["reason"] for row in excluded}
    return ready, rejected, receipt_sha, record["worker"]["environment"]["host"]


async def prepare_reference(args, protocol, histories, queries):
    from argparse import Namespace

    from answer_dialogue_memos import retrieve

    destination = args.output.with_suffix(".memos")
    existing_reference = args.memos_reference
    path = existing_reference if existing_reference is not None else destination / "retrieval.json"
    contract = reference_protocol(protocol)
    spec = AuxiliaryModels.load(DEFAULT_PATH)
    manifest = json.loads((args.embedding_dir / "manifest.json").read_bytes())
    if spec != AuxiliaryModels(**manifest["configuration"]):
        raise ValueError("Native MemOS and the candidate must share the frozen auxiliary model configuration")
    if existing_reference is None and not path.exists():
        destination.mkdir(mode=0o700, parents=True, exist_ok=True)
        await retrieve(Namespace(output=destination, worker=args.memos_worker, worker_audit=args.memos_worker_audit),
                       histories, queries, contract)
    prefix = getattr(args, "memos_reference_prefix", None)
    offset = getattr(args, "memos_reference_offset", 0)
    ready, rejected, sha, host = read_reference(path, contract, histories, queries, spec, prefix=prefix, offset=offset)
    matched = host == protocol["execution_environment"]["host"]
    if not matched or not ready:
        raise ValueError("Native MemOS requires eligible retrievals on the same evaluation host")
    protocol["memos"] = {"adapter": REFERENCE_VERSION, "retrieval_sha256": sha, "host": host,
                         "queries": fingerprint([list(key) for key in list(queries)[offset:prefix]])}
    if prefix is not None:
        protocol["memos"]["prefix_questions"] = prefix
    if offset:
        protocol["memos"]["prefix_offset"] = offset
    return ready, rejected
