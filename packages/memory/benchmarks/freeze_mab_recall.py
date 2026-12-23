"""导出公开开发轮中指定冻结题目的原生召回查询。"""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from local_evaluation import read_archived_question


def freeze_recall_queries(receipt: Path, start: int, count: int) -> dict:
    """按原题单截取已完成的固定范围，保留原始查询及归档指纹。"""
    if start < 0 or count < 1:
        raise ValueError("Expected a nonnegative offset and a positive question count")
    receipt = receipt.resolve()
    raw = receipt.read_bytes()
    result = json.loads(raw)
    protocol = result["protocol"]
    selection = protocol["screening"]
    if protocol["split"] != "dev" or selection["formal"] is not False:
        raise ValueError("Recall export requires a public development screening")
    units = [tuple(unit) for unit in selection["units"][start:start + count]]
    rows = {(row["case"], row["index"]): row for row in result["rows"]}
    if len(units) != count or len(set(units)) != count or not set(units) <= rows.keys():
        raise ValueError("The requested frozen range is not completely archived")
    samples = []
    for case, index in units:
        history, packet_raw, packet = read_archived_question(receipt, case, index, rows[case, index])
        query = packet["question"]["raw"]
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Archived native recall query is empty")
        if protocol.get("sdk_recall_input"):
            query_sha = sha256(query.encode()).hexdigest()
            if (packet["recall"].get("recall_query_sha256") != query_sha
                    or rows[case, index]["arms"]["configured"].get("recall_query_sha256") != query_sha):
                raise ValueError("Archived raw query does not match the SDK recall input")
        samples.append({"case": case, "index": index, "history": str(history),
                        "packet_sha256": sha256(packet_raw).hexdigest(), "query": query})
    return {"query_field": "raw", "source": str(receipt), "source_receipt_sha256": sha256(raw).hexdigest(),
            "panel": selection["panel"], "sample_offset": start, "samples": samples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--start", default=0, type=int)
    parser.add_argument("--count", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    manifest = freeze_recall_queries(args.receipt, args.start, args.count)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
