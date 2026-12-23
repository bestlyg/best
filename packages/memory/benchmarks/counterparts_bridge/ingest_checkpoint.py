"""核对原生 Counterparts 的完整写入前缀，供超时后从原位置续跑。"""

import argparse
from hashlib import sha256
import json
from pathlib import Path


def verified_prefix(plan, writes, meta):
    """同时核对输入摘要、实际模型和原生存储，拒绝未签收或越过边界的会话。"""
    sessions = plan["sessions"]
    if not 0 <= len(writes) <= len(sessions):
        raise ValueError("Counterparts writes exceed the frozen history")
    matched = sessions[:len(writes)]
    if meta["sessions"] != [row["key"] for row in matched]:
        raise ValueError("Counterparts store moved beyond its verified write prefix")
    if (meta["counterparts"] != "0.4.8" or meta["transport"] != "api"
            or not isinstance(meta["writerModel"], str) or not meta["writerModel"]):
        raise ValueError("Counterparts native writer identity differs")
    for session, write in zip(matched, writes, strict=True):
        responses = [call for call in write["generation"] if "returned_model" in call]
        if (write["key"] != session["key"] or write["input_sha256"] != session["sha256"]
                or write["write"].get("session") != session["key"] or write["write"].get("ok") is not True
                or write["write"].get("skipped") or not responses or any(
                    call.get("role") != "background_writer" or call.get("model") != meta["writerModel"]
                    or call["returned_model"] != meta["writerModel"] for call in responses
                )):
            raise ValueError("Counterparts write receipt differs from its frozen session or model")
    if any(meta[key] != sum(row["write"][key] for row in writes) for key in ("memories", "chapters")):
        raise ValueError("Counterparts native memory totals differ from the written prefix")
    return len(writes)


def verify_checkpoint(plan_path, writes_path, meta_path, failure_path, *, plan_sha256, model):
    """只允许在已确认写入模型未返回的单次传输超时之后续跑。"""
    raw = tuple(path.read_bytes() for path in (plan_path, writes_path, meta_path, failure_path))
    digests = {name: sha256(content).hexdigest() for name, content in
               zip(("plan", "writes", "store_metadata", "failure"), raw, strict=True)}
    if digests["plan"] != plan_sha256:
        raise ValueError("Counterparts frozen ingestion plan changed")
    plan, writes, meta, failure = map(json.loads, raw)
    closed = verified_prefix(plan, writes, meta)
    if (closed == len(plan["sessions"]) or not failure or meta["writerModel"] != model
            or failure[-1].get("error_type") != "TimeoutError"
            or failure[-1].get("status") is not None or "returned_model" in failure[-1]):
        raise ValueError("Expected an unfinished Counterparts writer request that timed out before its response")
    # 失败回执包含本轮成功的写入调用。完整核对尾段，避免拿其他运行的超时为此处续跑背书。
    completed_calls = [call for row in writes for call in row["generation"] if "returned_model" in call]
    failed_wave_calls = [call for call in failure[:-1] if "returned_model" in call]
    if not failed_wave_calls or failed_wave_calls != completed_calls[-len(failed_wave_calls):]:
        raise ValueError("The timed-out run differs from the verified Counterparts prefix")
    return {"case": plan["case"], "verified_sessions": closed, "total_sessions": len(plan["sessions"]),
            "resume_from": plan["sessions"][closed]["key"], "writer_model": model,
            "sha256": digests}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "writes", "meta", "failure"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
    print(json.dumps(verify_checkpoint(args.plan, args.writes, args.meta, args.failure,
                                       plan_sha256=args.plan_sha256, model=args.model), indent=2))
