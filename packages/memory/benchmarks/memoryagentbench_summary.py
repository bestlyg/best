"""MemoryAgentBench 摘要任务的原生 LLM 评分适配器。"""

from __future__ import annotations

from contextlib import nullcontext, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from types import SimpleNamespace
from unittest.mock import patch


SUMMARY_METRIC = "summary_f1"
JUDGE_RUNTIME = {"temperature": 0.1, "top_p": 0.9, "seed": 42, "max_tokens": 4096,
                 "thinking": False, "timeout": 180}


def exchange_digest(prompt: str, output: str) -> str:
    """绑定本次官方判分输入与原始裁判响应，避免跨题误用同分结果。"""
    return hashlib.sha256(json.dumps([prompt, output], ensure_ascii=False).encode()).hexdigest()


class SummaryScorer:
    """在线请求和离线复算共用原生评分器。"""

    def score(self, answer, gold, keypoints, qa_id):
        """只在最终回答之后向官方裁判交付原生参考及 keypoints。"""
        from llm_based_eval import summarization_evaluate

        self.last_attempts = []
        if not qa_id or not keypoints or not isinstance(gold, list) or not gold:
            raise ValueError("Missing official summary reference")
        with TemporaryDirectory(prefix="memoryagentbench-summary-") as temporary:
            root = Path(temporary)
            source, output = root / "infbench-answer.json", root / "official-score.json"
            source.write_text(json.dumps({"data": [{"qa_pair_id": qa_id, "output": answer, "answer": gold}],
                                          "averaged_metrics": {}}, ensure_ascii=False))
            references = {qa_id: {"keypoints": keypoints, "answer": gold[0]}}
            with patch.object(summarization_evaluate, "load_data_from_huggingface", return_value=references), \
                 redirect_stdout(io.StringIO()):
                result = summarization_evaluate.check_metrics(self, str(source), str(output),
                                                     SimpleNamespace(huggingface_dataset_name="ai-hyz/MemoryAgentBench"))
        scores = result["data"][0]["gpt-4-scores"]
        if (scores["fluency"] not in (0, 1)
                or not 0 <= scores["recall_found"] <= scores["recall_total"]
                or not 0 <= scores["precision_found"] <= scores["precision_total"]
                or not 0 <= scores["f1"] <= 1):
            raise ValueError("Official summary judge returned out-of-range scores")
        return {"score": float(scores["f1"]),
                "metrics": {name: float(scores[name]) for name in ("fluency", "recall", "precision", "f1",
                                                                   "recall_found", "recall_total",
                                                                   "precision_found", "precision_total")},
                "judge_usage": [{key: value for key, value in call.items() if key != "output"}
                                for call in self.last_attempts],
                "judge_outputs": {name: scores[name] for name in ("flunecy_output", "recall_output", "precision_output")}}


class SavedSummaryJudge(SummaryScorer):
    """向原生评分器提供同一题已保存的三次判分响应，不访问模型。"""

    def __init__(self, arm, *, verify_exchanges):
        self.outputs = arm["judge_outputs"]
        self.exchanges = None
        if verify_exchanges:
            self.exchanges = {call["judge_index"]: call["exchange_sha256"]
                              for call in arm["judge_usage"] if "exchange_sha256" in call}

    def generate_batch(self, *, prompt, batch_file):
        """按官方流畅度、召回率、精确率顺序返回响应。"""
        keys = ("flunecy_output", "recall_output", "precision_output")
        outputs = [self.outputs[key] for key in keys]
        if self.exchanges is not None and self.exchanges != {
            index: exchange_digest(text, output)
            for index, (text, output) in enumerate(zip(prompt, outputs, strict=True))
        }:
            raise ValueError("Saved summary judge exchange differs from current input")
        return [{"output": output} for output in outputs]


class SummaryJudge(SummaryScorer):
    """调用原生 check_metrics，替换固定数据加载和模型传输，保持官方裁判公式。"""

    def __init__(self, model, base_url, key, *, max_tokens=JUDGE_RUNTIME["max_tokens"], json_output=False,
                 generation_gate=None):
        from openai import OpenAI

        self.model = model
        self.runtime = {**JUDGE_RUNTIME, "max_tokens": max_tokens}
        self.transport = {"response_format": {"type": "json_object"}} if json_output else {}
        self.client = OpenAI(base_url=base_url, api_key=key, timeout=JUDGE_RUNTIME["timeout"], max_retries=0)
        self.generation_gate = generation_gate
        self.last_attempts = []

    def generate_batch(self, *, prompt, batch_file):
        """将官方批处理中的每个独立裁判请求转成网关的原生 Chat Completions。"""
        outputs = []
        for index, text in enumerate(prompt):
            for attempt in range(3):
                try:
                    with self.generation_gate.request() if self.generation_gate else nullcontext():
                        response = self.client.chat.completions.create(
                            model=self.model, messages=[{"role": "user", "content": text}],
                            temperature=self.runtime["temperature"], top_p=self.runtime["top_p"],
                            seed=self.runtime["seed"], max_tokens=self.runtime["max_tokens"],
                            extra_body={"chat_template_kwargs": {"enable_thinking": self.runtime["thinking"]}},
                            **self.transport,
                        )
                    choice = response.choices[0]
                    content = choice.message.content
                    self.last_attempts.append({
                        "judge_index": index, "attempt": attempt + 1, "finish_reason": choice.finish_reason,
                        "completion_tokens": response.usage.completion_tokens if response.usage else None,
                        "output": content,
                    })
                    if response.model != self.model or not content:
                        raise ValueError("Invalid summary judge model response")
                    self.last_attempts[-1]["exchange_sha256"] = exchange_digest(text, content)
                    outputs.append({"output": content})
                    break
                except Exception as error:
                    self.last_attempts.append({"judge_index": index, "attempt": attempt + 1,
                                               "error": type(error).__name__})
                    if attempt == 2:
                        raise
                    sleep(2**attempt)
        return outputs

    def close(self):
        """释放独立的裁判模型连接。"""
        self.client.close()
