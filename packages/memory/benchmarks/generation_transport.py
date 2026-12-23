"""统一评估宿主和原生竞品的生成传输重试条件。"""

from contextlib import contextmanager, nullcontext
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

from openai import APIConnectionError, APIError, APIStatusError

from product_baseline import fingerprint
from benchmark_online import messages_digest


MODEL_ATTEMPTS = 3
FORMATION_MAX_TOKENS = 2048
RETRYABLE_STATUS = (502, 503, 504)
GENERATION_TRANSPORT = {
    "max_attempts": MODEL_ATTEMPTS,
    "client_retries": 0,
    "retryable_status": list(RETRYABLE_STATUS),
    "retry_connection_errors": True,
}


def retryable_generation(error: Exception) -> bool:
    """仅对连接故障、超时和可恢复的网关错误重发同一请求。"""
    return isinstance(error, APIConnectionError) or (
        isinstance(error, APIStatusError) and error.status_code in RETRYABLE_STATUS
    )


@contextmanager
def native_answer_generation(client, model, gate):
    """记录原生工具交互的同步请求，并共享在途生成准入。"""
    audit = []
    create = client.chat.completions.create

    def checked_create(**kwargs):
        receipt = {"model": kwargs["model"], "messages_sha": messages_digest(kwargs["messages"]),
                   "maximum_tokens": kwargs["max_tokens"], "temperature": kwargs["temperature"],
                   "thinking": kwargs["extra_body"]["chat_template_kwargs"]["enable_thinking"],
                   "request_sha256": fingerprint(kwargs), "verified_response": False}
        audit.append(receipt)
        queued = perf_counter()
        with gate.request() if gate else nullcontext():
            started = perf_counter()
            receipt["queue_ms"] = (started - queued) * 1000
            try:
                response = create(**kwargs)
            except APIError as exc:
                receipt["error"] = type(exc).__name__
                raise
            finally:
                receipt["http_ms"] = (perf_counter() - started) * 1000
        receipt["response_model"] = response.model
        receipt["verified_response"] = response.model == model
        return response

    with patch.object(client.chat.completions, "create", checked_create):
        yield audit


@contextmanager
def native_skill_generation(endpoint, model, gate):
    """在原生 SkillNudge 的 HTTP 调用边界核验并记录模型收件。"""
    from memory.skill_nudge import skill_nudge

    audit = []
    post = skill_nudge.requests.post

    def checked_post(url, **kwargs):
        body = kwargs["json"]
        receipt = {"model": body["model"], "messages_sha": messages_digest(body["messages"]),
                   "temperature": body.get("temperature"), "maximum_tokens": body.get("max_tokens"),
                   "thinking": body.get("chat_template_kwargs", {}).get("enable_thinking"),
                   "verified_response": False}
        audit.append(receipt)
        if (body["model"] != model or url != endpoint.rstrip("/") + "/chat/completions"
                or receipt["maximum_tokens"] != FORMATION_MAX_TOKENS
                or receipt["temperature"] != 0 or receipt["thinking"] is not False):
            raise ValueError("SkillNudge request differs from the shared generation contract")
        with gate.request() if gate else nullcontext():
            response = post(url, **kwargs)
            response.raise_for_status()
        receipt["response_model"] = response.json().get("model")
        if receipt["response_model"] != model:
            raise ValueError("Unexpected SkillNudge response model")
        receipt["verified_response"] = True
        return response

    with patch.object(skill_nudge, "requests", SimpleNamespace(post=checked_post)):
        yield audit


class Gateway:
    """对比较入口实际经过的 Qwen 请求核验响应模型，记录参数和数量。"""

    def __init__(self, client, model, gate=None, *, measure=False):
        self.client, self.model, self.gate = client, model, gate
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.audit = []
        self.measure = measure

    async def create(self, **kwargs):
        record = {
            "model": kwargs["model"], "temperature": kwargs.get("temperature"),
            "max_tokens": kwargs.get("max_tokens"), "top_p": 1,
            "thinking": kwargs["extra_body"]["chat_template_kwargs"]["enable_thinking"],
            "request_sha256": fingerprint(kwargs), "verified_response": False,
        }
        self.audit.append(record)
        if kwargs["model"] != self.model or record["temperature"] != 0:
            raise ValueError("Different comparison model or sampling")
        queued = perf_counter() if self.measure else None
        async with (self.gate.request_async() if self.gate else nullcontext()):
            if queued is not None:
                started = perf_counter()
                record["queue_ms"] = (started - queued) * 1000
            try:
                result = await self.client.chat.completions.create(**kwargs, top_p=1)
            except APIError as exc:
                record["error"] = type(exc).__name__
                if isinstance(exc, APIStatusError):
                    record["http_status"] = exc.status_code
                record["retryable_transport"] = retryable_generation(exc)
                raise
            finally:
                if queued is not None:
                    record["http_ms"] = (perf_counter() - started) * 1000
            record["response_model"] = result.model
            record["verified_response"] = result.model == self.model
            if not record["verified_response"]:
                raise ValueError("Different comparison response model")
            if self.measure and (usage := getattr(result, "usage", None)) is not None:
                values = (usage.prompt_tokens, usage.completion_tokens)
                if all(type(value) is int and value >= 0 for value in values):
                    record["usage"] = dict(zip(("prompt_tokens", "completion_tokens"), values, strict=True))
        return result
