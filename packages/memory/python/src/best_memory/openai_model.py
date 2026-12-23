"""可选 OpenAI 兼容模型适配器，客户端由宿主提供。"""

import json

from .models import JSON
from .ports import EmbeddingModel, Model, ModelOutputLimitError


class UnexpectedModelError(ValueError):
    """服务响应标识与本轮指定模型不符。"""


class EmptyCompletionError(ValueError):
    """服务没有返回可供上游处理的回答正文。"""


class MissingChoicesError(EmptyCompletionError):
    """服务未提供任何可选回答。"""


class EmptyStopError(EmptyCompletionError):
    """服务报告正常停止，正文却为空。"""


class EmptyLengthLimitError(EmptyCompletionError, ModelOutputLimitError):
    """服务报告触及长度上限，且没有输出正文。"""


class TruncatedJSONError(ModelOutputLimitError):
    """模型达到输出上限，已有正文无法解码为完整 JSON。"""


class TruncatedTextError(ModelOutputLimitError):
    """模型达到输出上限，纯文本正文没有完整生成。"""


def completion_content(response, model: str) -> str:
    """校验模型与首个回答，不修改原文，不将输入或返回正文写入错误消息。"""
    if response.model != model:
        raise UnexpectedModelError("Unexpected response model")
    if not response.choices:
        raise MissingChoicesError("Missing completion choices")
    choice = response.choices[0]
    if choice.message.content:
        return choice.message.content
    if choice.finish_reason == "length":
        raise EmptyLengthLimitError("Length limit reached without content")
    if choice.finish_reason == "stop":
        raise EmptyStopError("Stopped without completion content")
    raise EmptyCompletionError("Missing completion content")


class OpenAIModel(Model):
    """通过宿主注入的异步 Chat Completions 客户端生成文本并校验返回的模型名。"""

    def __init__(
        self, client, model: str, *, max_tokens: int = 512, extra_body: dict | None = None,
        json_retry_max_tokens: int | None = None, text_retry_max_tokens: int | None = None,
        structured_timeout: int | None = None,
    ) -> None:
        if json_retry_max_tokens is not None and (
            type(json_retry_max_tokens) is not int or json_retry_max_tokens <= max_tokens
        ):
            raise ValueError("JSON retry token limit must exceed the initial token limit")
        if text_retry_max_tokens is not None and (
            type(text_retry_max_tokens) is not int or text_retry_max_tokens <= max_tokens
        ):
            raise ValueError("Text retry token limit must exceed the initial token limit")
        self.client = client
        self.model = model
        self.max_tokens = max_tokens
        self.extra_body = extra_body
        if structured_timeout is not None and (type(structured_timeout) is not int or structured_timeout < 1):
            raise ValueError("Structured timeout must be a positive number of seconds")
        self.structured_timeout = structured_timeout
        self.json_retry_max_tokens = json_retry_max_tokens
        self.text_retry_max_tokens = text_retry_max_tokens

    def is_temporarily_unavailable(self, error: Exception) -> bool:
        if super().is_temporarily_unavailable(error):
            return True
        try:
            from openai import APIConnectionError, APIStatusError
        except ImportError:
            # 客户端由宿主注入，使用其他 OpenAI 兼容客户端时无需安装 OpenAI SDK。
            return False
        return isinstance(error, APIConnectionError) or (
            isinstance(error, APIStatusError)
            and (error.status_code in (408, 429) or 500 <= error.status_code < 600)
        )

    async def complete(self, system: str, prompt: str) -> str:
        """只交付未被长度截断的全文，按宿主指定的上限重试一次。"""
        try:
            return await self._complete_text(system, prompt, self.max_tokens)
        except (TruncatedTextError, EmptyLengthLimitError):
            retry_limit = self.text_retry_max_tokens
            if retry_limit is None:
                raise
        return await self._complete_text(system, prompt, retry_limit)

    async def _complete_text(self, system: str, prompt: str, max_tokens: int) -> str:
        text, reason = await self._complete(system, prompt, self.extra_body, max_tokens)
        if reason == "length":
            raise TruncatedTextError("Length limit reached before text completion")
        return text

    async def complete_json(self, system: str, prompt: str, *, schema: dict[str, object]) -> JSON:
        body = dict(self.extra_body or {})
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "structured_response", "strict": True, "schema": schema},
        }
        try:
            return await self._parse_json(system, prompt, body, self.max_tokens)
        except (TruncatedJSONError, EmptyLengthLimitError):
            retry_limit = self.json_retry_max_tokens
            if retry_limit is None:
                raise
        return await self._parse_json(system, prompt, body, retry_limit)

    async def _parse_json(self, system: str, prompt: str, body: dict, max_tokens: int) -> JSON:
        text, reason = await self._complete(system, prompt, body, max_tokens)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            if reason == "length":
                raise TruncatedJSONError("Length limit reached with invalid JSON") from None
            raise

    async def _complete(
        self, system: str, prompt: str, body: dict | None, max_tokens: int,
    ) -> tuple[str, str | None]:
        # 仅为结构化请求指定传输超时。共享网关拿到名额之后才开始计时。
        options = {}
        if self.structured_timeout is not None and body and "response_format" in body:
            options["timeout"] = self.structured_timeout
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=max_tokens,
            extra_body=body, **options,
        )
        return completion_content(response, self.model), response.choices[0].finish_reason


class OpenAIEmbeddingModel(EmbeddingModel):
    """调用宿主的异步嵌入客户端，按输入顺序整理向量并校验维度。"""

    def __init__(self, client, model: str, dimension: int | None = None) -> None:
        self.client = client
        self.model = model
        self.dimension = dimension

    async def embed(self, texts):
        if not texts:
            return ()
        response = await self.client.embeddings.create(model=self.model, input=list(texts))
        ordered = sorted(response.data, key=lambda item: item.index)
        if [item.index for item in ordered] != list(range(len(texts))):
            raise ValueError("Embedding response indexes do not match input")
        vectors = tuple(tuple(item.embedding) for item in ordered)
        dimension = self.dimension or len(vectors[0])
        if not dimension or any(len(vector) != dimension for vector in vectors):
            raise ValueError("Embedding dimensions do not match")
        return vectors
